"""
PostgreSQL API Integration Tests for ChurnTelSynth AI (Step 4A)
Exercises the FastAPI lifespan, auth routes, and dataset/analytics/ML/export API routes
end-to-end with DATABASE_URL configured and mocked psycopg 3 connections.
"""

import asyncio
from datetime import datetime, timezone
import importlib
import os
import sys
from unittest.mock import patch

import httpx
import psycopg.errors
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import app.main as main_module
from app.auth.models import UserRepository, get_user_repository
from app.storage.dataset_manager import DatasetManager, get_dataset_manager


FAKE_POSTGRES_URL = "postgresql://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require"


class MockCursor:
    def __init__(self, row=None, rows=None):
        self._row = row
        self._rows = rows or []

    def fetchone(self):
        return self._row

    def fetchall(self):
        return self._rows


class StatefulMockPostgresDB:
    """In-memory stateful PostgreSQL store supporting users, datasets, dataset_history, and model_evaluations."""

    def __init__(self):
        self.users = []
        self.datasets = []
        self.dataset_history = []
        self.model_evaluations = []
        self._next_ids = {
            "users": 1,
            "datasets": 1,
            "dataset_history": 1,
            "model_evaluations": 1,
        }
        self.connections = []

    def connect(self, *args, **kwargs):
        conn = MockPostgresConnection(self)
        self.connections.append(conn)
        return conn

    def execute(self, sql: str, params=None):
        normalized = " ".join(sql.split())
        params = params or ()

        # DDL statements
        if normalized.startswith(("CREATE TABLE", "CREATE INDEX", "CREATE UNIQUE INDEX", "ALTER TABLE")):
            return MockCursor()

        # Users
        if normalized.startswith("INSERT INTO users "):
            full_name, email, password_hash, created_at = params
            if any(u["email"] == email for u in self.users):
                raise psycopg.errors.UniqueViolation("duplicate key value violates unique constraint users_email_key")
            uid = self._next_ids["users"]
            self._next_ids["users"] += 1
            row = {
                "id": uid,
                "full_name": full_name,
                "email": email,
                "password_hash": password_hash,
                "created_at": created_at if isinstance(created_at, datetime) else datetime.now(timezone.utc),
            }
            self.users.append(row)
            return MockCursor(row={"id": uid})

        if "FROM users WHERE email = %s" in normalized:
            email = params[0]
            match = next((dict(u) for u in self.users if u["email"] == email), None)
            return MockCursor(row=match)

        if "FROM users WHERE id = %s" in normalized:
            uid = params[0]
            match = next(
                (
                    {
                        "id": u["id"],
                        "full_name": u["full_name"],
                        "email": u["email"],
                        "created_at": u["created_at"],
                    }
                    for u in self.users
                    if u["id"] == uid
                ),
                None,
            )
            return MockCursor(row=match)

        # Datasets
        if normalized.startswith("INSERT INTO datasets "):
            user_id, scenario, record_count, realized_churn_rate, metadata_json, data_blob, created_at = params
            ds_id = self._next_ids["datasets"]
            self._next_ids["datasets"] += 1
            row = {
                "id": ds_id,
                "user_id": user_id,
                "scenario": scenario,
                "record_count": record_count,
                "churn_rate": realized_churn_rate,
                "realized_churn_rate": realized_churn_rate,
                "metadata_json": metadata_json,
                "data_blob": bytes(data_blob),
                "created_at": created_at if isinstance(created_at, datetime) else datetime.now(timezone.utc),
            }
            self.datasets.append(row)
            return MockCursor(row={"id": ds_id})

        if normalized.startswith("UPDATE datasets SET metadata_json = %s WHERE id = %s AND user_id = %s"):
            metadata_json, ds_id, user_id = params
            for row in self.datasets:
                if row["id"] == ds_id and row["user_id"] == user_id:
                    row["metadata_json"] = metadata_json
            return MockCursor()

        if normalized.startswith("INSERT INTO dataset_history "):
            user_id, dataset_id, record_count, realized_churn_rate, scenario, created_at = params
            hist_id = self._next_ids["dataset_history"]
            self._next_ids["dataset_history"] += 1
            self.dataset_history.append(
                {
                    "id": hist_id,
                    "user_id": user_id,
                    "dataset_id": dataset_id,
                    "record_count": record_count,
                    "realized_churn_rate": realized_churn_rate,
                    "scenario": scenario,
                    "created_at": created_at,
                }
            )
            return MockCursor()

        if "FROM datasets WHERE user_id = %s ORDER BY id DESC LIMIT %s" in normalized and "data_blob" not in normalized:
            user_id, limit = params
            rows = [
                {
                    "id": d["id"],
                    "scenario": d["scenario"],
                    "record_count": d["record_count"],
                    "churn_rate": d["churn_rate"],
                    "metadata_json": d["metadata_json"],
                    "created_at": d["created_at"],
                }
                for d in sorted(self.datasets, key=lambda x: x["id"], reverse=True)
                if d["user_id"] == user_id
            ][:limit]
            return MockCursor(rows=rows)

        if "FROM datasets WHERE id = %s AND user_id = %s" in normalized:
            ds_id, user_id = params
            match = next(
                (dict(d) for d in self.datasets if d["id"] == ds_id and d["user_id"] == user_id),
                None,
            )
            return MockCursor(row=match)

        if "FROM datasets WHERE user_id = %s ORDER BY id DESC LIMIT 1" in normalized:
            user_id = params[0]
            matches = [dict(d) for d in sorted(self.datasets, key=lambda x: x["id"], reverse=True) if d["user_id"] == user_id]
            return MockCursor(row=matches[0] if matches else None)

        # Model evaluations
        if normalized.startswith("INSERT INTO model_evaluations "):
            user_id, dataset_id, model_name, test_size, evaluation_json, created_at = params
            ev_id = self._next_ids["model_evaluations"]
            self._next_ids["model_evaluations"] += 1
            self.model_evaluations.append(
                {
                    "id": ev_id,
                    "user_id": user_id,
                    "dataset_id": dataset_id,
                    "model_name": model_name,
                    "test_size": test_size,
                    "evaluation_json": evaluation_json,
                    "created_at": created_at if isinstance(created_at, datetime) else datetime.now(timezone.utc),
                }
            )
            return MockCursor(row={"id": ev_id})

        if "FROM model_evaluations" in normalized:
            if "AND dataset_id = %s" in normalized:
                user_id, dataset_id, limit = params
                rows = [
                    dict(e)
                    for e in sorted(self.model_evaluations, key=lambda x: x["id"], reverse=True)
                    if e["user_id"] == user_id and e["dataset_id"] == dataset_id
                ][:limit]
            else:
                user_id, limit = params
                rows = [
                    dict(e)
                    for e in sorted(self.model_evaluations, key=lambda x: x["id"], reverse=True)
                    if e["user_id"] == user_id
                ][:limit]
            return MockCursor(rows=rows)

        raise AssertionError(f"Unexpected PostgreSQL query in mock: {normalized}")


