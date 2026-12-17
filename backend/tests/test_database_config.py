"""
Phase 1 Database Configuration Tests for ChurnTelSynth AI
Verifies DATABASE_PATH resolution, parent directory creation, shared DB usage across
UserRepository and DatasetManager, WAL mode, 30s timeout, and preservation of existing DB records.
"""

import os
import sqlite3
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import psycopg
import psycopg.errors
from psycopg.rows import dict_row
import pytest

# Ensure backend directory is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.auth.models import UserRepository
from app.generator.telecom_synth import TelecomSynthEngine
from app.storage.dataset_manager import DatasetManager
from app.storage.db_config import (
    DEFAULT_SQLITE_PATH,
    DIALECT_POSTGRESQL,
    DIALECT_SQLITE,
    DuplicateRecordError,
    POSTGRES_CONNECT_TIMEOUT_SECONDS,
    SQLITE_TIMEOUT_SECONDS,
    adapt_sql_placeholders,
    create_postgres_connection,
    create_sqlite_connection,
    database_connection,
    get_database_path,
    map_integrity_error,
    resolve_database_dialect,
)


def test_default_database_path_when_env_unset(monkeypatch):
    """When DATABASE_PATH is unset or blank, default resolves to backend/churn_synth.db."""
    monkeypatch.delenv("DATABASE_PATH", raising=False)
    assert Path(get_database_path()) == DEFAULT_SQLITE_PATH.resolve()

    monkeypatch.setenv("DATABASE_PATH", "   ")
    assert Path(get_database_path()) == DEFAULT_SQLITE_PATH.resolve()


def test_database_path_env_creates_parent_dir_and_unifies_auth_and_datasets(tmp_path, monkeypatch):
    """
    Setting DATABASE_PATH to a nested non-existent directory must:
    1. Automatically create parent directories.
    2. Direct both UserRepository and DatasetManager to the exact same SQLite file.
    3. Enable WAL mode and 30s timeout without creating a second database.
    """
    custom_db = tmp_path / "persistent" / "var" / "data" / "churn_synth.db"
    assert not custom_db.parent.exists()

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_PATH", str(custom_db))

    user_repo = UserRepository()
    ds_mgr = DatasetManager()

    assert Path(user_repo.db_path) == custom_db.resolve()
    assert Path(ds_mgr.db_path) == custom_db.resolve()
    assert custom_db.exists()
    assert SQLITE_TIMEOUT_SECONDS == 30.0

    # Verify WAL mode is enabled on the custom DB
    conn = sqlite3.connect(str(custom_db))
    journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    conn.close()

    assert str(journal_mode).lower() == "wal"
    assert {"users", "datasets", "dataset_history", "model_evaluations"}.issubset(tables)

    # Verify auth + dataset operations share the exact same database
    created_user = user_repo.create_user("Render User", "render@example.com", "hashed_pw_placeholder")
    engine = TelecomSynthEngine(seed=42)
    df = engine.generate(n_records=60, scenario="mixed_usage")
    meta = ds_mgr.save_dataset_for_user(
        user_id=created_user["id"],
        df=df,
        scenario="mixed_usage",
    )

    assert meta["record_count"] == 60
    assert len(ds_mgr.list_user_datasets(user_id=created_user["id"])) == 1
    assert user_repo.get_user_by_email("render@example.com") is not None


def test_existing_local_database_records_remain_intact():
    """Verify the existing local backend/churn_synth.db retains its tables and records untouched."""
    local_db = DEFAULT_SQLITE_PATH.resolve()
    assert local_db.exists()

    conn = sqlite3.connect(str(local_db))
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    history_count = conn.execute("SELECT COUNT(*) FROM dataset_history").fetchone()[0]
    users_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    conn.close()

    assert {"users", "datasets", "dataset_history", "model_evaluations"}.issubset(tables)
    assert history_count >= 53
    assert users_count >= 3


