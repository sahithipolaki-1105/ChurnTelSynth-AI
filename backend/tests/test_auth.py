"""
Authentication & Security Integration Tests for ChurnTelSynth AI
Tests registration, validation, Argon2 hashing, duplicate emails, login, HttpOnly JWT cookies,
token expiration/tampering, current-user dependency, logout, and existing DB preservation.
"""

import asyncio
import os
import sqlite3
import sys
from datetime import timedelta

import httpx
import jwt
import pytest

# Ensure backend directory is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.auth.models import UserRepository, get_user_repository
from app.auth.security import ACCESS_TOKEN_COOKIE_NAME, JWT_ALGORITHM, create_access_token
from app.main import app
from app.storage.dataset_manager import DatasetManager, get_dataset_manager


class ASGITestClient:
    """
    Lightweight ASGI test client using httpx.ASGITransport directly,
    avoiding Starlette TestClient's threaded socketpair BlockingPortal.
    """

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
                # Persist cookie updates (including deletions via Max-Age=0/Expires)
                self.cookies = ac.cookies
                return resp

        return asyncio.run(_send())

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self.request("POST", url, **kwargs)


@pytest.fixture
def temp_repo(tmp_path):
    """Provides an isolated temporary SQLite database with pre-existing dataset_history rows."""
    db_file = tmp_path / "test_churn_synth.db"

    # Simulate an existing database with dataset_history records prior to auth init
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
        ("mixed_usage", 1000, 26.5, "2026-01-01T00:00:00"),
    )
    conn.commit()
    conn.close()

    repo = UserRepository(db_path=str(db_file))
    return repo, db_file


@pytest.fixture
def client(temp_repo, monkeypatch):
    """Configures ASGI client with isolated UserRepository, DatasetManager, and test JWT_SECRET_KEY."""
    repo, db_file = temp_repo
    ds_mgr = DatasetManager(db_path=str(db_file))
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-super-secret-signing-key-32-bytes-minimum")
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "60")
    monkeypatch.setenv("APP_ENV", "development")

    app.dependency_overrides[get_user_repository] = lambda: repo
    app.dependency_overrides[get_dataset_manager] = lambda: ds_mgr
    yield ASGITestClient(app)
    app.dependency_overrides.clear()


def test_existing_database_tables_preserved(temp_repo):
    """Initializing the users table must not overwrite or delete existing SQLite tables/records."""
    _, db_file = temp_repo
    conn = sqlite3.connect(str(db_file))
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert "dataset_history" in tables
    assert "users" in tables

    rows = conn.execute("SELECT scenario, record_count, churn_rate FROM dataset_history").fetchall()
    conn.close()
    assert len(rows) == 1
    assert rows[0] == ("mixed_usage", 1000, 26.5)


def test_user_registration_success_and_argon2_hash(client, temp_repo):
    """Tests successful registration, email normalization, Argon2id hashing, and no hash leakage."""
    repo, _ = temp_repo
    payload = {
        "full_name": "  Ada Lovelace  ",
        "email": "Ada.Lovelace@Example.COM",
        "password": "StrongPassword123",
    }
    resp = client.post("/api/auth/register", json=payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["success"] is True
    assert data["user"]["full_name"] == "Ada Lovelace"
    assert data["user"]["email"] == "ada.lovelace@example.com"
    assert "password_hash" not in data["user"]
    assert "password" not in data["user"]

    stored = repo.get_user_by_email("ada.lovelace@example.com", include_hash=True)
    assert stored is not None
    assert stored["password_hash"] != "StrongPassword123"
    assert stored["password_hash"].startswith("$argon2")


def test_registration_validation_errors(client):
    """Tests invalid email format and weak password rejection."""
    # Invalid email
    bad_email = client.post(
        "/api/auth/register",
        json={"full_name": "Test User", "email": "not-an-email", "password": "StrongPassword123"},
    )
    assert bad_email.status_code == 422

    # Weak password (missing uppercase/digit/too short)
    for weak_pw in ["short1A", "alllowercase123", "ALLUPPERCASE123", "NoDigitsHere"]:
        bad_pw = client.post(
            "/api/auth/register",
            json={"full_name": "Test User", "email": "user@example.com", "password": weak_pw},
        )
        assert bad_pw.status_code == 422


def test_duplicate_email_registration_prevented(client):
    """Duplicate registration (including case-insensitive matches) must return HTTP 409."""
    payload = {
        "full_name": "Grace Hopper",
        "email": "grace@example.com",
        "password": "CompilerQueen42",
    }
    first = client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    duplicate = client.post(
        "/api/auth/register",
        json={
            "full_name": "Grace Two",
            "email": "GRACE@Example.com",
            "password": "AnotherStrongPassword1",
        },
    )
    assert duplicate.status_code == 409


def test_login_sets_httponly_jwt_cookie_and_current_user(client):
    """Tests login flow, HttpOnly cookie attributes, JWT validation, and /api/auth/me."""
    client.post(
        "/api/auth/register",
        json={
            "full_name": "Alan Turing",
            "email": "alan@example.com",
            "password": "EnigmaBreaker99",
        },
    )

    login_resp = client.post(
        "/api/auth/login",
        json={"email": "alan@example.com", "password": "EnigmaBreaker99"},
    )
    assert login_resp.status_code == 200
    body = login_resp.json()
    assert body["success"] is True
    assert body["user"]["email"] == "alan@example.com"
    assert "password_hash" not in body["user"]

    # Verify HttpOnly cookie was set properly
    set_cookie_header = login_resp.headers.get("set-cookie", "")
    assert ACCESS_TOKEN_COOKIE_NAME in set_cookie_header
    assert "HttpOnly" in set_cookie_header
    assert "SameSite=lax" in set_cookie_header

    # Verify JWT payload is valid
    token = login_resp.cookies.get(ACCESS_TOKEN_COOKIE_NAME)
    assert token is not None
    decoded = jwt.decode(
        token,
        "test-only-super-secret-signing-key-32-bytes-minimum",
        algorithms=[JWT_ALGORITHM],
    )
    assert decoded["email"] == "alan@example.com"
    assert decoded["type"] == "access"
    assert "exp" in decoded and "iat" in decoded

    # Verify /api/auth/me succeeds with cookie
    me_resp = client.get("/api/auth/me")
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["user"]["full_name"] == "Alan Turing"
    assert me_data["user"]["email"] == "alan@example.com"
    assert "password_hash" not in me_data["user"]


def test_login_incorrect_password_and_unknown_user(client):
    """Incorrect password or unknown email must return HTTP 401 without setting cookies."""
    client.post(
        "/api/auth/register",
        json={
            "full_name": "Katherine Johnson",
            "email": "katherine@example.com",
            "password": "OrbitalMath2026",
        },
    )

    wrong_pw = client.post(
        "/api/auth/login",
        json={"email": "katherine@example.com", "password": "WrongPassword1"},
    )
    assert wrong_pw.status_code == 401
    assert ACCESS_TOKEN_COOKIE_NAME not in wrong_pw.cookies

    unknown_user = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "SomePassword1"},
    )
    assert unknown_user.status_code == 401
    assert ACCESS_TOKEN_COOKIE_NAME not in unknown_user.cookies


