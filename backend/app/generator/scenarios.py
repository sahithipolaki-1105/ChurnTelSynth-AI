"""
ChurnTelSynth AI - Churn Scenarios Definition
Defines scenario presets and configuration parameters for synthetic telecom generation.
"""

from typing import Dict, Any

SCENARIO_CONFIGS: Dict[str, Dict[str, Any]] = {
    "high_churn": {
        "name": "High Churn Scenario",
        "description": "Customers face high billing rates, frequent service complaints, and payment delays, resulting in elevated churn (45-60%).",
        "target_churn_rate": 0.52,
        "plan_distribution": {"Basic": 0.35, "Standard": 0.45, "Premium": 0.20},
        "tenure_range": (1, 36),
        "tenure_mean": 14.0,
        "usage_pattern": "high_cost_ratio",
        "contract_distribution": {"Month-to-month": 0.70, "One year": 0.22, "Two year": 0.08},
        "support_call_lambda": 4.2,  # high complaint rate
        "payment_delay_prob": 0.45,
        "payment_method_distribution": {
            "Electronic Check": 0.50,
            "Mailed Check": 0.25,
            "Bank Transfer (automatic)": 0.15,
            "Credit Card (automatic)": 0.10,
        },
        "price_multiplier": 1.25,  # higher prices relative to service
    },
    "low_churn": {
        "name": "Low Churn Scenario",
        "description": "Satisfied, loyal customer base with long tenure, auto-payments, multi-year contracts, and low support tickets (8-15% churn).",
        "target_churn_rate": 0.11,
        "plan_distribution": {"Basic": 0.25, "Standard": 0.50, "Premium": 0.25},
        "tenure_range": (12, 72),
        "tenure_mean": 42.0,
        "usage_pattern": "stable",
        "contract_distribution": {"Month-to-month": 0.20, "One year": 0.45, "Two year": 0.35},
        "support_call_lambda": 1.1,  # low complaints
        "payment_delay_prob": 0.08,
        "payment_method_distribution": {
            "Electronic Check": 0.15,
            "Mailed Check": 0.10,
            "Bank Transfer (automatic)": 0.40,
            "Credit Card (automatic)": 0.35,
        },
        "price_multiplier": 0.95,
    },
    "premium_plan": {
        "name": "Premium Plan Scenario",
        "description": "Predominantly high-tier VIP accounts with heavy data/voice consumption; churn (20-28%) driven primarily by service quality and support responsiveness.",
        "target_churn_rate": 0.22,
        "plan_distribution": {"Basic": 0.05, "Standard": 0.25, "Premium": 0.70},
        "tenure_range": (6, 60),
        "tenure_mean": 28.0,
        "usage_pattern": "heavy",
        "contract_distribution": {"Month-to-month": 0.40, "One year": 0.40, "Two year": 0.20},
        "support_call_lambda": 2.5,
        "payment_delay_prob": 0.15,
        "payment_method_distribution": {
            "Electronic Check": 0.20,
            "Mailed Check": 0.05,
            "Bank Transfer (automatic)": 0.35,
            "Credit Card (automatic)": 0.40,
        },
        "price_multiplier": 1.15,
    },
    "new_plan_launch": {
        "name": "New Plan Launch Scenario",
        "description": "Simulates newly launched market offerings: short tenure (1-12 months), high onboarding exploration, promotional discounts, and volatile early churn (28-38%).",
        "target_churn_rate": 0.32,
        "plan_distribution": {"Basic": 0.30, "Standard": 0.45, "Premium": 0.25},
        "tenure_range": (1, 12),
        "tenure_mean": 4.5,
        "usage_pattern": "exploratory",
        "contract_distribution": {"Month-to-month": 0.65, "One year": 0.30, "Two year": 0.05},
        "support_call_lambda": 3.0,  # onboarding questions and teething issues
        "payment_delay_prob": 0.22,
        "payment_method_distribution": {
            "Electronic Check": 0.35,
            "Mailed Check": 0.15,
            "Bank Transfer (automatic)": 0.25,
            "Credit Card (automatic)": 0.25,
        },
        "price_multiplier": 0.88,  # promotional pricing
    },
    "mixed_usage": {
        "name": "Mixed Usage Scenario",
        "description": "A diverse, industry-standard real-world distribution across demographics, usage tiers, and contract types (~26% churn).",
        "target_churn_rate": 0.26,
        "plan_distribution": {"Basic": 0.33, "Standard": 0.42, "Premium": 0.25},
        "tenure_range": (1, 72),
        "tenure_mean": 32.0,
        "usage_pattern": "mixed",
        "contract_distribution": {"Month-to-month": 0.55, "One year": 0.25, "Two year": 0.20},
        "support_call_lambda": 2.2,
        "payment_delay_prob": 0.20,
        "payment_method_distribution": {
            "Electronic Check": 0.34,
            "Mailed Check": 0.16,
            "Bank Transfer (automatic)": 0.25,
            "Credit Card (automatic)": 0.25,
        },
        "price_multiplier": 1.0,
    },
}

def get_scenario_config(scenario_key: str) -> Dict[str, Any]:
    """Retrieve scenario configuration preset or fall back to mixed_usage."""
    return SCENARIO_CONFIGS.get(scenario_key, SCENARIO_CONFIGS["mixed_usage"]).copy()