def test_sqlite_busy_timeout_is_30000_on_connections(tmp_path):
    """Verify actual SQLite connections opened by both repositories report PRAGMA busy_timeout = 30000."""
    db_file = tmp_path / "timeout_check.db"
    user_repo = UserRepository(db_path=str(db_file))
    ds_mgr = DatasetManager(db_path=str(db_file))

    user_conn = user_repo._get_connection()
    try:
        assert user_conn.execute("PRAGMA busy_timeout").fetchone()[0] == 30000
    finally:
        user_repo._close_connection(user_conn)

    ds_conn = ds_mgr._get_connection()
    try:
        assert ds_conn.execute("PRAGMA busy_timeout").fetchone()[0] == 30000
    finally:
        ds_mgr._close_connection(ds_conn)


def test_explicit_db_path_overrides_work_independently(tmp_path, monkeypatch):
    """Both UserRepository and DatasetManager can independently target explicit custom db_path files."""
    env_db = tmp_path / "env_default.db"
    user_custom_db = tmp_path / "auth_only" / "users_custom.db"
    ds_custom_db = tmp_path / "datasets_only" / "datasets_custom.db"

    monkeypatch.setenv("DATABASE_PATH", str(env_db))

    user_repo = UserRepository(db_path=str(user_custom_db))
    ds_mgr = DatasetManager(db_path=str(ds_custom_db))

    assert Path(user_repo.db_path) == user_custom_db.resolve()
    assert Path(ds_mgr.db_path) == ds_custom_db.resolve()
    assert user_custom_db.exists()
    assert ds_custom_db.exists()
    assert not env_db.exists()

    created = user_repo.create_user("Custom Auth", "custom.auth@example.com", "hashed_pw")
    assert user_repo.get_user_by_id(created["id"])["email"] == "custom.auth@example.com"

    engine = TelecomSynthEngine(seed=7)
    df = engine.generate(n_records=55, scenario="low_churn")
    meta = ds_mgr.save_dataset_for_user(user_id=created["id"], df=df, scenario="low_churn")
    assert meta["record_count"] == 55
    assert len(ds_mgr.list_user_datasets(user_id=created["id"])) == 1


def test_in_memory_databases_operate_independently_and_persist_across_operations(monkeypatch):
    """Each repository supports :memory: independently and retains data across multiple operations."""
    monkeypatch.delenv("DATABASE_PATH", raising=False)

    user_repo = UserRepository(db_path=":memory:")
    ds_mgr = DatasetManager(db_path=":memory:")

    assert user_repo.db_path == ":memory:"
    assert ds_mgr.db_path == ":memory:"

    # Verify busy_timeout on in-memory connections too
    assert user_repo._get_connection().execute("PRAGMA busy_timeout").fetchone()[0] == 30000
    assert ds_mgr._get_connection().execute("PRAGMA busy_timeout").fetchone()[0] == 30000

    # Multiple operations on UserRepository :memory:
    u1 = user_repo.create_user("Mem User One", "mem1@example.com", "hash1")
    u2 = user_repo.create_user("Mem User Two", "mem2@example.com", "hash2")
    assert user_repo.get_user_by_email("mem1@example.com")["id"] == u1["id"]
    assert user_repo.get_user_by_id(u2["id"])["email"] == "mem2@example.com"

    # Multiple operations on DatasetManager :memory:
    engine = TelecomSynthEngine(seed=99)
    df1 = engine.generate(n_records=50, scenario="mixed_usage")
    df2 = engine.generate(n_records=75, scenario="high_churn")
    m1 = ds_mgr.save_dataset_for_user(user_id=u1["id"], df=df1, scenario="mixed_usage")
    m2 = ds_mgr.save_dataset_for_user(user_id=u1["id"], df=df2, scenario="high_churn")

    listed = ds_mgr.list_user_datasets(user_id=u1["id"])
    assert len(listed) == 2
    assert listed[0]["dataset_id"] == m2["dataset_id"]
    loaded_df, loaded_meta = ds_mgr.get_dataset_for_user(user_id=u1["id"], dataset_id=m1["dataset_id"])
    assert len(loaded_df) == 50
    assert loaded_meta["dataset_id"] == m1["dataset_id"]


