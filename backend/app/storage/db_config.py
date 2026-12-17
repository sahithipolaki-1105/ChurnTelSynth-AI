"""
ChurnTelSynth AI - Dual Database Configuration & Connection Adapter
Supports SQLite (local development and tests) and Neon PostgreSQL via psycopg 3
(production serverless) without storing global persistent PostgreSQL connections.
"""

from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
from typing import Any, Iterator, Optional, Tuple

from dotenv import load_dotenv

_BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent
_ENV_PATH = _BACKEND_ROOT / ".env"
if _ENV_PATH.exists():
    load_dotenv(dotenv_path=_ENV_PATH)
else:
    load_dotenv()

DEFAULT_SQLITE_PATH = _BACKEND_ROOT / "churn_synth.db"
SQLITE_TIMEOUT_SECONDS = 30.0
POSTGRES_CONNECT_TIMEOUT_SECONDS = 15

DIALECT_SQLITE = "sqlite"
DIALECT_POSTGRESQL = "postgresql"


class DuplicateRecordError(Exception):
    """Backend-agnostic exception raised on unique constraint / integrity violations."""


def is_postgres_url(url: str) -> bool:
    """Returns True when the supplied connection string targets PostgreSQL."""
    normalized = url.strip().lower()
    return normalized.startswith("postgresql://") or normalized.startswith("postgres://")


def get_database_url() -> str:
    """Returns DATABASE_URL from environment if configured, otherwise empty string."""
    return os.getenv("DATABASE_URL", "").strip()


def resolve_database_dialect(db_path: Optional[str] = None) -> str:
    """
    Determines the active database dialect:
    1. Explicit `db_path` always takes precedence and selects SQLite.
    2. Otherwise, if `DATABASE_URL` is configured, selects PostgreSQL.
    3. Otherwise defaults to SQLite.
    """
    if isinstance(db_path, str) and db_path.strip():
        return DIALECT_SQLITE
    if get_database_url():
        return DIALECT_POSTGRESQL
    return DIALECT_SQLITE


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


def create_postgres_connection(database_url: Optional[str] = None) -> Any:
    """
    Opens a short-lived PostgreSQL connection using psycopg 3 configured for
    Neon pooled serverless connections (dict_row, prepare_threshold=None,
    connect_timeout=15, and SSL via DATABASE_URL).
    """
    url = database_url.strip() if isinstance(database_url, str) and database_url.strip() else get_database_url()
    if not url:
        raise RuntimeError("DATABASE_URL environment variable is not configured for PostgreSQL.")
    if not is_postgres_url(url):
        raise ValueError("DATABASE_URL must start with postgresql:// or postgres://.")

    import psycopg
    from psycopg.rows import dict_row

    return psycopg.connect(
        url,
        row_factory=dict_row,
        prepare_threshold=None,
        connect_timeout=POSTGRES_CONNECT_TIMEOUT_SECONDS,
    )


@contextmanager
def database_connection(
    db_path: Optional[str] = None,
    shared_memory_conn: Optional[sqlite3.Connection] = None,
) -> Iterator[Tuple[Any, str]]:
    """
    Context manager providing a clean per-operation connection lifecycle.
    Commits on normal exit, rolls back on error, and always closes owned connections.
    """
    if shared_memory_conn is not None:
        try:
            yield shared_memory_conn, DIALECT_SQLITE
            shared_memory_conn.commit()
        except Exception:
            shared_memory_conn.rollback()
            raise
        return

    dialect = resolve_database_dialect(db_path=db_path)
    if dialect == DIALECT_POSTGRESQL:
        conn = create_postgres_connection()
    else:
        resolved_path = resolve_database_path(db_path)
        conn = create_sqlite_connection(resolved_path)

    try:
        yield conn, dialect
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        conn.close()


def adapt_sql_placeholders(sql: str, dialect: str) -> str:
    """
    Converts positional `?` parameter placeholders to `%s` for PostgreSQL while
    preserving `?` inside single-quoted strings, double-quoted identifiers,
    line comments (`-- ...`), and block comments (`/* ... */`).
    """
    if dialect == DIALECT_SQLITE or "?" not in sql:
        return sql

    out: list[str] = []
    i = 0
    length = len(sql)
    in_single_quote = False
    in_double_quote = False
    in_line_comment = False
    in_block_comment = False

    while i < length:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < length else ""

        if in_line_comment:
            out.append(ch)
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue

        if in_block_comment:
            out.append(ch)
            if ch == "*" and nxt == "/":
                out.append(nxt)
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue

        if in_single_quote:
            out.append(ch)
            if ch == "'" and nxt == "'":
                out.append(nxt)
                i += 2
                continue
            if ch == "'":
                in_single_quote = False
            i += 1
            continue

        if in_double_quote:
            out.append(ch)
            if ch == '"' and nxt == '"':
                out.append(nxt)
                i += 2
                continue
            if ch == '"':
                in_double_quote = False
            i += 1
            continue

        if ch == "-" and nxt == "-":
            out.append(ch)
            out.append(nxt)
            in_line_comment = True
            i += 2
            continue

        if ch == "/" and nxt == "*":
            out.append(ch)
            out.append(nxt)
            in_block_comment = True
            i += 2
            continue

        if ch == "'":
            out.append(ch)
            in_single_quote = True
            i += 1
            continue

        if ch == '"':
            out.append(ch)
            in_double_quote = True
            i += 1
            continue

        if ch == "?":
            out.append("%s")
            i += 1
            continue

        out.append(ch)
        i += 1

    return "".join(out)


def map_integrity_error(exc: Exception) -> Exception:
    """
    Maps database-specific unique/primary-key constraint violations (SQLite or psycopg 3)
    to DuplicateRecordError while preserving all other integrity errors unchanged.
    """
    if isinstance(exc, sqlite3.IntegrityError):
        error_name = getattr(exc, "sqlite_errorname", None)
        if error_name in ("SQLITE_CONSTRAINT_UNIQUE", "SQLITE_CONSTRAINT_PRIMARYKEY"):
            return DuplicateRecordError(str(exc))
        if not error_name:
            msg = str(exc).lower()
            if "unique constraint failed" in msg or "primary key must be unique" in msg:
                return DuplicateRecordError(str(exc))
        return exc

    try:
        import psycopg.errors

        if isinstance(exc, psycopg.errors.UniqueViolation):
            return DuplicateRecordError(str(exc))
    except ImportError:
        pass

    return exc