def test_unauthenticated_expired_and_tampered_sessions(client):
    """Unauthenticated, tampered, or expired JWT sessions must return HTTP 401."""
    # Unauthenticated
    unauth = client.get("/api/auth/me")
    assert unauth.status_code == 401

    # Tampered token
    client.cookies.set(ACCESS_TOKEN_COOKIE_NAME, "tampered.jwt.token")
    tampered = client.get("/api/auth/me")
    assert tampered.status_code == 401

    # Expired token
    expired_token = create_access_token(
        user_id=1,
        email="expired@example.com",
        expires_delta=timedelta(seconds=-30),
    )
    client.cookies.set(ACCESS_TOKEN_COOKIE_NAME, expired_token)
    expired_resp = client.get("/api/auth/me")
    assert expired_resp.status_code == 401


def test_logout_clears_session_cookie(client):
    """Logging out must clear the HttpOnly cookie and invalidate subsequent /api/auth/me calls."""
    client.post(
        "/api/auth/register",
        json={
            "full_name": "Margaret Hamilton",
            "email": "margaret@example.com",
            "password": "ApolloFlight11",
        },
    )
    client.post(
        "/api/auth/login",
        json={"email": "margaret@example.com", "password": "ApolloFlight11"},
    )
    assert client.get("/api/auth/me").status_code == 200

    logout_resp = client.post("/api/auth/logout")
    assert logout_resp.status_code == 200
    assert logout_resp.json()["success"] is True

    # Session is now cleared
    after_logout = client.get("/api/auth/me")
    assert after_logout.status_code == 401


def test_missing_jwt_secret_key_never_uses_hardcoded_fallback(monkeypatch):
    """If JWT_SECRET_KEY is unset, token signing must fail rather than using a hardcoded key."""
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        create_access_token(user_id=1, email="test@example.com")


def test_existing_routes_remain_functional(client):
    """Preserves existing ChurnTelSynth health, scenarios, generation, and summary APIs for authenticated users."""
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

    # Unauthenticated protected route returns 401
    assert client.get("/api/scenarios").status_code == 401

    # Authenticate user
    client.post(
        "/api/auth/register",
        json={"full_name": "Route Tester", "email": "routes@example.com", "password": "RoutePassword1"},
    )
    client.post(
        "/api/auth/login",
        json={"email": "routes@example.com", "password": "RoutePassword1"},
    )

    scenarios = client.get("/api/scenarios")
    assert scenarios.status_code == 200
    assert len(scenarios.json()["scenarios"]) == 5

    gen = client.post(
        "/api/generate",
        json={"n_records": 100, "scenario": "mixed_usage", "use_gemini": False, "seed": 42},
    )
    assert gen.status_code == 200
    assert gen.json()["success"] is True
    assert gen.json()["metadata"]["record_count"] == 100
