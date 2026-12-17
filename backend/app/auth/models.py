"""
ChurnTelSynth AI - Authentication Database Models & Repository
Manages the `users` table across SQLite (local/tests) and PostgreSQL (Vercel/Neon)
using the centralized db_config adapter without opening connections at import time.
"""

from datetime import datetime, timezone
import sqlite3
import threading
from typing import Any, Dict, Optional

from ..storage.db_config import (
    DIALECT_POSTGRESQL,
    DIALECT_SQLITE,
    adapt_sql_placeholders,
    create_sqlite_connection,
    database_connection,
    enable_wal_mode,
    map_integrity_error,
    resolve_database_dialect,
    resolve_database_path,
)


class UserRepository:
    """Thread-safe persistence layer for user accounts supporting SQLite and PostgreSQL."""

    def __init__(self, db_path: Optional[str] = None, auto_init: bool = True):
        self._db_path_override = db_path
        self._lock = threading.RLock()
        self._initialized = False
        self._conn: Optional[sqlite3.Connection] = None
        self.db_path: Optional[str] = None

        if auto_init:
            self.init_users_table()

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
        """Lazily and thread-safely initializes the users table before the first operation."""
        if self._initialized:
            return
        self.init_users_table()

    def init_users_table(self) -> None:
        """Creates the `users` table if it does not exist, preserving all existing tables and data."""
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
                        CREATE TABLE IF NOT EXISTS users (
                            id SERIAL PRIMARY KEY,
                            full_name TEXT NOT NULL,
                            email TEXT NOT NULL UNIQUE,
                            password_hash TEXT NOT NULL,
                            created_at TIMESTAMPTZ NOT NULL
                        )
                        """
                    )
                else:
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

            self._initialized = True

    @staticmethod
    def _format_created_at(value: Any) -> str:
        if isinstance(value, datetime):
            return value.isoformat()
        return str(value)

    @classmethod
    def _row_to_user(cls, row: Any, include_hash: bool = False) -> Dict[str, Any]:
        user = {
            "id": row["id"],
            "full_name": row["full_name"],
            "email": row["email"],
            "created_at": cls._format_created_at(row["created_at"]),
        }
        if include_hash:
            user["password_hash"] = row["password_hash"]
        return user

    def create_user(self, full_name: str, email: str, password_hash: str) -> Dict[str, Any]:
        """Inserts a new user into the database and returns the sanitized user record."""
        normalized_email = email.strip().lower()
        cleaned_name = full_name.strip()
        created_at_dt = datetime.now(timezone.utc)
        created_at_iso = created_at_dt.isoformat()

        with self._lock:
            self._ensure_initialized()
            try:
                with database_connection(
                    db_path=self._db_path_override,
                    shared_memory_conn=self._conn,
                ) as (conn, dialect):
                    base_sql = (
                        "INSERT INTO users (full_name, email, password_hash, created_at) "
                        "VALUES (?, ?, ?, ?)"
                    )
                    if dialect == DIALECT_POSTGRESQL:
                        sql = adapt_sql_placeholders(base_sql + " RETURNING id", dialect)
                        cur = conn.execute(
                            sql,
                            (cleaned_name, normalized_email, password_hash, created_at_dt),
                        )
                        row = cur.fetchone()
                        user_id = int(row["id"])
                    else:
                        cur = conn.execute(
                            base_sql,
                            (cleaned_name, normalized_email, password_hash, created_at_iso),
                        )
                        user_id = int(cur.lastrowid)

                    return {
                        "id": user_id,
                        "full_name": cleaned_name,
                        "email": normalized_email,
                        "created_at": created_at_iso,
                    }
            except Exception as exc:
                mapped = map_integrity_error(exc)
                if mapped is not exc:
                    raise mapped from exc
                raise

    def get_user_by_email(self, email: str, include_hash: bool = False) -> Optional[Dict[str, Any]]:
        """Fetches a user by normalized email address."""
        normalized_email = email.strip().lower()
        with self._lock:
            self._ensure_initialized()
            with database_connection(
                db_path=self._db_path_override,
                shared_memory_conn=self._conn,
            ) as (conn, dialect):
                sql = adapt_sql_placeholders(
                    "SELECT id, full_name, email, password_hash, created_at "
                    "FROM users WHERE email = ?",
                    dialect,
                )
                cur = conn.execute(sql, (normalized_email,))
                row = cur.fetchone()
                if row is None:
                    return None
                return self._row_to_user(row, include_hash=include_hash)

    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Fetches a sanitized user record by primary key ID."""
        with self._lock:
            self._ensure_initialized()
            with database_connection(
                db_path=self._db_path_override,
                shared_memory_conn=self._conn,
            ) as (conn, dialect):
                sql = adapt_sql_placeholders(
                    "SELECT id, full_name, email, password_hash, created_at "
                    "FROM users WHERE id = ?",
                    dialect,
                )
                cur = conn.execute(sql, (user_id,))
                row = cur.fetchone()
                if row is None:
                    return None
                return self._row_to_user(row, include_hash=False)


# Default singleton repository instance (lazy initialization: no DB connection at import time)
user_repository = UserRepository(auto_init=False)


def get_user_repository() -> UserRepository:
    """FastAPI dependency returning the UserRepository instance."""
    return user_repository


def init_users_table() -> None:
    """Ensures the users table exists in the configured database."""
    user_repository.init_users_table()