class MockPostgresConnection:
    def __init__(self, db: StatefulMockPostgresDB):
        self._db = db
        self.executed = []
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        return self._db.execute(sql, params)

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


@pytest.fixture
def pg_api_env(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", FAKE_POSTGRES_URL)
    monkeypatch.setenv("JWT_SECRET_KEY", "postgres-api-integration-test-secret-32-bytes")
    monkeypatch.setenv("APP_ENV", "development")

    db = StatefulMockPostgresDB()
    user_repo = UserRepository(auto_init=False)
    ds_mgr = DatasetManager(auto_init=False)

    main_module.app.dependency_overrides[get_user_repository] = lambda: user_repo
    main_module.app.dependency_overrides[get_dataset_manager] = lambda: ds_mgr

    with patch("psycopg.connect", side_effect=db.connect), patch(
        "app.main.init_users_table", side_effect=user_repo.init_users_table
    ), patch(
        "app.main.init_dataset_manager", side_effect=ds_mgr._init_db
    ):
        yield db, user_repo, ds_mgr

    main_module.app.dependency_overrides.clear()


def test_fastapi_lifespan_initializes_postgres_tables_and_no_import_connections(monkeypatch):
    """Verify zero import-time connections and startup initialization of users and dataset tables."""
    monkeypatch.setenv("DATABASE_URL", FAKE_POSTGRES_URL)
    monkeypatch.setenv("JWT_SECRET_KEY", "postgres-api-integration-test-secret-32-bytes")
    monkeypatch.setenv("APP_ENV", "development")

    with patch("psycopg.connect") as mock_pg_import, patch("sqlite3.connect") as mock_sqlite_import:
        importlib.reload(main_module)
        mock_pg_import.assert_not_called()
        mock_sqlite_import.assert_not_called()

    db = StatefulMockPostgresDB()
    fresh_repo = UserRepository(auto_init=False)
    fresh_ds_mgr = DatasetManager(auto_init=False)

    async def _run():
        transport = httpx.ASGITransport(app=main_module.app)
        async with main_module.lifespan(main_module.app):
            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver",
                timeout=15.0,
            ) as client:
                health = await client.get("/api/health")
                assert health.status_code == 200
                assert health.json()["status"] == "healthy"

    with patch("psycopg.connect", side_effect=db.connect), patch(
        "app.main.init_users_table", side_effect=fresh_repo.init_users_table
    ), patch(
        "app.main.init_dataset_manager", side_effect=fresh_ds_mgr._init_db
    ):
        asyncio.run(_run())

    assert len(db.connections) == 2

    users_conn, datasets_conn = db.connections

    assert any(
        "CREATE TABLE IF NOT EXISTS users" in sql and "SERIAL PRIMARY KEY" in sql
        for sql, _ in users_conn.executed
    )

    dataset_sql = [sql for sql, _ in datasets_conn.executed]

    assert any("CREATE TABLE IF NOT EXISTS datasets" in sql for sql in dataset_sql)
    assert any("CREATE TABLE IF NOT EXISTS dataset_history" in sql for sql in dataset_sql)
    assert any("CREATE TABLE IF NOT EXISTS model_evaluations" in sql for sql in dataset_sql)

    for conn in db.connections:
        assert conn.committed is True
        assert conn.rolled_back is False
        assert conn.closed is True

    # Reload main cleanly after env cleanup
    monkeypatch.delenv("DATABASE_URL", raising=False)
    importlib.reload(main_module)


