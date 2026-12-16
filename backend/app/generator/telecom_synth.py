"""
ChurnTelSynth AI - Core Synthetic Telecom Data Generation Engine
Generates realistic telecom customer usage, billing, demographics, and churn outcomes
with calibrated conditional distributions and explainable causal relationships.
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, List, Optional
from scipy.optimize import brentq
from scipy.special import expit

from .scenarios import get_scenario_config, SCENARIO_CONFIGS

REGIONS = [
    "California", "Texas", "New York", "Florida", "Illinois",
    "Pennsylvania", "Ohio", "Georgia", "North Carolina", "Washington",
    "Colorado", "Virginia", "Arizona", "Massachusetts", "Michigan"
]

INTERNET_TYPES = ["DSL", "Fiber optic", "5G Wireless", "None"]
GENDERS = ["Male", "Female", "Non-Binary"]

class TelecomSynthEngine:
    def __init__(self, seed: Optional[int] = None):
        if seed is not None:
            np.random.seed(seed)

    def generate(
        self,
        n_records: int = 1000,
        scenario: str = "mixed_usage",
        custom_config: Optional[Dict[str, Any]] = None,
        seed: Optional[int] = None
    ) -> pd.DataFrame:
        """
        Generates synthetic telecom records adhering to all 17 required attributes.
        """
        rng = np.random.default_rng(seed)
        
        # Merge scenario config with optional custom overrides
        cfg = get_scenario_config(scenario)
        if custom_config:
            cfg.update(custom_config)

        target_churn_rate = float(cfg.get("target_churn_rate", 0.26))
        # Ensure target churn is within realistic bounds (0.02 to 0.90)
        target_churn_rate = max(0.02, min(0.90, target_churn_rate))

        # 1. Customer IDs (Unique guaranteed)
        id_start = rng.integers(10000, 90000)
        customer_ids = [f"SYN-TEL-{id_start + i}" for i in range(n_records)]

        # 2. Demographics (Age & Gender)
        # Bimodal or normal age distribution between 18 and 85
        ages = np.clip(
            np.round(rng.normal(loc=43.5, scale=15.5, size=n_records)).astype(int),
            18, 85
        )
        gender_probs = [0.49, 0.49, 0.02]
        genders = rng.choice(GENDERS, size=n_records, p=gender_probs)
        locations = rng.choice(REGIONS, size=n_records)

        # 3. Subscription Plans (Basic, Standard, Premium)
        plan_dist = cfg.get("plan_distribution", {"Basic": 0.35, "Standard": 0.45, "Premium": 0.20})
        plan_names = ["Basic", "Standard", "Premium"]
        plan_probs = [plan_dist.get(p, 0.33) for p in plan_names]
        plan_sum = sum(plan_probs)
        plan_probs = [p / plan_sum for p in plan_probs]
        plans = rng.choice(plan_names, size=n_records, p=plan_probs)

        # 4. Tenure (Months)
        tenure_min, tenure_max = cfg.get("tenure_range", (1, 72))
        tenure_mean = cfg.get("tenure_mean", 30.0)
        
        # Gamma/exponential or uniform distribution tailored to scenario
        if scenario == "new_plan_launch":
            raw_tenures = rng.exponential(scale=tenure_mean, size=n_records) + tenure_min
        elif scenario == "low_churn":
            raw_tenures = rng.normal(loc=tenure_mean, scale=14.0, size=n_records)
        else:
            raw_tenures = rng.normal(loc=tenure_mean, scale=18.0, size=n_records)
            
        tenures = np.clip(np.round(raw_tenures).astype(int), tenure_min, tenure_max)

        # 5. Contract Types
        contract_dist = cfg.get("contract_distribution", {"Month-to-month": 0.55, "One year": 0.25, "Two year": 0.20})
        contract_names = ["Month-to-month", "One year", "Two year"]
        contract_probs = [contract_dist.get(c, 0.33) for c in contract_names]
        c_sum = sum(contract_probs)
        contract_probs = [c / c_sum for c in contract_probs]
        contracts = rng.choice(contract_names, size=n_records, p=contract_probs)

        # 6. Internet Service Type (correlated with plan)
        internet_services = []
        for p in plans:
            if p == "Basic":
                # Basic users more likely to have DSL or None
                i_type = rng.choice(INTERNET_TYPES, p=[0.55, 0.20, 0.15, 0.10])
            elif p == "Standard":
                # Standard users split DSL, Fiber, 5G
                i_type = rng.choice(INTERNET_TYPES, p=[0.25, 0.45, 0.25, 0.05])
            else:  # Premium
                # Premium users predominantly Fiber optic or 5G
                i_type = rng.choice(INTERNET_TYPES, p=[0.05, 0.70, 0.23, 0.02])
            internet_services.append(i_type)
        internet_services = np.array(internet_services)

        # 7. Usage Patterns (Data Usage GB, Call Minutes, SMS Count)
        usage_style = cfg.get("usage_pattern", "mixed")
        multiplier = cfg.get("price_multiplier", 1.0)

        data_usage = np.zeros(n_records)
        call_minutes = np.zeros(n_records)
        sms_count = np.zeros(n_records)
        monthly_charges = np.zeros(n_records)

        for i in range(n_records):
            p = plans[i]
            net = internet_services[i]

            # Base usage depending on plan
            if p == "Basic":
                data_mean, data_sd = 8.0, 4.0
                call_mean, call_sd = 220.0, 70.0
                sms_mean, sms_sd = 60.0, 30.0
                base_charge = rng.uniform(25.0, 45.0)
            elif p == "Standard":
                data_mean, data_sd = 35.0, 12.0
                call_mean, call_sd = 520.0, 120.0
                sms_mean, sms_sd = 180.0, 60.0
                base_charge = rng.uniform(50.0, 80.0)
            else:  # Premium
                data_mean, data_sd = 95.0, 35.0
                call_mean, call_sd = 850.0, 200.0
                sms_mean, sms_sd = 320.0, 100.0
                base_charge = rng.uniform(85.0, 130.0)

            # Adjust usage based on scenario usage_style
            usage_lower = str(usage_style).lower()
            if usage_lower in ["heavy", "high"]:
                data_mean *= 1.4
                call_mean *= 1.2
            elif usage_lower in ["low", "light"]:
                data_mean *= 0.65
                call_mean *= 0.70
            elif usage_lower == "exploratory":
                data_mean *= 0.9
                call_mean *= 0.85
            elif usage_lower == "high_cost_ratio":
                # Less usage relative to high charges!
                data_mean *= 0.8
                base_charge *= 1.15

            # Internet type surcharge / addon
            if net == "Fiber optic":
                base_charge += rng.uniform(15.0, 25.0)
                data_mean *= 1.3
            elif net == "5G Wireless":
                base_charge += rng.uniform(10.0, 18.0)
                data_mean *= 1.15
            elif net == "DSL":
                base_charge += rng.uniform(5.0, 10.0)
            else:
                data_mean = max(0.5, data_mean * 0.15)

            # Age modulation: Younger users use more data & SMS, less calls
            age_factor = 1.0 - (ages[i] - 18) / 100.0
            data_mean *= (0.7 + 0.6 * age_factor)
            sms_mean *= (0.5 + 0.9 * age_factor)

            # Sample actual metrics
            d_val = max(0.5, rng.normal(data_mean, max(1.0, data_sd)))
            c_val = max(10, int(rng.normal(call_mean, max(5.0, call_sd))))
            s_val = max(0, int(rng.normal(sms_mean, max(3.0, sms_sd))))
            m_val = round(base_charge * multiplier, 2)

            data_usage[i] = round(d_val, 2)
            call_minutes[i] = c_val
            sms_count[i] = s_val
            monthly_charges[i] = m_val

        # 8. Total Charges
        # Calculated from Tenure and Monthly Charges with realistic minor noise/promos
        total_charges = np.zeros(n_records)
        for i in range(n_records):
            t = tenures[i]
            m = monthly_charges[i]
            if t == 1:
                total_charges[i] = m
            else:
                # Slight loyalty discounts or fluctuations
                fluctuation = rng.uniform(0.96, 1.02)
                total_charges[i] = round(max(m, t * m * fluctuation), 2)

        # 9. Payment Methods
        pm_dist = cfg.get("payment_method_distribution", {
            "Electronic Check": 0.34,
            "Mailed Check": 0.16,
            "Bank Transfer (automatic)": 0.25,
            "Credit Card (automatic)": 0.25,
        })
        pm_names = list(pm_dist.keys())
        pm_probs = [pm_dist[k] for k in pm_names]
        pm_probs = [p / sum(pm_probs) for p in pm_probs]
        payment_methods = rng.choice(pm_names, size=n_records, p=pm_probs)

        # 10. Payment Delays & Support Calls
        support_lambda = cfg.get("support_call_lambda", 2.2)
        payment_delay_prob = cfg.get("payment_delay_prob", 0.20)

        payment_delays = np.zeros(n_records, dtype=int)
        support_calls = np.zeros(n_records, dtype=int)

        for i in range(n_records):
            # Check-based payment methods have higher chance of delay
            pm = payment_methods[i]
            eff_delay_prob = payment_delay_prob
            if "Check" in pm:
                eff_delay_prob = min(0.75, eff_delay_prob * 1.6)
            else:
                eff_delay_prob = max(0.02, eff_delay_prob * 0.4)

            # Number of delayed billing periods
            if rng.random() < eff_delay_prob:
                delays = rng.choice([1, 2, 3, 4], p=[0.55, 0.25, 0.14, 0.06])
            else:
                delays = 0
            payment_delays[i] = delays

            # Support calls correlate with delays and contract issues
            eff_lambda = support_lambda + (delays * 0.7)
            # Short tenure often has slightly more support calls during onboarding
            if tenures[i] <= 3:
                eff_lambda += 0.8
            support_calls[i] = min(12, int(rng.poisson(lam=max(0.2, eff_lambda))))

        # 11. Churn Probability & Label Generation (Calibrated Causal Model)
        # Compute baseline logit scores z_i
        z = np.zeros(n_records)
        for i in range(n_records):
            score = 0.0
            
            # Contract effect
            if contracts[i] == "Month-to-month":
                score += 1.35
            elif contracts[i] == "One year":
                score -= 0.65
            elif contracts[i] == "Two year":
                score -= 1.60

            # Tenure effect (longer tenure -> customer stickiness)
            score -= (tenures[i] / 72.0) * 1.85

            # Support calls effect (exponential dissatisfaction)
            if support_calls[i] == 0:
                score -= 0.4
            elif support_calls[i] == 1:
                score -= 0.1
            elif support_calls[i] == 2:
                score += 0.3
            elif support_calls[i] >= 3:
                score += 0.9 + (support_calls[i] - 3) * 0.45

            # Payment delay effect
            score += payment_delays[i] * 0.75

            # Payment method effect
            if payment_methods[i] == "Electronic Check":
                score += 0.45
            elif "automatic" in payment_methods[i]:
                score -= 0.40

            # Price sensitivity / Value perception
            # High monthly charge relative to plan
            if monthly_charges[i] > 95.0 and internet_services[i] == "DSL":
                score += 0.65  # paying a lot for slow DSL -> frustration
            elif monthly_charges[i] > 110.0:
                score += 0.35

            # Minor age effect (seniors more price sensitive, tech-savvy youth switch faster)
            if ages[i] > 65:
                score += 0.2
            elif ages[i] < 25:
                score += 0.15

            # Random latent noise
            score += rng.normal(0.0, 0.45)
            z[i] = score

        # Find calibrated intercept c such that average sigmoid(z + c) == target_churn_rate
        def root_func(c_val):
            probs = expit(z + c_val)
            return np.mean(probs) - target_churn_rate

        try:
            calibrated_c = brentq(root_func, -15.0, 15.0)
        except Exception:
            # Fallback if boundary issues
            calibrated_c = np.log(target_churn_rate / (1.0 - target_churn_rate)) - np.mean(z)

        churn_probs = expit(z + calibrated_c)
        
        # Sample Bernoulli churn decision
        churn_random_draw = rng.random(n_records)
        churn_binary = (churn_random_draw < churn_probs).astype(int)
        churn_labels = ["Yes" if cb == 1 else "No" for cb in churn_binary]

        # Construct DataFrame with exactly the 17 specified attributes
        df = pd.DataFrame({
            "Customer_ID": customer_ids,
            "Age": ages,
            "Gender": genders,
            "Location": locations,
            "Subscription_Plan": plans,
            "Tenure": tenures,
            "Monthly_Charges": monthly_charges,
            "Total_Charges": total_charges,
            "Data_Usage_GB": data_usage,
            "Call_Minutes": call_minutes,
            "SMS_Count": sms_count,
            "Support_Calls": support_calls,
            "Payment_Method": payment_methods,
            "Payment_Delays": payment_delays,
            "Contract_Type": contracts,
            "Internet_Service_Type": internet_services,
            "Churn": churn_labels,
        })

        return df

    def get_dataset_summary(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Calculates rich summary statistics and distribution metrics for frontend dashboard."""
        total_customers = len(df)
        churn_counts = df["Churn"].value_counts().to_dict()
        churn_yes = int(churn_counts.get("Yes", 0))
        churn_no = int(churn_counts.get("No", 0))
        churn_rate = round((churn_yes / total_customers * 100) if total_customers > 0 else 0.0, 2)

        # Plan distribution
        plan_counts = df["Subscription_Plan"].value_counts().to_dict()

        # Contract distribution
        contract_counts = df["Contract_Type"].value_counts().to_dict()

        # Internet Service distribution
        internet_counts = df["Internet_Service_Type"].value_counts().to_dict()

        # Payment Method distribution
        payment_counts = df["Payment_Method"].value_counts().to_dict()

        # Churn by Plan
        churn_by_plan = {}
        for plan in ["Basic", "Standard", "Premium"]:
            subset = df[df["Subscription_Plan"] == plan]
            if len(subset) > 0:
                p_churn = round((subset["Churn"] == "Yes").mean() * 100, 2)
                churn_by_plan[plan] = {
                    "total": len(subset),
                    "churn_count": int((subset["Churn"] == "Yes").sum()),
                    "churn_rate": p_churn
                }
            else:
                churn_by_plan[plan] = {"total": 0, "churn_count": 0, "churn_rate": 0.0}

        # Churn by Contract
        churn_by_contract = {}
        for contract in ["Month-to-month", "One year", "Two year"]:
            subset = df[df["Contract_Type"] == contract]
            if len(subset) > 0:
                c_churn = round((subset["Churn"] == "Yes").mean() * 100, 2)
                churn_by_contract[contract] = {
                    "total": len(subset),
                    "churn_count": int((subset["Churn"] == "Yes").sum()),
                    "churn_rate": c_churn
                }
            else:
                churn_by_contract[contract] = {"total": 0, "churn_count": 0, "churn_rate": 0.0}

        # Tenure vs Churn bins (0-12, 13-24, 25-36, 37-48, 49-60, 61+)
        tenure_bins = [0, 12, 24, 36, 48, 60, 100]
        tenure_labels = ["1-12m", "13-24m", "25-36m", "37-48m", "49-60m", "61m+"]
        df_copy = df.copy()
        df_copy["Tenure_Group"] = pd.cut(df_copy["Tenure"], bins=tenure_bins, labels=tenure_labels, right=True)
        tenure_churn_data = []
        for grp in tenure_labels:
            grp_subset = df_copy[df_copy["Tenure_Group"] == grp]
            count = len(grp_subset)
            c_yes = int((grp_subset["Churn"] == "Yes").sum())
            c_rate = round((c_yes / count * 100) if count > 0 else 0.0, 2)
            tenure_churn_data.append({
                "group": grp,
                "total": count,
                "churned": c_yes,
                "churn_rate": c_rate
            })

        # Numerical averages
        numeric_averages = {
            "avg_age": round(float(df["Age"].mean()), 1),
            "avg_tenure": round(float(df["Tenure"].mean()), 1),
            "avg_monthly_charges": round(float(df["Monthly_Charges"].mean()), 2),
            "avg_total_charges": round(float(df["Total_Charges"].mean()), 2),
            "avg_data_usage_gb": round(float(df["Data_Usage_GB"].mean()), 2),
            "avg_call_minutes": round(float(df["Call_Minutes"].mean()), 1),
            "avg_sms_count": round(float(df["SMS_Count"].mean()), 1),
            "avg_support_calls": round(float(df["Support_Calls"].mean()), 2),
            "avg_payment_delays": round(float(df["Payment_Delays"].mean()), 2),
        }

        # Monthly charges distribution (5 buckets)
        charge_min = float(df["Monthly_Charges"].min())
        charge_max = float(df["Monthly_Charges"].max())
        step = (charge_max - charge_min) / 5.0
        charge_hist = []
        for b in range(5):
            low = round(charge_min + b * step, 1)
            high = round(charge_min + (b + 1) * step, 1)
            bin_count = int(((df["Monthly_Charges"] >= low) & (df["Monthly_Charges"] <= high)).sum())
            charge_hist.append({
                "range": f"${low}-${high}",
                "count": bin_count
            })

        return {
            "total_customers": total_customers,
            "churn_yes": churn_yes,
            "churn_no": churn_no,
            "churn_percentage": churn_rate,
            "plan_distribution": plan_counts,
            "contract_distribution": contract_counts,
            "internet_distribution": internet_counts,
            "payment_distribution": payment_counts,
            "churn_by_plan": churn_by_plan,
            "churn_by_contract": churn_by_contract,
            "tenure_vs_churn": tenure_churn_data,
            "numeric_averages": numeric_averages,
            "monthly_charges_histogram": charge_hist,
        }
