"""
Unit & Integration Tests for ChurnTelSynth AI
"""

import pandas as pd
import numpy as np
import io
import sys
import os

# Add backend directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.generator.telecom_synth import TelecomSynthEngine, REGIONS
from app.generator.scenarios import SCENARIO_CONFIGS
from app.ml.model_trainer import ChurnModelService
from app.storage.dataset_manager import DatasetManager

EXPECTED_COLUMNS = [
    "Customer_ID", "Age", "Gender", "Location", "Subscription_Plan",
    "Tenure", "Monthly_Charges", "Total_Charges", "Data_Usage_GB",
    "Call_Minutes", "SMS_Count", "Support_Calls", "Payment_Method",
    "Payment_Delays", "Contract_Type", "Internet_Service_Type", "Churn"
]

def test_17_required_attributes_present():
    """Verify that all 17 required columns are generated."""
    engine = TelecomSynthEngine(seed=42)
    df = engine.generate(n_records=150, scenario="mixed_usage")
    
    assert len(df) == 150
    assert set(EXPECTED_COLUMNS).issubset(set(df.columns)), f"Missing columns: {set(EXPECTED_COLUMNS) - set(df.columns)}"
    assert len(df.columns) == 17

def test_unique_customer_ids():
    """Verify that generated Customer IDs have zero duplicates."""
    engine = TelecomSynthEngine(seed=123)
    df = engine.generate(n_records=1000, scenario="mixed_usage")
    assert df["Customer_ID"].nunique() == 1000

def test_churn_scenarios_dynamics():
    """Verify that High Churn produces significantly higher churn than Low Churn."""
    engine = TelecomSynthEngine(seed=99)
    df_high = engine.generate(n_records=800, scenario="high_churn")
    df_low = engine.generate(n_records=800, scenario="low_churn")

    high_rate = (df_high["Churn"] == "Yes").mean()
    low_rate = (df_low["Churn"] == "Yes").mean()

    assert high_rate > 0.40, f"Expected high churn > 40%, got {high_rate*100}%"
    assert low_rate < 0.20, f"Expected low churn < 20%, got {low_rate*100}%"
    assert high_rate > low_rate * 2.0, "High churn should be at least double low churn"

def test_causal_relationships():
    """Verify that month-to-month contracts and high support complaints correlate with higher churn."""
    engine = TelecomSynthEngine(seed=777)
    df = engine.generate(n_records=1200, scenario="mixed_usage")

    # Contract relationship: Month-to-month should churn significantly more than Two-year
    m2m_churn = (df[df["Contract_Type"] == "Month-to-month"]["Churn"] == "Yes").mean()
    two_yr_churn = (df[df["Contract_Type"] == "Two year"]["Churn"] == "Yes").mean()
    assert m2m_churn > two_yr_churn, f"Month-to-month ({m2m_churn}) should have higher churn than 2-year ({two_yr_churn})"

    # Support calls relationship: High complaints (>=3) vs Low complaints (<=1)
    high_complaint_churn = (df[df["Support_Calls"] >= 3]["Churn"] == "Yes").mean()
    low_complaint_churn = (df[df["Support_Calls"] <= 1]["Churn"] == "Yes").mean()
    assert high_complaint_churn > low_complaint_churn, f"High support complaints should churn more than low complaints"

def test_ml_model_evaluation():
    """Verify that Random Forest, Logistic Regression, and Gradient Boosting train and produce valid metrics."""
    engine = TelecomSynthEngine(seed=42)
    df = engine.generate(n_records=300, scenario="mixed_usage")
    ml_service = ChurnModelService()

    for model_name in ["random_forest", "logistic_regression", "gradient_boosting"]:
        res = ml_service.train_and_evaluate(df, model_name=model_name, test_size=0.20)
        assert "metrics" in res, f"Missing metrics for {model_name}"
        metrics = res["metrics"]
        assert 0.0 <= metrics["accuracy"] <= 100.0
        assert 0.0 <= metrics["f1_score"] <= 100.0
        assert 0.0 <= metrics["roc_auc"] <= 1.0
        assert "confusion_matrix" in res
        assert "feature_importance" in res
        assert len(res["feature_importance"]) > 0

def test_dataset_storage_and_exports():
    """Verify pagination, CSV export, and Excel export functionality."""
    engine = TelecomSynthEngine(seed=42)
    df = engine.generate(n_records=100, scenario="mixed_usage")
    
    mgr = DatasetManager(db_path=":memory:")
    mgr.set_dataset(df, scenario="mixed_usage")

    preview = mgr.get_preview(page=1, page_size=15)
    assert len(preview["records"]) == 15
    assert preview["total_records"] == 100

    # CSV Export
    csv_stream = mgr.export_csv()
    csv_content = csv_stream.getvalue().decode("utf-8")
    assert "Customer_ID,Age,Gender" in csv_content

    # Excel Export
    excel_stream = mgr.export_excel()
    excel_bytes = excel_stream.getvalue()
    assert len(excel_bytes) > 1000

if __name__ == "__main__":
    test_17_required_attributes_present()
    test_unique_customer_ids()
    test_churn_scenarios_dynamics()
    test_causal_relationships()
    test_ml_model_evaluation()
    test_dataset_storage_and_exports()
    print("All unit & integration tests PASSED successfully!")