def test_full_api_workflow_under_postgres(pg_api_env):
    """Test 2: Full authenticated API workflow (auth, generate, list, summary, preview, ML, exports) via PostgreSQL."""
    db, _, _ = pg_api_env

    async def _run():
        transport = httpx.ASGITransport(app=main_module.app)
        async with main_module.lifespan(main_module.app):
            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver",
                timeout=15.0,
            ) as client:
                # 1. User registration
                reg_resp = await client.post(
                    "/api/auth/register",
                    json={
                        "full_name": "PG Workflow User",
                        "email": "pguser@example.com",
                        "password": "StrongPassword123",
                    },
                )
                assert reg_resp.status_code == 201
                assert reg_resp.json()["user"]["email"] == "pguser@example.com"

                # 2. User login
                login_resp = await client.post(
                    "/api/auth/login",
                    json={"email": "pguser@example.com", "password": "StrongPassword123"},
                )
                assert login_resp.status_code == 200
                assert "churntelsynth_access_token" in login_resp.cookies

                # 3. Dataset generation
                gen_resp = await client.post(
                    "/api/generate",
                    json={
                        "n_records": 200,
                        "scenario": "high_churn",
                        "target_churn_rate": 0.45,
                        "plan_distribution": {"Basic": 0.3, "Standard": 0.4, "Premium": 0.3},
                        "tenure_range": [1, 24],
                        "usage_pattern": "high",
                        "seed": 42,
                    },
                )
                assert gen_resp.status_code == 200
                gen_data = gen_resp.json()
                assert gen_data["success"] is True
                dataset_id = gen_data["metadata"]["dataset_id"]
                assert gen_data["metadata"]["record_count"] == 200

                # 4. Dataset listing
                list_resp = await client.get("/api/datasets")
                assert list_resp.status_code == 200
                listed = list_resp.json()["datasets"]
                assert len(listed) == 1
                assert listed[0]["dataset_id"] == dataset_id

                # 5. Dataset summary & analytics overview
                summary_resp = await client.get(f"/api/dataset/summary?dataset_id={dataset_id}")
                assert summary_resp.status_code == 200
                summary = summary_resp.json()["summary"]
                assert summary["total_customers"] == 200
                assert "churn_by_plan" in summary
                assert "monthly_charges_histogram" in summary

                # 6. Dataset preview
                preview_resp = await client.get(f"/api/dataset/preview?dataset_id={dataset_id}&page=1&page_size=15")
                assert preview_resp.status_code == 200
                preview = preview_resp.json()
                assert preview["total_records"] == 200
                assert len(preview["records"]) == 15

                # 7. Model training
                train_resp = await client.post(
                    "/api/models/train",
                    json={
                        "model_name": "logistic_regression",
                        "test_size": 0.2,
                        "random_state": 42,
                        "dataset_id": dataset_id,
                    },
                )
                assert train_resp.status_code == 200
                eval_data = train_resp.json()["evaluation"]
                assert eval_data["dataset_id"] == dataset_id
                assert eval_data["metrics"]["accuracy"] > 50.0

                # 8. Model evaluation listing
                hist_resp = await client.get(f"/api/models/history?dataset_id={dataset_id}")
                assert hist_resp.status_code == 200
                assert hist_resp.json()["total"] == 1
                assert hist_resp.json()["evaluations"][0]["model_name"] == "logistic_regression"

                # 9. CSV export
                csv_resp = await client.get(f"/api/dataset/export/csv?dataset_id={dataset_id}")
                assert csv_resp.status_code == 200
                assert "text/csv" in csv_resp.headers.get("content-type", "")
                assert b"Customer_ID,Age,Gender" in csv_resp.content

                # 10. Excel export
                excel_resp = await client.get(f"/api/dataset/export/excel?dataset_id={dataset_id}")
                assert excel_resp.status_code == 200
                assert "spreadsheetml" in excel_resp.headers.get("content-type", "")
                assert len(excel_resp.content) > 1000

    asyncio.run(_run())

    assert len(db.connections) >= 10
    assert all(conn.closed is True for conn in db.connections)
    assert all(conn.rolled_back is False for conn in db.connections)


