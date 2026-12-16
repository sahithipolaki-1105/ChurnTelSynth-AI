"""
Phase 3 Multi-User Data Isolation Integration Tests for ChurnTelSynth AI
Verifies user ownership, strict cross-user isolation (anti-IDOR), unauthenticated 401 enforcement,
legacy database migration preservation, analytics/ML isolation, and CSV/Excel export isolation.
"""

import asyncio
import os
import sqlite3
import sys

import httpx
import pytest

# Ensure backend directory is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.auth.models import UserRepository, get_user_repository
from app.main import app
from app.storage.dataset_manager import DatasetManager, get_dataset_manager


class ASGITestSession:
    """Isolated HTTP session preserving its own HttpOnly cookie jar."""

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

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self.request("POST", url, **kwargs)


@pytest.fixture
def isolated_env(tmp_path, monkeypatch):
    """Sets up an isolated SQLite DB containing legacy dataset_history rows before Phase 3."""
    db_file = tmp_path / "multi_user_test.db"

    # Pre-populate legacy dataset_history table (no user_id column yet)
    conn = sqlite3.connect(str(db_file))
    conn.execute(
        """
        CREATE TABLE dataset_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scenario TEXT,
            record_count INTEGER,
            churn_rate REAL,
            created_at TIMESTAMP
        )
        """
    )
    conn.execute(
        "INSERT INTO dataset_history (scenario, record_count, churn_rate, created_at) VALUES (?, ?, ?, ?)",
        ("legacy_mixed", 500, 24.0, "2026-01-01T00:00:00"),
    )
    conn.commit()
    conn.close()

    monkeypatch.setenv("JWT_SECRET_KEY", "multi-user-isolation-test-secret-key-32-bytes")
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "60")
    monkeypatch.setenv("APP_ENV", "development")

    user_repo = UserRepository(db_path=str(db_file))
    ds_mgr = DatasetManager(db_path=str(db_file))

    app.dependency_overrides[get_user_repository] = lambda: user_repo
    app.dependency_overrides[get_dataset_manager] = lambda: ds_mgr
    yield db_file, user_repo, ds_mgr
    app.dependency_overrides.clear()


def _register_and_login(session: ASGITestSession, full_name: str, email: str, password: str) -> int:
    reg = session.post(
        "/api/auth/register",
        json={"full_name": full_name, "email": email, "password": password},
    )
    assert reg.status_code == 201, reg.text
    login = session.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    return login.json()["user"]["id"]


def test_legacy_migration_preserves_rows_and_isolates_from_users(isolated_env):
    """Legacy dataset_history records remain intact and are never exposed to new users."""
    db_file, _, _ = isolated_env
    conn = sqlite3.connect(str(db_file))
    rows = conn.execute("SELECT scenario, record_count, user_id FROM dataset_history").fetchall()
    conn.close()
    assert len(rows) == 1
    assert rows[0] == ("legacy_mixed", 500, None)

    client_a = ASGITestSession(app)
    _register_and_login(client_a, "User Legacy Check", "legacy.check@example.com", "StrongPass123")
    hist = client_a.get("/api/datasets")
    assert hist.status_code == 200
    assert hist.json()["datasets"] == []


def test_unauthenticated_users_cannot_access_protected_endpoints(isolated_env):
    """Requirement I: All dataset, analytics, ML, and export endpoints reject unauthenticated callers with 401."""
    anon = ASGITestSession(app)

    # Public health check still works
    assert anon.get("/api/health").status_code == 200

    # Protected GET endpoints
    for path in [
        "/api/scenarios",
        "/api/datasets",
        "/api/dataset/history",
        "/api/dataset/summary",
        "/api/dataset/preview",
        "/api/dataset/export/csv",
        "/api/dataset/export/excel",
        "/api/models/list",
        "/api/models/history",
        "/api/auth/me",
    ]:
        resp = anon.get(path)
        assert resp.status_code == 401, f"Expected 401 on GET {path}, got {resp.status_code}"

    # Protected POST endpoints
    assert anon.post("/api/generate", json={"n_records": 100}).status_code == 401
    assert anon.post("/api/generate/chat", json={"prompt": "Generate 100 customers"}).status_code == 401
    assert anon.post("/api/models/train", json={"model_name": "random_forest"}).status_code == 401


