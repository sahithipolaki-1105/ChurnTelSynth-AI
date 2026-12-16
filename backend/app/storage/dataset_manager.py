"""
ChurnTelSynth AI - Multi-User Dataset Storage and Export Manager
Handles per-user dataset persistence, safe SQLite migrations, ownership-scoped queries,
pagination, ML evaluation history, and CSV/Excel exports without shared global dataset state.
"""

import io
import json
import sqlite3
import threading
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

# Default path points to backend/churn_synth.db regardless of current working directory
DB_PATH = str(Path(__file__).resolve().parent.parent.parent / "churn_synth.db")

_TELECOM_DTYPES = {
    "Customer_ID": "string",
    "Age": "int64",
    "Gender": "string",
    "Location": "string",
    "Subscription_Plan": "string",
    "Tenure": "int64",
    "Monthly_Charges": "float64",
    "Total_Charges": "float64",
    "Data_Usage_GB": "float64",
    "Call_Minutes": "int64",
    "SMS_Count": "int64",
    "Support_Calls": "int64",
    "Payment_Method": "string",
    "Payment_Delays": "int64",
    "Contract_Type": "string",
    "Internet_Service_Type": "string",
    "Churn": "string",
}


class DatasetManager:
    """Thread-safe, SQLite-backed, user-isolated dataset and evaluation store."""

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._lock = threading.RLock()
        self._conn: Optional[sqlite3.Connection] = None
        if self.db_path == ":memory:":
            self._conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        conn = sqlite3.connect(self.db_path, timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _close_connection(self, conn: sqlite3.Connection) -> None:
        if self._conn is None:
            conn.close()

    def _init_db(self) -> None:
        """
        Initializes multi-user tables and safely migrates legacy `dataset_history`
        without deleting or overwriting existing records.
        """
        with self._lock:
            conn = self._get_connection()
            try:
                if self._conn is None:
                    conn.execute("PRAGMA journal_mode = WAL")

                with conn:
                    # 1. Ensure legacy history table exists
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS dataset_history (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            scenario TEXT,
                            record_count INTEGER,
                            churn_rate REAL,
                            created_at TIMESTAMP
                        )
                        """
                    )

                    # Safe migration: add user_id and dataset_id columns if missing
                    cols = {
                        row[1]
                        for row in conn.execute("PRAGMA table_info(dataset_history)").fetchall()
                    }
                    if "user_id" not in cols:
                        conn.execute("ALTER TABLE dataset_history ADD COLUMN user_id INTEGER")
                    if "dataset_id" not in cols:
                        conn.execute("ALTER TABLE dataset_history ADD COLUMN dataset_id INTEGER")

                    # 2. Per-user datasets table (owns actual serialized records + metadata)
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS datasets (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            user_id INTEGER NOT NULL,
                            scenario TEXT NOT NULL,
                            record_count INTEGER NOT NULL,
                            churn_rate REAL NOT NULL,
                            metadata_json TEXT NOT NULL,
                            data_blob BLOB NOT NULL,
                            created_at TIMESTAMP NOT NULL
                        )
                        """
                    )
                    conn.execute(
                        """
                        CREATE INDEX IF NOT EXISTS idx_datasets_user_created
                        ON datasets (user_id, created_at DESC, id DESC)
                        """
                    )

                    # 3. Per-user ML model evaluations table
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS model_evaluations (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            user_id INTEGER NOT NULL,
                            dataset_id INTEGER NOT NULL,
                            model_name TEXT NOT NULL,
                            test_size REAL NOT NULL,
                            evaluation_json TEXT NOT NULL,
                            created_at TIMESTAMP NOT NULL
                        )
                        """
                    )
                    conn.execute(
                        """
                        CREATE INDEX IF NOT EXISTS idx_model_evals_user_created
                        ON model_evaluations (user_id, created_at DESC, id DESC)
                        """
                    )
            finally:
                self._close_connection(conn)

    @staticmethod
    def _serialize_dataframe(df: pd.DataFrame) -> bytes:
        csv_bytes = df.to_csv(index=False).encode("utf-8")
        return zlib.compress(csv_bytes, level=6)

    @staticmethod
    def _deserialize_dataframe(blob: bytes) -> pd.DataFrame:
        raw_csv = zlib.decompress(blob)
        df = pd.read_csv(
            io.BytesIO(raw_csv),
            dtype=_TELECOM_DTYPES,
            keep_default_na=False,
        )
        # Convert pandas StringDtype back to standard Python object/str for JSON serialization
        for col, dt in _TELECOM_DTYPES.items():
            if dt == "string" and col in df.columns:
                df[col] = df[col].astype(object)
        return df

    @staticmethod
    def _validate_real_user_id(user_id: int) -> int:
        if not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("Valid authenticated user_id is required.")
        return user_id

    @staticmethod
    def _normalize_scenario(scenario: Any) -> str:
        if isinstance(scenario, str):
            return scenario
        if isinstance(scenario, dict):
            return str(scenario.get("scenario", "custom"))
        return str(scenario)

    def _save_dataset_internal(
        self,
        user_id: int,
        df: pd.DataFrame,
        scenario: Any = "mixed_usage",
        config: Optional[Dict[str, Any]] = None,
        extra_meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        total = int(len(df))
        churn_count = int((df["Churn"] == "Yes").sum()) if total > 0 else 0
        churn_rate = round((churn_count / total * 100) if total > 0 else 0.0, 2)
        scenario_str = self._normalize_scenario(scenario)
        created_at = datetime.now(timezone.utc).isoformat()

        meta: Dict[str, Any] = {
            "user_id": user_id,
            "scenario": scenario_str,
            "record_count": total,
            "churn_rate": churn_rate,
            "created_at": created_at,
            "config": config or {},
        }
        if extra_meta:
            meta.update(extra_meta)

        blob = self._serialize_dataframe(df)

        with self._lock:
            conn = self._get_connection()
            try:
                with conn:
                    cur = conn.cursor()
                    cur.execute(
                        """
                        INSERT INTO datasets (
                            user_id, scenario, record_count, churn_rate, metadata_json, data_blob, created_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (user_id, scenario_str, total, churn_rate, json.dumps(meta), sqlite3.Binary(blob), created_at),
                    )
                    dataset_id = int(cur.lastrowid)
                    meta["dataset_id"] = dataset_id

                    # Update metadata_json with assigned dataset_id
                    cur.execute(
                        "UPDATE datasets SET metadata_json = ? WHERE id = ? AND user_id = ?",
                        (json.dumps(meta), dataset_id, user_id),
                    )

                    # Log into dataset_history with ownership
                    cur.execute(
                        """
                        INSERT INTO dataset_history (scenario, record_count, churn_rate, created_at, user_id, dataset_id)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (scenario_str, total, churn_rate, created_at, user_id, dataset_id),
                    )
                return meta
            finally:
                self._close_connection(conn)

    # ------------------------------------------------------------------
    # Multi-User Scoped Public API (Strictly requires authenticated user_id)
    # ------------------------------------------------------------------

    def save_dataset_for_user(
        self,
        user_id: int,
        df: pd.DataFrame,
        scenario: Any = "mixed_usage",
        config: Optional[Dict[str, Any]] = None,
        extra_meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        uid = self._validate_real_user_id(user_id)
        return self._save_dataset_internal(
            user_id=uid,
            df=df,
            scenario=scenario,
            config=config,
            extra_meta=extra_meta,
        )

    def list_user_datasets(self, user_id: int, limit: int = 50) -> List[Dict[str, Any]]:
        uid = self._validate_real_user_id(user_id)
        with self._lock:
            conn = self._get_connection()
            try:
                rows = conn.execute(
                    """
                    SELECT id, scenario, record_count, churn_rate, metadata_json, created_at
                    FROM datasets
                    WHERE user_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (uid, limit),
                ).fetchall()

                items: List[Dict[str, Any]] = []
                for row in rows:
                    meta = json.loads(row["metadata_json"])
                    items.append(
                        {
                            "dataset_id": row["id"],
                            "scenario": row["scenario"],
                            "record_count": row["record_count"],
                            "churn_rate": row["churn_rate"],
                            "created_at": str(row["created_at"]),
                            "gemini_status": meta.get("gemini_status"),
                            "gemini_used": meta.get("gemini_used", False),
                        }
                    )
                return items
            finally:
                self._close_connection(conn)

    def get_dataset_for_user(
        self,
        user_id: int,
        dataset_id: Optional[int] = None,
    ) -> Tuple[Optional[pd.DataFrame], Optional[Dict[str, Any]]]:
        uid = self._validate_real_user_id(user_id)
        return self._fetch_dataset_row(user_id=uid, dataset_id=dataset_id)

    def _fetch_dataset_row(
        self,
        user_id: int,
        dataset_id: Optional[int] = None,
    ) -> Tuple[Optional[pd.DataFrame], Optional[Dict[str, Any]]]:
        with self._lock:
            conn = self._get_connection()
            try:
                if dataset_id is not None:
                    row = conn.execute(
                        """
                        SELECT id, metadata_json, data_blob
                        FROM datasets
                        WHERE id = ? AND user_id = ?
                        """,
                        (dataset_id, user_id),
                    ).fetchone()
                else:
                    row = conn.execute(
                        """
                        SELECT id, metadata_json, data_blob
                        FROM datasets
                        WHERE user_id = ?
                        ORDER BY id DESC
                        LIMIT 1
                        """,
                        (user_id,),
                    ).fetchone()

                if row is None:
                    return None, None

                meta = json.loads(row["metadata_json"])
                meta["dataset_id"] = row["id"]
                df = self._deserialize_dataframe(row["data_blob"])
                return df, meta
            finally:
                self._close_connection(conn)

    def get_preview_for_user(
        self,
        user_id: int,
        dataset_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 25,
        search: Optional[str] = None,
        churn_filter: Optional[str] = None,
        plan_filter: Optional[str] = None,
        contract_filter: Optional[str] = None,
        sort_by: Optional[str] = None,
        sort_asc: bool = True,
    ) -> Optional[Dict[str, Any]]:
        uid = self._validate_real_user_id(user_id)
        df, meta = self._fetch_dataset_row(user_id=uid, dataset_id=dataset_id)
        if df is None:
            return None
        result = self._paginate_dataframe(
            df=df,
            page=page,
            page_size=page_size,
            search=search,
            churn_filter=churn_filter,
            plan_filter=plan_filter,
            contract_filter=contract_filter,
            sort_by=sort_by,
            sort_asc=sort_asc,
        )
        result["dataset_id"] = meta["dataset_id"] if meta else None
        return result

    @staticmethod
    def _paginate_dataframe(
        df: pd.DataFrame,
        page: int = 1,
        page_size: int = 25,
        search: Optional[str] = None,
        churn_filter: Optional[str] = None,
        plan_filter: Optional[str] = None,
        contract_filter: Optional[str] = None,
        sort_by: Optional[str] = None,
        sort_asc: bool = True,
    ) -> Dict[str, Any]:
        if len(df) == 0:
            return {
                "records": [],
                "total_records": 0,
                "total_unfiltered": 0,
                "page": page,
                "page_size": page_size,
                "total_pages": 0,
            }

        total_unfiltered = len(df)
        work_df = df

        if churn_filter and churn_filter != "All":
            work_df = work_df[work_df["Churn"] == churn_filter]

        if plan_filter and plan_filter != "All":
            work_df = work_df[work_df["Subscription_Plan"] == plan_filter]

        if contract_filter and contract_filter != "All":
            work_df = work_df[work_df["Contract_Type"] == contract_filter]

        if search and search.strip():
            term = search.strip().lower()
            work_df = work_df[
                work_df["Customer_ID"].str.lower().str.contains(term, na=False)
                | work_df["Location"].str.lower().str.contains(term, na=False)
            ]

        if sort_by and sort_by in work_df.columns:
            work_df = work_df.sort_values(by=sort_by, ascending=sort_asc)

        total_filtered = len(work_df)
        total_pages = max(1, (total_filtered + page_size - 1) // page_size)
        page = max(1, min(page, total_pages))

        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        page_records = work_df.iloc[start_idx:end_idx].to_dict(orient="records")

        return {
            "records": page_records,
            "total_records": total_filtered,
            "total_unfiltered": total_unfiltered,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        }

    def export_csv_for_user(
        self,
        user_id: int,
        dataset_id: Optional[int] = None,
    ) -> Tuple[Optional[io.BytesIO], int]:
        uid = self._validate_real_user_id(user_id)
        df, _ = self._fetch_dataset_row(user_id=uid, dataset_id=dataset_id)
        if df is None:
            return None, 0
        buffer = io.BytesIO()
        df.to_csv(buffer, index=False, encoding="utf-8")
        buffer.seek(0)
        return buffer, len(df)

    def export_excel_for_user(
        self,
        user_id: int,
        dataset_id: Optional[int] = None,
    ) -> Tuple[Optional[io.BytesIO], int]:
        uid = self._validate_real_user_id(user_id)
        df, _ = self._fetch_dataset_row(user_id=uid, dataset_id=dataset_id)
        if df is None:
            return None, 0
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="Synthetic_Telecom_Data", index=False)
        buffer.seek(0)
        return buffer, len(df)

    def save_model_evaluation_for_user(
        self,
        user_id: int,
        dataset_id: int,
        model_name: str,
        test_size: float,
        evaluation: Dict[str, Any],
    ) -> int:
        uid = self._validate_real_user_id(user_id)
        created_at = datetime.now(timezone.utc).isoformat()
        with self._lock:
            conn = self._get_connection()
            try:
                with conn:
                    cur = conn.cursor()
                    cur.execute(
                        """
                        INSERT INTO model_evaluations (
                            user_id, dataset_id, model_name, test_size, evaluation_json, created_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (uid, dataset_id, model_name, float(test_size), json.dumps(evaluation), created_at),
                    )
                    return int(cur.lastrowid)
            finally:
                self._close_connection(conn)

    def list_model_evaluations_for_user(
        self,
        user_id: int,
        dataset_id: Optional[int] = None,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        uid = self._validate_real_user_id(user_id)
        with self._lock:
            conn = self._get_connection()
            try:
                if dataset_id is not None:
                    rows = conn.execute(
                        """
                        SELECT id, dataset_id, model_name, test_size, evaluation_json, created_at
                        FROM model_evaluations
                        WHERE user_id = ? AND dataset_id = ?
                        ORDER BY id DESC
                        LIMIT ?
                        """,
                        (uid, dataset_id, limit),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        """
                        SELECT id, dataset_id, model_name, test_size, evaluation_json, created_at
                        FROM model_evaluations
                        WHERE user_id = ?
                        ORDER BY id DESC
                        LIMIT ?
                        """,
                        (uid, limit),
                    ).fetchall()

                results: List[Dict[str, Any]] = []
                for row in rows:
                    eval_data = json.loads(row["evaluation_json"])
                    eval_data["evaluation_id"] = row["id"]
                    eval_data["dataset_id"] = row["dataset_id"]
                    eval_data["created_at"] = str(row["created_at"])
                    results.append(eval_data)
                return results
            finally:
                self._close_connection(conn)

    # ------------------------------------------------------------------
    # Standalone Unit-Test Compatibility Helpers (uses isolated user_id=0)
    # Not called by any FastAPI API route.
    # ------------------------------------------------------------------

    def set_dataset(
        self,
        df: pd.DataFrame,
        scenario: Any = "mixed_usage",
        config: Optional[Dict[str, Any]] = None,
        extra_meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        return self._save_dataset_internal(
            user_id=0,
            df=df,
            scenario=scenario,
            config=config,
            extra_meta=extra_meta,
        )

    def get_preview(
        self,
        page: int = 1,
        page_size: int = 25,
        search: Optional[str] = None,
        churn_filter: Optional[str] = None,
        plan_filter: Optional[str] = None,
        contract_filter: Optional[str] = None,
        sort_by: Optional[str] = None,
        sort_asc: bool = True,
    ) -> Dict[str, Any]:
        df, _ = self._fetch_dataset_row(user_id=0)
        if df is None:
            return {
                "records": [],
                "total_records": 0,
                "page": page,
                "page_size": page_size,
                "total_pages": 0,
            }
        return self._paginate_dataframe(
            df=df,
            page=page,
            page_size=page_size,
            search=search,
            churn_filter=churn_filter,
            plan_filter=plan_filter,
            contract_filter=contract_filter,
            sort_by=sort_by,
            sort_asc=sort_asc,
        )

    def export_csv(self) -> io.BytesIO:
        df, _ = self._fetch_dataset_row(user_id=0)
        if df is None:
            raise ValueError("No dataset currently loaded to export.")
        buffer = io.BytesIO()
        df.to_csv(buffer, index=False, encoding="utf-8")
        buffer.seek(0)
        return buffer

    def export_excel(self) -> io.BytesIO:
        df, _ = self._fetch_dataset_row(user_id=0)
        if df is None:
            raise ValueError("No dataset currently loaded to export.")
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="Synthetic_Telecom_Data", index=False)
        buffer.seek(0)
        return buffer


# Global singleton storage service (contains zero mutable dataset state)
dataset_manager = DatasetManager()


def get_dataset_manager() -> DatasetManager:
    """FastAPI dependency returning the DatasetManager service."""
    return dataset_manager
