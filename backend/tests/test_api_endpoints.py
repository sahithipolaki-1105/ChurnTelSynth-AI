"""
API Route Handlers Integration Tests for ChurnTelSynth AI
Directly tests request parsing, business logic, response structures, and error handling.
"""

import sys
import os

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.api import routes
from app.api.routes import GenerateRequest, TrainModelRequest

def test_health_endpoint():
    res = routes.health_check()
    assert res["status"] == "healthy"
    assert res["service"] == "ChurnTelSynth AI"

def test_scenarios_endpoint():
    res = routes.get_scenarios()
    assert "scenarios" in res
    assert len(res["scenarios"]) == 5
    keys = [s["key"] for s in res["scenarios"]]
    assert "high_churn" in keys
    assert "low_churn" in keys
    assert "premium_plan" in keys
    assert "new_plan_launch" in keys
    assert "mixed_usage" in keys

def test_generation_endpoint():
    req = GenerateRequest(
        n_records=300,
        scenario="high_churn",
        target_churn_rate=0.52,
        plan_distribution={"Basic": 0.35, "Standard": 0.45, "Premium": 0.20},
        tenure_range=[1, 36],
        usage_pattern="high",
        seed=42
    )
    res = routes.generate_dataset(req)
    assert res["success"] is True
    assert res["metadata"]["record_count"] == 300
    assert res["metadata"]["scenario"] == "high_churn"
    assert res["summary"]["total_customers"] == 300
    assert "churn_by_plan" in res["summary"]
    assert "monthly_charges_histogram" in res["summary"]

def test_summary_endpoint():
    res = routes.get_dataset_summary()
    assert "metadata" in res
    assert "summary" in res
    assert res["summary"]["total_customers"] == 300

def test_preview_endpoint():
    preview = routes.get_dataset_preview(page=1, page_size=20, churn_filter="All")
    assert len(preview["records"]) == 20
    assert preview["total_records"] == 300
    assert preview["total_pages"] == 15

    # Filter by Churn: Yes
    yes_preview = routes.get_dataset_preview(page=1, page_size=10, churn_filter="Yes")
    assert len(yes_preview["records"]) > 0
    for r in yes_preview["records"]:
        assert r["Churn"] == "Yes"

    # Filter by Plan: Premium
    prem_preview = routes.get_dataset_preview(page=1, page_size=10, plan_filter="Premium")
    for r in prem_preview["records"]:
        assert r["Subscription_Plan"] == "Premium"

def test_export_endpoints():
    csv_resp = routes.export_csv()
    assert "text/csv" in csv_resp.media_type
    assert len(csv_resp.body) > 500
    assert b"Customer_ID,Age,Gender" in csv_resp.body

    excel_resp = routes.export_excel()
    assert "spreadsheetml" in excel_resp.media_type
    assert len(excel_resp.body) > 1000

def test_models_list_and_training():
    model_list = routes.list_models()
    assert len(model_list["models"]) == 3
    model_ids = [m["id"] for m in model_list["models"]]
    assert "random_forest" in model_ids
    assert "logistic_regression" in model_ids
    assert "gradient_boosting" in model_ids

    # Train Random Forest
    rf_res = routes.train_model(TrainModelRequest(model_name="random_forest", test_size=0.20))
    assert rf_res["success"] is True
    assert rf_res["evaluation"]["metrics"]["accuracy"] > 50.0
    assert "confusion_matrix" in rf_res["evaluation"]
    assert "roc_curve" in rf_res["evaluation"]
    assert len(rf_res["evaluation"]["feature_importance"]) > 0

    # Train Logistic Regression
    lr_res = routes.train_model(TrainModelRequest(model_name="logistic_regression", test_size=0.20))
    assert lr_res["success"] is True
    assert lr_res["evaluation"]["metrics"]["accuracy"] > 50.0

    # Train Gradient Boosting
    gb_res = routes.train_model(TrainModelRequest(model_name="gradient_boosting", test_size=0.20))
    assert gb_res["success"] is True
    assert gb_res["evaluation"]["metrics"]["accuracy"] > 50.0

if __name__ == "__main__":
    print("Testing /api/health...")
    test_health_endpoint()
    print("Testing /api/scenarios...")
    test_scenarios_endpoint()
    print("Testing /api/generate...")
    test_generation_endpoint()
    print("Testing /api/dataset/summary...")
    test_summary_endpoint()
    print("Testing /api/dataset/preview...")
    test_preview_endpoint()
    print("Testing /api/dataset/export/csv and /excel...")
    test_export_endpoints()
    print("Testing /api/models/train (RF, LR, GBM)...")
    test_models_list_and_training()
    print(">>> All 7 API integration test suites PASSED with flying colors! <<<")