def test_complete_cross_user_isolation_between_user_a_and_user_b(isolated_env):
    """
    Requirements A-H:
    - User A registers & logs in
    - User B registers & logs in
    - User A creates a dataset & trains an ML model
    - User B cannot list, view summary, preview, export (CSV/Excel), or access analytics/ML results of User A
      (neither by default nor by passing User A's dataset_id)
    - User A retains full access to their own dataset, analytics, exports, and ML results
    - Even if User B creates their own dataset, both users stay strictly isolated
    """
    client_a = ASGITestSession(app)
    client_b = ASGITestSession(app)

    # A & B: Register and log in as two separate users
    user_a_id = _register_and_login(client_a, "Alice Telecom", "alice@example.com", "AliceStrong123")
    user_b_id = _register_and_login(client_b, "Bob Analyst", "bob@example.com", "BobStrong123")
    assert user_a_id != user_b_id

    # C: User A creates a dataset (and trains a model)
    gen_a = client_a.post(
        "/api/generate",
        json={
            "n_records": 150,
            "scenario": "high_churn",
            "use_gemini": False,
            "seed": 42,
        },
    )
    assert gen_a.status_code == 200, gen_a.text
    dataset_a_id = gen_a.json()["metadata"]["dataset_id"]
    assert gen_a.json()["metadata"]["user_id"] == user_a_id
    assert gen_a.json()["metadata"]["record_count"] == 150

    train_a = client_a.post(
        "/api/models/train",
        json={"model_name": "random_forest", "test_size": 0.20, "dataset_id": dataset_a_id},
    )
    assert train_a.status_code == 200, train_a.text
    assert train_a.json()["evaluation"]["dataset_id"] == dataset_a_id

    # D: User B cannot see User A's dataset in history
    hist_b = client_b.get("/api/datasets")
    assert hist_b.status_code == 200
    assert hist_b.json()["datasets"] == []

    # E: User B cannot preview User A's dataset (neither default nor explicit IDOR dataset_id)
    assert client_b.get("/api/dataset/preview").status_code == 404
    assert client_b.get(f"/api/dataset/preview?dataset_id={dataset_a_id}").status_code == 404

    # F: User B cannot export User A's dataset (CSV or Excel, default or explicit IDOR dataset_id)
    assert client_b.get("/api/dataset/export/csv").status_code == 404
    assert client_b.get(f"/api/dataset/export/csv?dataset_id={dataset_a_id}").status_code == 404
    assert client_b.get("/api/dataset/export/excel").status_code == 404
    assert client_b.get(f"/api/dataset/export/excel?dataset_id={dataset_a_id}").status_code == 404

    # G: User B cannot access User A's analytics or model results
    assert client_b.get("/api/dataset/summary").status_code == 404
    assert client_b.get(f"/api/dataset/summary?dataset_id={dataset_a_id}").status_code == 404
    assert client_b.post(
        "/api/models/train",
        json={"model_name": "random_forest", "dataset_id": dataset_a_id},
    ).status_code == 404
    assert client_b.get("/api/models/history").json()["evaluations"] == []
    assert client_b.get(f"/api/models/history?dataset_id={dataset_a_id}").status_code == 404

    # User B generates their own distinct dataset (100 records, low_churn)
    gen_b = client_b.post(
        "/api/generate",
        json={
            "n_records": 100,
            "scenario": "low_churn",
            "use_gemini": False,
            "seed": 99,
        },
    )
    assert gen_b.status_code == 200
    dataset_b_id = gen_b.json()["metadata"]["dataset_id"]
    assert dataset_b_id != dataset_a_id

    # User B only sees their own 100-record low_churn dataset; still blocked from dataset_a_id
    hist_b_after = client_b.get("/api/datasets").json()["datasets"]
    assert len(hist_b_after) == 1
    assert hist_b_after[0]["dataset_id"] == dataset_b_id
    assert hist_b_after[0]["record_count"] == 100
    assert client_b.get(f"/api/dataset/summary?dataset_id={dataset_a_id}").status_code == 404

    # H: User A can still access their own 150-record high_churn dataset, exports, analytics & ML
    hist_a = client_a.get("/api/datasets").json()["datasets"]
    assert len(hist_a) == 1
    assert hist_a[0]["dataset_id"] == dataset_a_id

    sum_a = client_a.get("/api/dataset/summary")
    assert sum_a.status_code == 200
    assert sum_a.json()["metadata"]["dataset_id"] == dataset_a_id
    assert sum_a.json()["summary"]["total_customers"] == 150

    prev_a = client_a.get("/api/dataset/preview?page=1&page_size=10")
    assert prev_a.status_code == 200
    assert prev_a.json()["total_records"] == 150
    assert len(prev_a.json()["records"]) == 10

    csv_a = client_a.get("/api/dataset/export/csv")
    assert csv_a.status_code == 200
    assert b"Customer_ID,Age,Gender" in csv_a.content

    excel_a = client_a.get("/api/dataset/export/excel")
    assert excel_a.status_code == 200
    assert len(excel_a.content) > 1000

    ml_hist_a = client_a.get("/api/models/history")
    assert ml_hist_a.status_code == 200
    assert len(ml_hist_a.json()["evaluations"]) == 1
    assert ml_hist_a.json()["evaluations"][0]["dataset_id"] == dataset_a_id

    # User A cannot access User B's dataset_b_id either
    assert client_a.get(f"/api/dataset/summary?dataset_id={dataset_b_id}").status_code == 404
    assert client_a.get(f"/api/dataset/export/csv?dataset_id={dataset_b_id}").status_code == 404


