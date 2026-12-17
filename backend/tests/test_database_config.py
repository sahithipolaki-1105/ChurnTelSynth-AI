"""
Phase 1 Database Configuration Tests for ChurnTelSynth AI
Verifies DATABASE_PATH resolution, parent directory creation, shared DB usage across
UserRepository and DatasetManager, WAL mode, 30s timeout, and preservation of existing DB records.
"""

import os
import sqlite3
import sys
from pathlib import Path

# Ensure backend directory is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.auth.models import UserRepository
from app.generator.telecom_synth import TelecomSynthEngine
from app.storage.dataset_manager import DatasetManager
from app.storage.db_config import (
    DEFAULT_SQLITE_PATH,
    SQLITE_TIMEOUT_SECONDS,
    get_database_path,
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