def test_explicit_db_path_takes_precedence_over_database_url(tmp_path, monkeypatch):
    """Explicit db_path must select SQLite even when DATABASE_URL is configured."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-demo.aws.neon.tech/neondb?sslmode=require")

    assert resolve_database_dialect() == DIALECT_POSTGRESQL
    assert resolve_database_dialect(db_path=":memory:") == DIALECT_SQLITE
    assert resolve_database_dialect(db_path=str(tmp_path / "override.db")) == DIALECT_SQLITE

    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert resolve_database_dialect() == DIALECT_SQLITE


def test_postgres_connection_configuration_with_mock(monkeypatch):
    """Verify psycopg.connect receives dict_row, prepare_threshold=None, connect_timeout=15, and SSL URL."""
    sample_url = "postgresql://user:pass@ep-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require"
    monkeypatch.setenv("DATABASE_URL", sample_url)

    mock_conn = MagicMock()
    with patch("psycopg.connect", return_value=mock_conn) as mock_connect:
        conn = create_postgres_connection()
        assert conn is mock_conn
        mock_connect.assert_called_once_with(
            sample_url,
            row_factory=dict_row,
            prepare_threshold=None,
            connect_timeout=POSTGRES_CONNECT_TIMEOUT_SECONDS,
        )
        assert POSTGRES_CONNECT_TIMEOUT_SECONDS == 15


def test_postgres_connection_validation_errors(monkeypatch):
    """Missing or non-PostgreSQL DATABASE_URL values must fail clearly."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        create_postgres_connection()

    with pytest.raises(ValueError, match="postgresql://"):
        create_postgres_connection("sqlite:///local.db")