def test_regression_1500_vs_2000_records_after_logout_and_relogin(isolated_env):
    """
    Exact regression test for the reported two-user bug:
    1. User A logs in and generates 1,500 records.
    2. User B logs in (separate client) and generates 2,000 records.
    3. User A logs out & logs back in (or uses User A's session) and MUST see 1,500 records,
       not User B's 2,000 records, and must be blocked from accessing User B's dataset ID.
    """
    client_a = ASGITestSession(app)
    client_b = ASGITestSession(app)

    # 1. User A registers, logs in, and generates 1,500 records
    _register_and_login(client_a, "User Alpha", "alpha.1500@example.com", "AlphaPass123")
    gen_a = client_a.post(
        "/api/generate",
        json={"n_records": 1500, "scenario": "new_plan_launch", "use_gemini": False, "seed": 11},
    )
    assert gen_a.status_code == 200
    dataset_a_id = gen_a.json()["metadata"]["dataset_id"]
    assert gen_a.json()["metadata"]["record_count"] == 1500

    # User A logs out
    assert client_a.post("/api/auth/logout").status_code == 200

    # 2. User B registers, logs in, and generates 2,000 records
    _register_and_login(client_b, "User Beta", "beta.2000@example.com", "BetaPass123")
    gen_b = client_b.post(
        "/api/generate",
        json={"n_records": 2000, "scenario": "low_churn", "use_gemini": False, "seed": 22},
    )
    assert gen_b.status_code == 200
    dataset_b_id = gen_b.json()["metadata"]["dataset_id"]
    assert gen_b.json()["metadata"]["record_count"] == 2000
    assert dataset_b_id != dataset_a_id

    # User B logs out
    assert client_b.post("/api/auth/logout").status_code == 200

    # 3. User A logs in again
    relogin_a = client_a.post(
        "/api/auth/login",
        json={"email": "alpha.1500@example.com", "password": "AlphaPass123"},
    )
    assert relogin_a.status_code == 200
    me_a = client_a.get("/api/auth/me")
    assert me_a.status_code == 200
    assert me_a.json()["user"]["email"] == "alpha.1500@example.com"

    # Verify User A sees ONLY their 1,500-record dataset in history, summary, and preview
    hist_a = client_a.get("/api/datasets").json()["datasets"]
    assert len(hist_a) == 1
    assert hist_a[0]["dataset_id"] == dataset_a_id
    assert hist_a[0]["record_count"] == 1500

    sum_a = client_a.get("/api/dataset/summary")
    assert sum_a.status_code == 200
    assert sum_a.json()["metadata"]["dataset_id"] == dataset_a_id
    assert sum_a.json()["metadata"]["record_count"] == 1500
    assert sum_a.json()["summary"]["total_customers"] == 1500

    prev_a = client_a.get("/api/dataset/preview?page=1&page_size=25")
    assert prev_a.status_code == 200
    assert prev_a.json()["total_records"] == 1500
    assert prev_a.json()["total_unfiltered"] == 1500

    # Verify User A cannot access User B's 2,000-record dataset ID
    assert client_a.get(f"/api/dataset/summary?dataset_id={dataset_b_id}").status_code == 404
    assert client_a.get(f"/api/dataset/preview?dataset_id={dataset_b_id}").status_code == 404
    assert client_a.get(f"/api/dataset/export/csv?dataset_id={dataset_b_id}").status_code == 404
