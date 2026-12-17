"""
Mocked PostgreSQL DatasetManager Tests for ChurnTelSynth AI (Step 3)
Verifies import-time safety, PostgreSQL DDL, thread-safe retryable initialization,
RETURNING id, BYTEA (bytes and memoryview), datetime adaptation & normalization,
atomic dataset + history transactions, model evaluations, cross-user isolation,
CSV/Excel exports, rollback, connection closure, and SQLite :memory: compatibility.
"""

from datetime import datetime, timezone
import importlib
import os
import sys
import threading
from unittest.mock import patch

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.generator.telecom_synth import TelecomSynthEngine
import app.storage.dataset_manager as ds_module
from app.storage.dataset_manager import DatasetManager


class MockCursor:
    def __init__(self, row=None, rows=None):
        self._row = row
        self._rows = rows or []

    def fetchone(self):
        return self._row

    def fetchall(self):
        return self._rows


class MockPostgresConnection:
    def __init__(self, handler=None):
        self.executed = []
        self.committed = False
        self.rolled_back = False
        self.closed = False
        self._handler = handler

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        if self._handler:
            return self._handler(sql, params)
        return MockCursor()

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def test_no_database_connection_during_dataset_manager_module_import(monkeypatch):
    """Importing app.storage.dataset_manager must not open any SQLite or PostgreSQL connection."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require")

    with patch("psycopg.connect") as mock_pg, patch("sqlite3.connect") as mock_sqlite:
        importlib.reload(ds_module)
        mock_pg.assert_not_called()
        mock_sqlite.assert_not_called()

    monkeypatch.delenv("DATABASE_URL", raising=False)
    importlib.reload(ds_module)


def test_postgres_ddl_idempotent_retryable_and_thread_safe(monkeypatch):
    """
    Verifies PostgreSQL DDL (SERIAL, DOUBLE PRECISION, BYTEA, TIMESTAMPTZ, ADD COLUMN IF NOT EXISTS),
    retryability after failed init, and thread-safe single execution under concurrency.
    """
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require")

    # 1. Failed init leaves _initialized=False so retry succeeds
    fail_conns = []

    def _fail_first_factory(*args, **kwargs):
        def _handler(sql, params):
            if "CREATE TABLE IF NOT EXISTS datasets" in sql:
                raise RuntimeError("transient PG failure")
            return MockCursor()

        conn = MockPostgresConnection(handler=_handler if len(fail_conns) == 0 else None)
        fail_conns.append(conn)
        return conn

    with patch("psycopg.connect", side_effect=_fail_first_factory):
        mgr = DatasetManager(auto_init=False)
        with pytest.raises(RuntimeError, match="transient PG failure"):
            mgr._init_db()
        assert mgr._initialized is False
        assert fail_conns[0].rolled_back is True
        assert fail_conns[0].closed is True

        # Retry succeeds
        mgr._init_db()
        assert mgr._initialized is True
        assert fail_conns[1].committed is True
        assert fail_conns[1].closed is True

    # 2. Thread-safe idempotency + DDL inspection
    created_conns = []

    def _ok_factory(*args, **kwargs):
        conn = MockPostgresConnection()
        created_conns.append(conn)
        return conn

    with patch("psycopg.connect", side_effect=_ok_factory):
        mgr = DatasetManager(auto_init=False)
        errors = []

        def _worker():
            try:
                mgr._init_db()
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=_worker) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == []
        mgr._init_db()
        assert len(created_conns) == 1
        ddl_sql = "\n".join(sql for sql, _ in created_conns[0].executed)
        assert "SERIAL PRIMARY KEY" in ddl_sql
        assert "DOUBLE PRECISION" in ddl_sql
        assert "BYTEA NOT NULL" in ddl_sql
        assert "TIMESTAMPTZ" in ddl_sql
        assert "ADD COLUMN IF NOT EXISTS user_id" in ddl_sql
        assert "idx_datasets_user_created" in ddl_sql
        assert "idx_model_evals_user_created" in ddl_sql
        assert created_conns[0].closed is True


def test_postgres_dataset_crud_bytea_timestamps_exports_and_idor(monkeypatch):
    """
    Verifies dataset insert (RETURNING id, datetime param, atomic update + history),
    retrieval with bytes and memoryview BYTEA, ISO timestamp normalization,
    cross-user isolation (IDOR prevention), and CSV/Excel exports.
    """
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require")
    engine = TelecomSynthEngine(seed=42)
    sample_df = engine.generate(n_records=60, scenario="high_churn")
    dt_now = datetime(2026, 12, 17, 13, 0, 0, tzinfo=timezone.utc)

    store = {"datasets": {}, "history": [], "next_id": 100}
    created_conns = []

    def _factory(*args, **kwargs):
        def _handler(sql, params):
            if sql.startswith("INSERT INTO datasets"):
                did = store["next_id"]
                store["next_id"] += 1
                store["datasets"][did] = {
                    "id": did,
                    "user_id": params[0],
                    "scenario": params[1],
                    "record_count": params[2],
                    "churn_rate": params[3],
                    "metadata_json": params[4],
                    "data_blob": params[5],
                    "created_at": params[6],
                }
                return MockCursor({"id": did})
            if sql.startswith("UPDATE datasets SET metadata_json"):
                did = params[1]
                uid = params[2]
                if did in store["datasets"] and store["datasets"][did]["user_id"] == uid:
                    store["datasets"][did]["metadata_json"] = params[0]
                return MockCursor()
            if sql.startswith("INSERT INTO dataset_history"):
                store["history"].append(params)
                return MockCursor()
            if "FROM datasets WHERE user_id = %s ORDER BY id DESC LIMIT %s" in sql:
                uid, limit = params
                rows = [
                    {
                        "id": r["id"],
                        "scenario": r["scenario"],
                        "record_count": r["record_count"],
                        "churn_rate": r["churn_rate"],
                        "metadata_json": r["metadata_json"],
                        "created_at": dt_now,
                    }
                    for r in sorted(store["datasets"].values(), key=lambda x: x["id"], reverse=True)
                    if r["user_id"] == uid
                ][:limit]
                return MockCursor(rows=rows)
            if "FROM datasets WHERE id = %s AND user_id = %s" in sql:
                did, uid = params
                rec = store["datasets"].get(did)
                if rec and rec["user_id"] == uid:
                    # Return memoryview for BYTEA to verify memoryview + bytes support
                    return MockCursor(
                        {
                            "id": rec["id"],
                            "metadata_json": rec["metadata_json"],
                            "data_blob": memoryview(rec["data_blob"]),
                        }
                    )
                return MockCursor(None)
            return MockCursor()

        conn = MockPostgresConnection(handler=_handler)
        created_conns.append(conn)
        return conn

    with patch("psycopg.connect", side_effect=_factory):
        mgr = DatasetManager(auto_init=False)
        meta = mgr.save_dataset_for_user(user_id=10, df=sample_df, scenario="high_churn")

        assert meta["dataset_id"] == 100
        assert meta["record_count"] == 60
        assert isinstance(meta["created_at"], str)

        # Verify SQL placeholders, RETURNING id, bytes blob, datetime param, and atomic history insert
        save_conn = created_conns[1]
        insert_sql, insert_params = save_conn.executed[0]
        assert "%s" in insert_sql and "?" not in insert_sql
        assert "RETURNING id" in insert_sql
        assert isinstance(insert_params[5], bytes)
        assert isinstance(insert_params[6], datetime)
        assert insert_params[6].tzinfo == timezone.utc
        assert len(store["history"]) == 1
        assert store["history"][0][4] == 10 and store["history"][0][5] == 100
        assert isinstance(store["history"][0][3], datetime)

        # List user datasets normalizes TIMESTAMPTZ datetime -> ISO string
        listed = mgr.list_user_datasets(user_id=10)
        assert len(listed) == 1
        assert listed[0]["created_at"] == dt_now.isoformat()

        # Retrieve own dataset (from memoryview BYTEA) + CSV/Excel exports
        df_loaded, meta_loaded = mgr.get_dataset_for_user(user_id=10, dataset_id=100)
        assert len(df_loaded) == 60
        assert list(df_loaded.columns) == list(sample_df.columns)
        assert meta_loaded["dataset_id"] == 100

        csv_buf, csv_count = mgr.export_csv_for_user(user_id=10, dataset_id=100)
        assert csv_count == 60
        assert b"Customer_ID,Age,Gender" in csv_buf.getvalue()

        xlsx_buf, xlsx_count = mgr.export_excel_for_user(user_id=10, dataset_id=100)
        assert xlsx_count == 60
        assert len(xlsx_buf.getvalue()) > 1000

        # Cross-user isolation (User 20 cannot access User 10's dataset_id=100)
        assert mgr.list_user_datasets(user_id=20) == []
        assert mgr.get_dataset_for_user(user_id=20, dataset_id=100) == (None, None)
        assert mgr.export_csv_for_user(user_id=20, dataset_id=100) == (None, 0)
        assert mgr.export_excel_for_user(user_id=20, dataset_id=100) == (None, 0)

        assert all(c.closed for c in created_conns)


def test_postgres_model_evaluations_and_rollback_on_failure(monkeypatch):
    """Verifies model_evaluations INSERT RETURNING id, listing, and rollback/closure on error."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require")
    dt_now = datetime(2026, 12, 17, 13, 30, 0, tzinfo=timezone.utc)
    eval_store = []
    created_conns = []

    def _factory(*args, **kwargs):
        def _handler(sql, params):
            if sql.startswith("SELECT id FROM datasets WHERE id = %s AND user_id = %s"):
                if params == (100, 10):
                    return MockCursor({"id": 100})
                return MockCursor(None)
            if sql.startswith("INSERT INTO model_evaluations"):
                if params[2] == "fail_model":
                    raise RuntimeError("simulated evaluation DB failure")
                eval_store.append(params)
                return MockCursor({"id": 77})
            if "FROM model_evaluations WHERE user_id = %s AND dataset_id = %s" in sql:
                rows = [
                    {
                        "id": 77,
                        "dataset_id": params[1],
                        "model_name": "random_forest",
                        "test_size": 0.2,
                        "evaluation_json": '{"metrics": {"accuracy": 82.5}}',
                        "created_at": dt_now,
                    }
                ]
                return MockCursor(rows=rows)
            return MockCursor()

        conn = MockPostgresConnection(handler=_handler)
        created_conns.append(conn)
        return conn

    with patch("psycopg.connect", side_effect=_factory):
        mgr = DatasetManager(auto_init=False)
        eval_id = mgr.save_model_evaluation_for_user(
            user_id=10,
            dataset_id=100,
            model_name="random_forest",
            test_size=0.20,
            evaluation={"metrics": {"accuracy": 82.5}},
        )
        assert eval_id == 77
        assert isinstance(eval_store[0][5], datetime)
        assert eval_store[0][5].tzinfo == timezone.utc

        evals = mgr.list_model_evaluations_for_user(user_id=10, dataset_id=100)
        assert len(evals) == 1
        assert evals[0]["evaluation_id"] == 77
        assert evals[0]["created_at"] == dt_now.isoformat()

        # Verify cross-user ownership check rejects saving evaluation for another user's dataset
        with pytest.raises(ValueError, match="does not belong to user"):
            mgr.save_model_evaluation_for_user(
                user_id=99,
                dataset_id=100,
                model_name="random_forest",
                test_size=0.20,
                evaluation={"metrics": {"accuracy": 82.5}},
            )

        # Verify rollback & closure on DB error
        with pytest.raises(RuntimeError, match="simulated evaluation DB failure"):
            mgr.save_model_evaluation_for_user(
                user_id=10,
                dataset_id=100,
                model_name="fail_model",
                test_size=0.20,
                evaluation={},
            )

        assert created_conns[-1].rolled_back is True
        assert created_conns[-1].committed is False
        assert all(c.closed for c in created_conns)


