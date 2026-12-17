"""
ChurnTelSynth AI - Authentication Database Models & Repository
Manages the `users` table inside the existing SQLite database without altering existing tables.
"""

import sqlite3
import threading
from datetime import datetime, timezone
from typing import Optional, Dict, Any

from ..storage.db_config import (
    create_sqlite_connection,
    enable_wal_mode,
    get_database_path,
    resolve_database_path,
)

# Default path resolves DATABASE_PATH or falls back to backend/churn_synth.db
DEFAULT_DB_PATH = get_database_path()


class UserRepository:
    """SQLite persistence layer for user accounts."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = resolve_database_path(db_path)
        self._lock = threading.RLock()
        self._conn: Optional[sqlite3.Connection] = None
        if self.db_path == ":memory:":
            self._conn = create_sqlite_connection(":memory:")
        self.init_users_table()

    def _get_connection(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        return create_sqlite_connection(self.db_path)

    def _close_connection(self, conn: sqlite3.Connection) -> None:
        if self._conn is None:
            conn.close()

    def init_users_table(self) -> None:
        """Creates the `users` table if it does not exist, preserving all existing tables and data."""
        with self._lock:
            conn = self._get_connection()
            try:
                if self._conn is None:
                    enable_wal_mode(conn, self.db_path)
                with conn:
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS users (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            full_name TEXT NOT NULL,
                            email TEXT NOT NULL UNIQUE,
                            password_hash TEXT NOT NULL,
                            created_at TIMESTAMP NOT NULL
                        )
                        """
                    )
                    conn.execute(
                        """
                        CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email
                        ON users (email)
                        """
                    )
            finally:
                self._close_connection(conn)

    @staticmethod
    def _row_to_user(row: sqlite3.Row, include_hash: bool = False) -> Dict[str, Any]:
        user = {
            "id": row["id"],
            "full_name": row["full_name"],
            "email": row["email"],
            "created_at": str(row["created_at"]),
        }
        if include_hash:
            user["password_hash"] = row["password_hash"]
        return user

    def create_user(self, full_name: str, email: str, password_hash: str) -> Dict[str, Any]:
        """Inserts a new user into SQLite and returns the sanitized user record."""
        normalized_email = email.strip().lower()
        created_at = datetime.now(timezone.utc).isoformat()
        with self._lock:
            conn = self._get_connection()
            try:
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO users (full_name, email, password_hash, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (full_name.strip(), normalized_email, password_hash, created_at),
                )
                conn.commit()
                user_id = cur.lastrowid
                return {
                    "id": user_id,
                    "full_name": full_name.strip(),
                    "email": normalized_email,
                    "created_at": created_at,
                }
            finally:
                self._close_connection(conn)

    def get_user_by_email(self, email: str, include_hash: bool = False) -> Optional[Dict[str, Any]]:
        """Fetches a user by normalized email address."""
        normalized_email = email.strip().lower()
        with self._lock:
            conn = self._get_connection()
            try:
                cur = conn.cursor()
                cur.execute(
                    """
                    SELECT id, full_name, email, password_hash, created_at
                    FROM users
                    WHERE email = ?
                    """,
                    (normalized_email,),
                )
                row = cur.fetchone()
                if row is None:
                    return None
                return self._row_to_user(row, include_hash=include_hash)
            finally:
                self._close_connection(conn)

    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Fetches a sanitized user record by primary key ID."""
        with self._lock:
            conn = self._get_connection()
            try:
                cur = conn.cursor()
                cur.execute(
                    """
                    SELECT id, full_name, email, password_hash, created_at
                    FROM users
                    WHERE id = ?
                    """,
                    (user_id,),
                )
                row = cur.fetchone()
                if row is None:
                    return None
                return self._row_to_user(row, include_hash=False)
            finally:
                self._close_connection(conn)


# Default singleton repository instance
user_repository = UserRepository()


def get_user_repository() -> UserRepository:
    """FastAPI dependency returning the UserRepository instance."""
    return user_repository


def init_users_table() -> None:
    """Ensures the users table exists in the default SQLite database."""
    user_repository.init_users_table()
