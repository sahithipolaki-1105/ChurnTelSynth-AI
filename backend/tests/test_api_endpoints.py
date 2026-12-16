"""
API Route Handlers Integration Tests for ChurnTelSynth AI
Tests authenticated endpoint workflows (health, scenarios, generation, summary, preview, exports, ML)
using an isolated SQLite database and authenticated session.
"""

import asyncio
import os
import sys

import httpx
import pytest

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.auth.models import UserRepository, get_user_repository
from app.main import app
from app.storage.dataset_manager import DatasetManager, get_dataset_manager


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

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self.request("POST", url, **kwargs)


@pytest.fixture
def authed_client(tmp_path, monkeypatch):
    db_file = tmp_path / "api_endpoints_test.db"
    monkeypatch.setenv("JWT_SECRET_KEY", "api-endpoint-test-secret-key-32-bytes-minimum")
    monkeypatch.setenv("APP_ENV", "development")

    user_repo = UserRepository(db_path=str(db_file))
    ds_mgr = DatasetManager(db_path=str(db_file))

    app.dependency_overrides[get_user_repository] = lambda: user_repo
    app.dependency_overrides[get_dataset_manager] = lambda: ds_mgr

    client = ASGITestClient(app)
    client.post(
        "/api/auth/register",
        json={"full_name": "API Tester", "email": "apitester@example.com", "password": "ApiTesterPassword1"},
    )
    client.post(
        "/api/auth/login",
        json={"email": "apitester@example.com", "password": "ApiTesterPassword1"},
    )

    yield client
    app.dependency_overrides.clear()


def test_health_endpoint(authed_client):
    res = authed_client.get("/api/health").json()
    assert res["status"] == "healthy"
    assert res["service"] == "ChurnTelSynth AI"


def test_scenarios_endpoint(authed_client):
    res = authed_client.get("/api/scenarios").json()
    assert "scenarios" in res
    assert len(res["scenarios"]) == 5
    keys = [s["key"] for s in res["scenarios"]]
    assert "high_churn" in keys
    assert "low_churn" in keys
    assert "premium_plan" in keys
    assert "new_plan_launch" in keys
    assert "mixed_usage" in keys


def test_full_dataset_and_ml_workflow(authed_client):
    # 1. Generate dataset
    gen_resp = authed_client.post(
        "/api/generate",
        json={
            "n_records": 300,
            "scenario": "high_churn",
            "target_churn_rate": 0.52,
            "plan_distribution": {"Basic": 0.35, "Standard": 0.45, "Premium": 0.20},
            "tenure_range": [1, 36],
            "usage_pattern": "high",
            "seed": 42,
        },
    )
    assert gen_resp.status_code == 200
    res = gen_resp.json()
    assert res["success"] is True
    assert res["metadata"]["record_count"] == 300
    assert res["metadata"]["scenario"] == "high_churn"
    assert res["summary"]["total_customers"] == 300
    assert "churn_by_plan" in res["summary"]
    assert "monthly_charges_histogram" in res["summary"]

    # 2. Summary
    summary_res = authed_client.get("/api/dataset/summary").json()
    assert summary_res["summary"]["total_customers"] == 300

    # 3. Preview & filtering
    preview = authed_client.get("/api/dataset/preview?page=1&page_size=20&churn_filter=All").json()
    assert len(preview["records"]) == 20
    assert preview["total_records"] == 300
    assert preview["total_pages"] == 15

    yes_preview = authed_client.get("/api/dataset/preview?page=1&page_size=10&churn_filter=Yes").json()
    assert len(yes_preview["records"]) > 0
    for r in yes_preview["records"]:
        assert r["Churn"] == "Yes"

    prem_preview = authed_client.get("/api/dataset/preview?page=1&page_size=10&plan_filter=Premium").json()
    for r in prem_preview["records"]:
        assert r["Subscription_Plan"] == "Premium"

    # 4. CSV & Excel Exports
    csv_resp = authed_client.get("/api/dataset/export/csv")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers.get("content-type", "")
    assert len(csv_resp.content) > 500
    assert b"Customer_ID,Age,Gender" in csv_resp.content

    excel_resp = authed_client.get("/api/dataset/export/excel")
    assert excel_resp.status_code == 200
    assert "spreadsheetml" in excel_resp.headers.get("content-type", "")
    assert len(excel_resp.content) > 1000

    # 5. ML Models List & Training (RF, LR, GBM)
    model_list = authed_client.get("/api/models/list").json()
    assert len(model_list["models"]) == 3
    model_ids = [m["id"] for m in model_list["models"]]
    assert "random_forest" in model_ids
    assert "logistic_regression" in model_ids
    assert "gradient_boosting" in model_ids

    for model_name in ["random_forest", "logistic_regression", "gradient_boosting"]:
        train_resp = authed_client.post(
            "/api/models/train",
            json={"model_name": model_name, "test_size": 0.20},
        )
        assert train_resp.status_code == 200
        train_res = train_resp.json()
        assert train_res["success"] is True
        assert train_res["evaluation"]["metrics"]["accuracy"] > 50.0
        assert "confusion_matrix" in train_res["evaluation"]
        assert "roc_curve" in train_res["evaluation"]
        assert len(train_res["evaluation"]["feature_importance"]) > 0
