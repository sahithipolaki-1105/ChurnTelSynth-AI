"""
ChurnTelSynth AI - Centralized SQLite Database Configuration
Resolves DATABASE_PATH consistently across storage and authentication layers,
ensures parent directories exist, and configures 30s connection timeouts and WAL mode.
"""

import os
import sqlite3
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

_BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent
_ENV_PATH = _BACKEND_ROOT / ".env"
if _ENV_PATH.exists():
    load_dotenv(dotenv_path=_ENV_PATH)
else:
    load_dotenv()

DEFAULT_SQLITE_PATH = _BACKEND_ROOT / "churn_synth.db"
SQLITE_TIMEOUT_SECONDS = 30.0


def resolve_database_path(db_path: Optional[str] = None) -> str:
    """
    Resolves the SQLite database path:
    1. Uses explicit `db_path` if provided (e.g., from test fixtures).
    2. Otherwise reads `DATABASE_PATH` environment variable if set and non-empty.
    3. Otherwise defaults to `backend/churn_synth.db`.

    Automatically creates the parent directory for file-backed databases.
    """
    candidate = db_path.strip() if isinstance(db_path, str) else ""
    if not candidate:
        candidate = os.getenv("DATABASE_PATH", "").strip()

    if candidate == ":memory:":
        return ":memory:"

    target_path = Path(candidate).expanduser() if candidate else DEFAULT_SQLITE_PATH
    resolved_path = target_path.resolve()
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    return str(resolved_path)


def get_database_path() -> str:
    """Returns the configured SQLite database path from DATABASE_PATH or the default path."""
    return resolve_database_path()


def create_sqlite_connection(db_path: str) -> sqlite3.Connection:
    """Opens a SQLite connection with a 30-second timeout, Row factory, and foreign keys enabled."""
    conn = sqlite3.connect(
        db_path,
        timeout=SQLITE_TIMEOUT_SECONDS,
        check_same_thread=False,
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def enable_wal_mode(conn: sqlite3.Connection, db_path: str) -> None:
    """Enables Write-Ahead Logging (WAL) for file-backed SQLite databases."""
    if db_path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
