"""
Mocked PostgreSQL Authentication Tests for ChurnTelSynth AI (Step 2)
Verifies PostgreSQL DDL, %s placeholders, RETURNING id, DuplicateRecordError -> 409,
distinguishable non-unique integrity errors, datetime normalization, connection closure,
zero import-time DB connections, and thread-safe idempotent initialization.
"""

import asyncio
from datetime import datetime, timezone
import importlib
import os
import sys
import threading
from unittest.mock import MagicMock, patch

import httpx
import psycopg.errors
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import app.auth.models as auth_models
from app.auth.models import UserRepository, get_user_repository
from app.main import app
from app.storage.db_config import DuplicateRecordError


class ASGITestClient:
    def __init__(self, asgi_app, base_url: str = "http://testserver"):
        self.app = asgi_app
        self.base_url = base_url
        self.cookies = httpx.Cookies()

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        async def _send():
            transport = httpx.ASGITransport(app=self.app)
            async with httpx.AsyncClient(
                transport=transport,
                base_url=self.base_url,
                cookies=self.cookies,
            ) as ac:
                resp = await ac.request(method, url, **kwargs)
                self.cookies = ac.cookies
                return resp

        return asyncio.run(_send())

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self.request("POST", url, **kwargs)


class MockCursor:
    def __init__(self, row=None):
        self._row = row

    def fetchone(self):
        return self._row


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


def test_no_database_connection_during_models_module_import(monkeypatch):
    """Importing app.auth.models must not open any SQLite or PostgreSQL connection."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require")

    with patch("psycopg.connect") as mock_pg, patch("sqlite3.connect") as mock_sqlite:
        importlib.reload(auth_models)
        mock_pg.assert_not_called()
        mock_sqlite.assert_not_called()

    # Reload cleanly with default env state
    monkeypatch.delenv("DATABASE_URL", raising=False)
    importlib.reload(auth_models)


def test_postgres_ddl_insert_returning_lookup_and_timestamp_normalization(monkeypatch):
    """Verifies PostgreSQL DDL, %s placeholders, RETURNING id, timestamp normalization, and connection closure."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require")
    created_conns = []
    dt_now = datetime(2026, 12, 17, 12, 0, 0, tzinfo=timezone.utc)

    def _conn_factory(*args, **kwargs):
        def _handler(sql, params):
            if "INSERT INTO users" in sql:
                return MockCursor({"id": 42})
            if "SELECT id, full_name" in sql:
                return MockCursor(
                    {
                        "id": 42,
                        "full_name": "Ada Lovelace",
                        "email": "ada@example.com",
                        "password_hash": "$argon2id$mock",
                        "created_at": dt_now,
                    }
                )
            return MockCursor()

        conn = MockPostgresConnection(handler=_handler)
        created_conns.append(conn)
        return conn

    with patch("psycopg.connect", side_effect=_conn_factory):
        repo = UserRepository(auto_init=False)
        assert len(created_conns) == 0

        created = repo.create_user("Ada Lovelace", "Ada@Example.com", "$argon2id$mock")
        assert created["id"] == 42
        assert created["email"] == "ada@example.com"
        assert isinstance(created["created_at"], str)

        # Verify DDL connection (1) + INSERT connection (2)
        assert len(created_conns) == 2
        ddl_conn, insert_conn = created_conns[0], created_conns[1]
        ddl_sql = "\n".join(sql for sql, _ in ddl_conn.executed)
        assert "SERIAL PRIMARY KEY" in ddl_sql
        assert "TIMESTAMPTZ NOT NULL" in ddl_sql
        assert "idx_users_email" in ddl_sql
        assert ddl_conn.committed and ddl_conn.closed

        insert_sql, insert_params = insert_conn.executed[0]
        assert "%s" in insert_sql
        assert "?" not in insert_sql
        assert "RETURNING id" in insert_sql
        assert insert_params[1] == "ada@example.com"
        assert isinstance(insert_params[3], datetime)
        assert insert_params[3].tzinfo == timezone.utc
        assert insert_conn.committed and insert_conn.closed

        # Verify lookup by email & ID normalize TIMESTAMPTZ datetime -> ISO string
        by_email = repo.get_user_by_email("ADA@Example.COM", include_hash=True)
        assert by_email["id"] == 42
        assert by_email["created_at"] == dt_now.isoformat()
        assert by_email["password_hash"] == "$argon2id$mock"

        by_id = repo.get_user_by_id(42)
        assert by_id["id"] == 42
        assert by_id["created_at"] == dt_now.isoformat()
        assert "password_hash" not in by_id

        assert all(c.closed for c in created_conns)