def test_database_connection_lifecycle_closes_on_success_and_exception(monkeypatch):
    """database_connection must commit/close on success and rollback/close on exceptions."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require")

    mock_conn = MagicMock()
    with patch("psycopg.connect", return_value=mock_conn):
        with database_connection() as (conn, dialect):
            assert conn is mock_conn
            assert dialect == DIALECT_POSTGRESQL

    mock_conn.commit.assert_called_once()
    mock_conn.rollback.assert_not_called()
    mock_conn.close.assert_called_once()

    mock_conn_err = MagicMock()
    with patch("psycopg.connect", return_value=mock_conn_err):
        with pytest.raises(RuntimeError, match="boom"):
            with database_connection() as (conn, dialect):
                assert dialect == DIALECT_POSTGRESQL
                raise RuntimeError("boom")

    mock_conn_err.commit.assert_not_called()
    mock_conn_err.rollback.assert_called_once()
    mock_conn_err.close.assert_called_once()


def test_adapt_sql_placeholders_preserves_literals_and_comments():
    """
    Placeholder adaptation must convert ? to %s only for SQL parameter markers,
    preserving ? inside string literals, quoted identifiers, and SQL comments.
    """
    sql = (
        "-- Why is this ? in a line comment\n"
        "SELECT \"col?name\", 'what''s up?' FROM users /* block ? comment */ "
        "WHERE email = ? AND note = 'is it ok?' AND id = ?"
    )

    assert adapt_sql_placeholders(sql, DIALECT_SQLITE) == sql

    pg_sql = adapt_sql_placeholders(sql, DIALECT_POSTGRESQL)
    expected_pg = (
        "-- Why is this ? in a line comment\n"
        "SELECT \"col?name\", 'what''s up?' FROM users /* block ? comment */ "
        "WHERE email = %s AND note = 'is it ok?' AND id = %s"
    )
    assert pg_sql == expected_pg


def test_map_integrity_error_maps_sqlite_and_psycopg_to_duplicate_record_error():
    """DuplicateRecordError must map unique violations while preserving non-unique integrity errors."""
    mapped_sqlite = map_integrity_error(sqlite3.IntegrityError("UNIQUE constraint failed: users.email"))
    assert isinstance(mapped_sqlite, DuplicateRecordError)

    mapped_pg = map_integrity_error(psycopg.errors.UniqueViolation("duplicate key value violates unique constraint"))
    assert isinstance(mapped_pg, DuplicateRecordError)

    unrelated = ValueError("other error")
    assert map_integrity_error(unrelated) is unrelated


def test_postgres_error_classification_preserves_non_unique_violations():
    """
    PostgreSQL UniqueViolation maps to DuplicateRecordError, while NotNullViolation,
    ForeignKeyViolation, and CheckViolation remain unchanged.
    """
    unique_err = psycopg.errors.UniqueViolation("duplicate key")
    assert isinstance(map_integrity_error(unique_err), DuplicateRecordError)

    for non_unique_err in (
        psycopg.errors.NotNullViolation("null value in column violates not-null constraint"),
        psycopg.errors.ForeignKeyViolation("insert or update violates foreign key constraint"),
        psycopg.errors.CheckViolation("new row violates check constraint"),
    ):
        mapped = map_integrity_error(non_unique_err)
        assert mapped is non_unique_err
        assert not isinstance(mapped, DuplicateRecordError)


def test_sqlite_error_classification_with_real_constraints():
    """
    Real SQLite UNIQUE and PRIMARY KEY violations map to DuplicateRecordError,
    while NOT NULL, FOREIGN KEY, and CHECK violations remain sqlite3.IntegrityError.
    """
    conn = create_sqlite_connection(":memory:")
    try:
        conn.execute("CREATE TABLE parents (id INTEGER PRIMARY KEY)")
        conn.execute(
            """
            CREATE TABLE items (
                id INTEGER PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                parent_id INTEGER REFERENCES parents(id),
                age INTEGER CHECK (age >= 18)
            )
            """
        )
        conn.execute("INSERT INTO parents (id) VALUES (1)")
        conn.execute("INSERT INTO items (id, email, parent_id, age) VALUES (1, 'a@example.com', 1, 25)")

        # 1. UNIQUE constraint violation -> DuplicateRecordError
        with pytest.raises(sqlite3.IntegrityError) as unique_exc:
            conn.execute("INSERT INTO items (id, email, parent_id, age) VALUES (2, 'a@example.com', 1, 30)")
        assert isinstance(map_integrity_error(unique_exc.value), DuplicateRecordError)

        # 2. PRIMARY KEY constraint violation -> DuplicateRecordError
        with pytest.raises(sqlite3.IntegrityError) as pk_exc:
            conn.execute("INSERT INTO items (id, email, parent_id, age) VALUES (1, 'b@example.com', 1, 30)")
        assert isinstance(map_integrity_error(pk_exc.value), DuplicateRecordError)

        # 3. NOT NULL constraint violation -> preserved sqlite3.IntegrityError
        with pytest.raises(sqlite3.IntegrityError) as nn_exc:
            conn.execute("INSERT INTO items (id, email, parent_id, age) VALUES (3, NULL, 1, 30)")
        mapped_nn = map_integrity_error(nn_exc.value)
        assert mapped_nn is nn_exc.value
        assert not isinstance(mapped_nn, DuplicateRecordError)

        # 4. FOREIGN KEY constraint violation -> preserved sqlite3.IntegrityError
        with pytest.raises(sqlite3.IntegrityError) as fk_exc:
            conn.execute("INSERT INTO items (id, email, parent_id, age) VALUES (4, 'fk@example.com', 999, 30)")
        mapped_fk = map_integrity_error(fk_exc.value)
        assert mapped_fk is fk_exc.value
        assert not isinstance(mapped_fk, DuplicateRecordError)

        # 5. CHECK constraint violation -> preserved sqlite3.IntegrityError
        with pytest.raises(sqlite3.IntegrityError) as chk_exc:
            conn.execute("INSERT INTO items (id, email, parent_id, age) VALUES (5, 'chk@example.com', 1, 10)")
        mapped_chk = map_integrity_error(chk_exc.value)
        assert mapped_chk is chk_exc.value
        assert not isinstance(mapped_chk, DuplicateRecordError)
    finally:
        conn.close()


def test_database_url_precedence_over_database_path(tmp_path, monkeypatch):
    """When db_path is omitted, DATABASE_URL selects PostgreSQL and overrides DATABASE_PATH."""
    sqlite_file = tmp_path / "ignored_when_pg.db"
    monkeypatch.setenv("DATABASE_PATH", str(sqlite_file))
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require")

    assert resolve_database_dialect() == DIALECT_POSTGRESQL

    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert resolve_database_dialect() == DIALECT_SQLITE


def test_sqlite_shared_memory_connection_lifecycle_not_closed_and_rolls_back():
    """Shared :memory: connections remain open across success and rolled-back exceptions."""
    mem_conn = create_sqlite_connection(":memory:")
    try:
        mem_conn.execute("CREATE TABLE t (val TEXT)")

        with database_connection(shared_memory_conn=mem_conn) as (conn, dialect):
            assert conn is mem_conn
            assert dialect == DIALECT_SQLITE
            conn.execute("INSERT INTO t (val) VALUES ('committed')")

        # Still open and committed row is visible
        assert mem_conn.execute("SELECT val FROM t").fetchall()[0][0] == "committed"

        with pytest.raises(RuntimeError, match="force rollback"):
            with database_connection(shared_memory_conn=mem_conn) as (conn, dialect):
                assert conn is mem_conn
                conn.execute("INSERT INTO t (val) VALUES ('rolled_back')")
                raise RuntimeError("force rollback")

        # Still open and rolled-back row was not persisted
        rows = [row[0] for row in mem_conn.execute("SELECT val FROM t").fetchall()]
        assert rows == ["committed"]
    finally:
        mem_conn.close()


def test_sqlite_file_connection_lifecycle_closes_and_rolls_back(tmp_path, monkeypatch):
    """File-backed SQLite connections close on both success and exception, rolling back on error."""
    db_file = tmp_path / "lifecycle.db"
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_PATH", str(db_file))

    setup_conn = create_sqlite_connection(str(db_file))
    setup_conn.execute("CREATE TABLE items (name TEXT)")
    setup_conn.commit()
    setup_conn.close()

    tracked = []

    class TrackedConn:
        def __init__(self, inner):
            self._inner = inner
            self.closed = False
            self.rolled_back = False
            self.committed = False

        def execute(self, *args, **kwargs):
            return self._inner.execute(*args, **kwargs)

        def commit(self):
            self.committed = True
            return self._inner.commit()

        def rollback(self):
            self.rolled_back = True
            return self._inner.rollback()

        def close(self):
            self.closed = True
            return self._inner.close()

    def _tracked_factory(path):
        wrapper = TrackedConn(create_sqlite_connection(path))
        tracked.append(wrapper)
        return wrapper

    with patch("app.storage.db_config.create_sqlite_connection", side_effect=_tracked_factory):
        with database_connection() as (conn, dialect):
            assert dialect == DIALECT_SQLITE
            conn.execute("INSERT INTO items (name) VALUES ('ok')")

        assert tracked[-1].committed is True
        assert tracked[-1].rolled_back is False
        assert tracked[-1].closed is True

        with pytest.raises(RuntimeError, match="sqlite error"):
            with database_connection() as (conn, dialect):
                conn.execute("INSERT INTO items (name) VALUES ('fail')")
                raise RuntimeError("sqlite error")

        assert tracked[-1].committed is False
        assert tracked[-1].rolled_back is True
        assert tracked[-1].closed is True

    verify_conn = create_sqlite_connection(str(db_file))
    try:
        names = [row[0] for row in verify_conn.execute("SELECT name FROM items").fetchall()]
        assert names == ["ok"]
    finally:
        verify_conn.close()
