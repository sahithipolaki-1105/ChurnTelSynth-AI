"""
ChurnTelSynth AI - Multi-User Dataset Storage and Export Manager
Handles per-user dataset persistence across SQLite (local/tests) and PostgreSQL (Vercel/Neon),
safe migrations, ownership-scoped queries, pagination, ML evaluation history,
and CSV/Excel exports without shared global dataset state or import-time DB connections.
"""

from datetime import datetime, timezone
import io
import json
import sqlite3
import threading
from typing import Any, Dict, List, Optional, Tuple
import zlib

import pandas as pd

from .db_config import (
    DIALECT_POSTGRESQL,
    DIALECT_SQLITE,
    adapt_sql_placeholders,
    create_sqlite_connection,
    database_connection,
    enable_wal_mode,
    resolve_database_dialect,
    resolve_database_path,
)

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
    """Thread-safe, user-isolated dataset and evaluation store supporting SQLite and PostgreSQL."""

    def __init__(self, db_path: Optional[str] = None, auto_init: bool = True):
        self._db_path_override = db_path
        self._lock = threading.RLock()
        self._initialized = False
        self._conn: Optional[sqlite3.Connection] = None
        self.db_path: Optional[str] = None

        if auto_init:
            self._init_db()

    def _configure_sqlite_target(self) -> str:
        """Resolves SQLite path and initializes shared :memory: connection if needed."""
        if self.db_path is None:
            self.db_path = resolve_database_path(self._db_path_override)
        if self.db_path == ":memory:" and self._conn is None:
            self._conn = create_sqlite_connection(":memory:")
        return self.db_path

    def _get_connection(self) -> sqlite3.Connection:
        """Returns a SQLite connection (used by SQLite tests inspecting connection PRAGMAs)."""
        resolved = self._configure_sqlite_target()
        if self._conn is not None:
            return self._conn
        return create_sqlite_connection(resolved)

    def _close_connection(self, conn: sqlite3.Connection) -> None:
        if self._conn is None:
            conn.close()

    def _ensure_initialized(self) -> None:
        """Lazily and thread-safely initializes storage tables before the first operation."""
        if self._initialized:
            return
        self._init_db()

    def _init_db(self) -> None:
        """
        Initializes multi-user tables and safely migrates legacy `dataset_history`
        without deleting or overwriting existing records.
        """
        with self._lock:
            if self._initialized:
                return

            dialect = resolve_database_dialect(self._db_path_override)
            effective_db_path = self._configure_sqlite_target() if dialect == DIALECT_SQLITE else None

            with database_connection(
                db_path=self._db_path_override,
                shared_memory_conn=self._conn,
            ) as (conn, active_dialect):
                if active_dialect == DIALECT_SQLITE and self._conn is None and effective_db_path:
                    enable_wal_mode(conn, effective_db_path)

                if active_dialect == DIALECT_POSTGRESQL:
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS dataset_history (
                            id SERIAL PRIMARY KEY,
                            scenario TEXT,
                            record_count INTEGER,
                            churn_rate DOUBLE PRECISION,
                            created_at TIMESTAMPTZ,
                            user_id INTEGER,
                            dataset_id INTEGER
                        )
                        """
                    )
                    conn.execute("ALTER TABLE dataset_history ADD COLUMN IF NOT EXISTS user_id INTEGER")
                    conn.execute("ALTER TABLE dataset_history ADD COLUMN IF NOT EXISTS dataset_id INTEGER")

                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS datasets (
                            id SERIAL PRIMARY KEY,
                            user_id INTEGER NOT NULL,
                            scenario TEXT NOT NULL,
                            record_count INTEGER NOT NULL,
                            churn_rate DOUBLE PRECISION NOT NULL,
                            metadata_json TEXT NOT NULL,
                            data_blob BYTEA NOT NULL,
                            created_at TIMESTAMPTZ NOT NULL
                        )
                        """
                    )
                    conn.execute(
                        """
                        CREATE INDEX IF NOT EXISTS idx_datasets_user_created
                        ON datasets (user_id, created_at DESC, id DESC)
                        """
                    )

                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS model_evaluations (
                            id SERIAL PRIMARY KEY,
                            user_id INTEGER NOT NULL,
                            dataset_id INTEGER NOT NULL,
                            model_name TEXT NOT NULL,
                            test_size DOUBLE PRECISION NOT NULL,
                            evaluation_json TEXT NOT NULL,
                            created_at TIMESTAMPTZ NOT NULL
                        )
                        """
                    )
                    conn.execute(
                        """
                        CREATE INDEX IF NOT EXISTS idx_model_evals_user_created
                        ON model_evaluations (user_id, created_at DESC, id DESC)
                        """
                    )
                else:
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

                    # Safe SQLite migration: add user_id and dataset_id columns if missing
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

            self._initialized = True

    @staticmethod
    def _format_created_at(value: Any) -> str:
        if isinstance(value, datetime):
            return value.isoformat()
        return str(value)

    @staticmethod
    def _serialize_dataframe(df: pd.DataFrame) -> bytes:
        csv_bytes = df.to_csv(index=False).encode("utf-8")
        return zlib.compress(csv_bytes, level=6)

    @staticmethod
    def _deserialize_dataframe(blob: Any) -> pd.DataFrame:
        raw_csv = zlib.decompress(bytes(blob))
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
        created_at_dt = datetime.now(timezone.utc)
        created_at_iso = created_at_dt.isoformat()

        meta: Dict[str, Any] = {
            "user_id": user_id,
            "scenario": scenario_str,
            "record_count": total,
            "churn_rate": churn_rate,
            "created_at": created_at_iso,
            "config": config or {},
        }
        if extra_meta:
            meta.update(extra_meta)

        blob = bytes(self._serialize_dataframe(df))

        with self._lock:
            self._ensure_initialized()
            with database_connection(
                db_path=self._db_path_override,
                shared_memory_conn=self._conn,
            ) as (conn, dialect):
                created_at_param = created_at_dt if dialect == DIALECT_POSTGRESQL else created_at_iso

                insert_dataset_sql = (
                    "INSERT INTO datasets ("
                    "user_id, scenario, record_count, churn_rate, metadata_json, data_blob, created_at"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?)"
                )
                if dialect == DIALECT_POSTGRESQL:
                    sql = adapt_sql_placeholders(insert_dataset_sql + " RETURNING id", dialect)
                    cur = conn.execute(
                        sql,
                        (user_id, scenario_str, total, churn_rate, json.dumps(meta), blob, created_at_param),
                    )
                    dataset_id = int(cur.fetchone()["id"])
                else:
                    cur = conn.execute(
                        insert_dataset_sql,
                        (user_id, scenario_str, total, churn_rate, json.dumps(meta), blob, created_at_param),
                    )
                    dataset_id = int(cur.lastrowid)

                meta["dataset_id"] = dataset_id

                update_sql = adapt_sql_placeholders(
                    "UPDATE datasets SET metadata_json = ? WHERE id = ? AND user_id = ?",
                    dialect,
                )
                conn.execute(update_sql, (json.dumps(meta), dataset_id, user_id))

                history_sql = adapt_sql_placeholders(
                    "INSERT INTO dataset_history (scenario, record_count, churn_rate, created_at, user_id, dataset_id) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    dialect,
                )
                conn.execute(
                    history_sql,
                    (scenario_str, total, churn_rate, created_at_param, user_id, dataset_id),
                )

            return meta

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
            self._ensure_initialized()
            with database_connection(
                db_path=self._db_path_override,
                shared_memory_conn=self._conn,
            ) as (conn, dialect):
                sql = adapt_sql_placeholders(
                    "SELECT id, scenario, record_count, churn_rate, metadata_json, created_at "
                    "FROM datasets WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                    dialect,
                )
                rows = conn.execute(sql, (uid, limit)).fetchall()

                items: List[Dict[str, Any]] = []
                for row in rows:
                    meta = json.loads(row["metadata_json"])
                    items.append(
                        {
                            "dataset_id": row["id"],
                            "scenario": row["scenario"],
                            "record_count": row["record_count"],
                            "churn_rate": row["churn_rate"],
                            "created_at": self._format_created_at(row["created_at"]),
                            "gemini_status": meta.get("gemini_status"),
                            "gemini_used": meta.get("gemini_used", False),
                        }
                    )
                return items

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
            self._ensure_initialized()
            with database_connection(
                db_path=self._db_path_override,
                shared_memory_conn=self._conn,
            ) as (conn, dialect):
                if dataset_id is not None:
                    sql = adapt_sql_placeholders(
                        "SELECT id, metadata_json, data_blob FROM datasets WHERE id = ? AND user_id = ?",
                        dialect,
                    )
                    row = conn.execute(sql, (dataset_id, user_id)).fetchone()
                else:
                    sql = adapt_sql_placeholders(
                        "SELECT id, metadata_json, data_blob FROM datasets WHERE user_id = ? ORDER BY id DESC LIMIT 1",
                        dialect,
                    )
                    row = conn.execute(sql, (user_id,)).fetchone()

                if row is None:
                    return None, None

                meta = json.loads(row["metadata_json"])
                meta["dataset_id"] = row["id"]
                df = self._deserialize_dataframe(row["data_blob"])
                return df, meta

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
        created_at_dt = datetime.now(timezone.utc)
        created_at_iso = created_at_dt.isoformat()

        with self._lock:
            self._ensure_initialized()
            with database_connection(
                db_path=self._db_path_override,
                shared_memory_conn=self._conn,
            ) as (conn, dialect):
                owner_sql = adapt_sql_placeholders(
                    "SELECT id FROM datasets WHERE id = ? AND user_id = ?",
                    dialect,
                )
                owner_row = conn.execute(owner_sql, (dataset_id, uid)).fetchone()
                if owner_row is None:
                    raise ValueError("Dataset not found or does not belong to user.")

                created_at_param = created_at_dt if dialect == DIALECT_POSTGRESQL else created_at_iso
                base_sql = (
                    "INSERT INTO model_evaluations ("
                    "user_id, dataset_id, model_name, test_size, evaluation_json, created_at"
                    ") VALUES (?, ?, ?, ?, ?, ?)"
                )
                if dialect == DIALECT_POSTGRESQL:
                    sql = adapt_sql_placeholders(base_sql + " RETURNING id", dialect)
                    cur = conn.execute(
                        sql,
                        (uid, dataset_id, model_name, float(test_size), json.dumps(evaluation), created_at_param),
                    )
                    return int(cur.fetchone()["id"])

                cur = conn.execute(
                    base_sql,
                    (uid, dataset_id, model_name, float(test_size), json.dumps(evaluation), created_at_param),
                )
                return int(cur.lastrowid)

    def list_model_evaluations_for_user(
        self,
        user_id: int,
        dataset_id: Optional[int] = None,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        uid = self._validate_real_user_id(user_id)
        with self._lock:
            self._ensure_initialized()
            with database_connection(
                db_path=self._db_path_override,
                shared_memory_conn=self._conn,
            ) as (conn, dialect):
                if dataset_id is not None:
                    sql = adapt_sql_placeholders(
                        "SELECT id, dataset_id, model_name, test_size, evaluation_json, created_at "
                        "FROM model_evaluations WHERE user_id = ? AND dataset_id = ? ORDER BY id DESC LIMIT ?",
                        dialect,
                    )
                    rows = conn.execute(sql, (uid, dataset_id, limit)).fetchall()
                else:
                    sql = adapt_sql_placeholders(
                        "SELECT id, dataset_id, model_name, test_size, evaluation_json, created_at "
                        "FROM model_evaluations WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                        dialect,
                    )
                    rows = conn.execute(sql, (uid, limit)).fetchall()

                results: List[Dict[str, Any]] = []
                for row in rows:
                    eval_data = json.loads(row["evaluation_json"])
                    eval_data["evaluation_id"] = row["id"]
                    eval_data["dataset_id"] = row["dataset_id"]
                    eval_data["created_at"] = self._format_created_at(row["created_at"])
                    results.append(eval_data)
                return results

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


# Global singleton storage service (lazy initialization: no DB connection at import time)
dataset_manager = DatasetManager(auto_init=False)


def init_dataset_manager() -> None:
    """Initialize dataset storage during application startup."""
    dataset_manager._init_db()


def get_dataset_manager() -> DatasetManager:
    """FastAPI dependency returning the DatasetManager service."""
    return dataset_manager
