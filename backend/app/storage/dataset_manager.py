"""
ChurnTelSynth AI - Dataset Storage and Export Manager
Handles dataset persistence, SQLite metadata tracking, pagination, and CSV/Excel exports.
"""

import os
import io
import sqlite3
import pandas as pd
from typing import Dict, Any, Optional, Tuple
from datetime import datetime

DB_PATH = "churn_synth.db"

class DatasetManager:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._current_df: Optional[pd.DataFrame] = None
        self._current_meta: Dict[str, Any] = {}
        self._conn = None
        if self.db_path == ":memory:":
            self._conn = sqlite3.connect(":memory:", check_same_thread=False)
        self._init_db()

    def _get_connection(self):
        if self._conn is not None:
            return self._conn
        return sqlite3.connect(self.db_path, check_same_thread=False)

    def _init_db(self):
        conn = self._get_connection()
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS dataset_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scenario TEXT,
                record_count INTEGER,
                churn_rate REAL,
                created_at TIMESTAMP
            )
        """)
        conn.commit()
        if self._conn is None:
            conn.close()

    def set_dataset(
        self,
        df: pd.DataFrame,
        scenario: Any = "mixed_usage",
        config: Optional[Dict[str, Any]] = None,
        extra_meta: Optional[Dict[str, Any]] = None
    ):
        self._current_df = df
        total = len(df)
        churn_count = int((df["Churn"] == "Yes").sum())
        churn_rate = round((churn_count / total * 100) if total > 0 else 0.0, 2)
        scenario_str = scenario if isinstance(scenario, str) else (scenario.get("scenario", "custom") if isinstance(scenario, dict) else str(scenario))

        self._current_meta = {
            "scenario": scenario_str,
            "record_count": total,
            "churn_rate": churn_rate,
            "created_at": datetime.utcnow().isoformat(),
            "config": config or {}
        }
        if extra_meta:
            self._current_meta.update(extra_meta)

        # Log into history table
        try:
            conn = self._get_connection()
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO dataset_history (scenario, record_count, churn_rate, created_at)
                VALUES (?, ?, ?, ?)
            """, (scenario_str, total, churn_rate, datetime.utcnow()))
            conn.commit()
            if self._conn is None:
                conn.close()
        except Exception as e:
            print(f"Error logging to SQLite: {e}")

    def get_dataset(self) -> Optional[pd.DataFrame]:
        return self._current_df

    def get_metadata(self) -> Dict[str, Any]:
        return self._current_meta

    def get_preview(
        self,
        page: int = 1,
        page_size: int = 25,
        search: Optional[str] = None,
        churn_filter: Optional[str] = None,
        plan_filter: Optional[str] = None,
        contract_filter: Optional[str] = None,
        sort_by: Optional[str] = None,
        sort_asc: bool = True
    ) -> Dict[str, Any]:
        if self._current_df is None or len(self._current_df) == 0:
            return {
                "records": [],
                "total_records": 0,
                "page": page,
                "page_size": page_size,
                "total_pages": 0,
            }

        df = self._current_df.copy()

        # Filters
        if churn_filter and churn_filter != "All":
            df = df[df["Churn"] == churn_filter]

        if plan_filter and plan_filter != "All":
            df = df[df["Subscription_Plan"] == plan_filter]

        if contract_filter and contract_filter != "All":
            df = df[df["Contract_Type"] == contract_filter]

        # Search across ID and Location
        if search and search.strip():
            term = search.strip().lower()
            df = df[
                df["Customer_ID"].str.lower().str.contains(term, na=False) |
                df["Location"].str.lower().str.contains(term, na=False)
            ]

        # Sorting
        if sort_by and sort_by in df.columns:
            df = df.sort_values(by=sort_by, ascending=sort_asc)

        total_filtered = len(df)
        total_pages = max(1, (total_filtered + page_size - 1) // page_size)
        page = max(1, min(page, total_pages))

        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        page_records = df.iloc[start_idx:end_idx].to_dict(orient="records")

        return {
            "records": page_records,
            "total_records": total_filtered,
            "total_unfiltered": len(self._current_df),
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        }

    def export_csv(self) -> io.BytesIO:
        if self._current_df is None:
            raise ValueError("No dataset currently loaded to export.")
        buffer = io.BytesIO()
        self._current_df.to_csv(buffer, index=False, encoding="utf-8")
        buffer.seek(0)
        return buffer

    def export_excel(self) -> io.BytesIO:
        if self._current_df is None:
            raise ValueError("No dataset currently loaded to export.")
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            self._current_df.to_excel(writer, sheet_name="Synthetic_Telecom_Data", index=False)
        buffer.seek(0)
        return buffer

# Global singleton instance
dataset_manager = DatasetManager()