def test_postgres_duplicate_email_returns_409_and_non_unique_errors_remain_distinguishable(monkeypatch):
    """
    UniqueViolation -> DuplicateRecordError -> HTTP 409 in /api/auth/register.
    NotNullViolation -> preserved (not mapped to DuplicateRecordError or 409).
    Connections roll back and close on failure.
    """
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-pg-auth-secret-key-32-bytes-minimum")

    # 1. Duplicate email -> UniqueViolation -> HTTP 409
    dup_conns = []

    def _dup_factory(*args, **kwargs):
        def _handler(sql, params):
            if "SELECT id, full_name" in sql:
                return MockCursor(None)
            if "INSERT INTO users" in sql:
                raise psycopg.errors.UniqueViolation("duplicate key value violates unique constraint")
            return MockCursor()

        conn = MockPostgresConnection(handler=_handler)
        dup_conns.append(conn)
        return conn

    with patch("psycopg.connect", side_effect=_dup_factory):
        repo = UserRepository(auto_init=False)
        app.dependency_overrides[get_user_repository] = lambda: repo
        try:
            client = ASGITestClient(app)
            resp = client.post(
                "/api/auth/register",
                json={
                    "full_name": "Duplicate User",
                    "email": "dup@example.com",
                    "password": "StrongPassword123",
                },
            )
            assert resp.status_code == 409
            assert "already exists" in resp.json()["detail"].lower()
        finally:
            app.dependency_overrides.clear()

    # The INSERT connection rolled back and closed
    assert dup_conns[-1].rolled_back is True
    assert dup_conns[-1].committed is False
    assert all(c.closed for c in dup_conns)

    # 2. NotNullViolation -> NOT mapped to DuplicateRecordError
    nn_conns = []

    def _nn_factory(*args, **kwargs):
        def _handler(sql, params):
            if "INSERT INTO users" in sql:
                raise psycopg.errors.NotNullViolation("null value violates not-null constraint")
            return MockCursor()

        conn = MockPostgresConnection(handler=_handler)
        nn_conns.append(conn)
        return conn

    with patch("psycopg.connect", side_effect=_nn_factory):
        repo = UserRepository(auto_init=False)
        with pytest.raises(psycopg.errors.NotNullViolation) as exc_info:
            repo.create_user("Test User", "nn@example.com", "hash")
        assert not isinstance(exc_info.value, DuplicateRecordError)

    assert nn_conns[-1].rolled_back is True
    assert nn_conns[-1].closed is True


def test_init_users_table_is_idempotent_and_thread_safe(monkeypatch):
    """Concurrent threads initializing UserRepository must execute DDL once and stay safe."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require")
    created_conns = []

    def _factory(*args, **kwargs):
        conn = MockPostgresConnection()
        created_conns.append(conn)
        return conn

    with patch("psycopg.connect", side_effect=_factory):
        repo = UserRepository(auto_init=False)
        errors = []

        def _worker():
            try:
                repo.init_users_table()
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=_worker) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == []
        # Calling again remains a no-op
        repo.init_users_table()
        assert len(created_conns) == 1
        assert created_conns[0].closed is True