def test_sqlite_in_memory_dataset_manager_behavior_preserved(monkeypatch):
    """Existing SQLite :memory: DatasetManager behavior remains intact even if DATABASE_URL is set."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require")
    mgr = DatasetManager(db_path=":memory:")
    engine = TelecomSynthEngine(seed=12)
    df = engine.generate(n_records=80, scenario="low_churn")

    meta = mgr.save_dataset_for_user(user_id=5, df=df, scenario="low_churn")
    assert meta["record_count"] == 80
    loaded_df, loaded_meta = mgr.get_dataset_for_user(user_id=5, dataset_id=meta["dataset_id"])
    assert len(loaded_df) == 80
    assert loaded_meta["dataset_id"] == meta["dataset_id"]

    # IDOR check on SQLite :memory:
    assert mgr.get_dataset_for_user(user_id=6, dataset_id=meta["dataset_id"]) == (None, None)
    with pytest.raises(ValueError, match="does not belong to user"):
        mgr.save_model_evaluation_for_user(
            user_id=6,
            dataset_id=meta["dataset_id"],
            model_name="random_forest",
            test_size=0.20,
            evaluation={"metrics": {"accuracy": 80.0}},
        )


def test_postgres_dataset_save_rolls_back_and_closes_on_history_insert_failure(monkeypatch):
    """
    If history insertion fails after dataset insert and metadata update,
    the entire transaction must roll back and the connection must close.
    """
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require")
    engine = TelecomSynthEngine(seed=42)
    sample_df = engine.generate(n_records=50, scenario="mixed_usage")
    created_conns = []

    def _factory(*args, **kwargs):
        def _handler(sql, params):
            if sql.startswith("INSERT INTO datasets"):
                return MockCursor({"id": 201})
            if sql.startswith("UPDATE datasets SET metadata_json"):
                return MockCursor()
            if sql.startswith("INSERT INTO dataset_history"):
                raise RuntimeError("simulated history insert failure")
            return MockCursor()

        conn = MockPostgresConnection(handler=_handler)
        created_conns.append(conn)
        return conn

    with patch("psycopg.connect", side_effect=_factory):
        mgr = DatasetManager(auto_init=False)
        with pytest.raises(RuntimeError, match="simulated history insert failure"):
            mgr.save_dataset_for_user(user_id=10, df=sample_df, scenario="mixed_usage")

    assert len(created_conns) == 2
    save_conn = created_conns[1]
    executed_sqls = [sql for sql, _ in save_conn.executed]
    assert len(executed_sqls) == 3
    assert executed_sqls[0].startswith("INSERT INTO datasets")
    assert executed_sqls[1].startswith("UPDATE datasets SET metadata_json")
    assert executed_sqls[2].startswith("INSERT INTO dataset_history")
    assert save_conn.rolled_back is True
    assert save_conn.committed is False
    assert save_conn.closed is True
    assert all(c.closed for c in created_conns)