def test_cross_user_isolation_under_postgres(pg_api_env):
    """Test 3: Verify User B receives 404 when accessing User A's dataset across protected endpoints."""
    db, _, _ = pg_api_env

    async def _run():
        transport = httpx.ASGITransport(app=main_module.app)
        async with main_module.lifespan(main_module.app):
            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver",
                timeout=15.0,
            ) as client_a, httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver",
                timeout=15.0,
            ) as client_b:
                # Register & log in User A
                assert (
                    await client_a.post(
                        "/api/auth/register",
                        json={"full_name": "User A", "email": "usera_pg@example.com", "password": "PasswordUserA1"},
                    )
                ).status_code == 201
                assert (
                    await client_a.post(
                        "/api/auth/login",
                        json={"email": "usera_pg@example.com", "password": "PasswordUserA1"},
                    )
                ).status_code == 200

                # User A generates a dataset
                gen_a = await client_a.post(
                    "/api/generate",
                    json={"n_records": 150, "scenario": "mixed_usage", "seed": 7},
                )
                assert gen_a.status_code == 200
                dataset_a_id = gen_a.json()["metadata"]["dataset_id"]

                # Register & log in User B
                assert (
                    await client_b.post(
                        "/api/auth/register",
                        json={"full_name": "User B", "email": "userb_pg@example.com", "password": "PasswordUserB1"},
                    )
                ).status_code == 201
                assert (
                    await client_b.post(
                        "/api/auth/login",
                        json={"email": "userb_pg@example.com", "password": "PasswordUserB1"},
                    )
                ).status_code == 200

                # User B must receive 404 for User A's dataset_id
                assert (await client_b.get(f"/api/dataset/summary?dataset_id={dataset_a_id}")).status_code == 404
                assert (await client_b.get(f"/api/dataset/preview?dataset_id={dataset_a_id}")).status_code == 404
                assert (
                    await client_b.post(
                        "/api/models/train",
                        json={"model_name": "logistic_regression", "dataset_id": dataset_a_id},
                    )
                ).status_code == 404
                assert (await client_b.get(f"/api/dataset/export/csv?dataset_id={dataset_a_id}")).status_code == 404

    asyncio.run(_run())

    assert all(conn.closed is True for conn in db.connections)
