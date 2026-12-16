"""
ChurnTelSynth AI - Gemini Telecom Rule Shaping Service
Uses Google Gemini (gemini-3.5-flash-lite) to propose calibrated telecom generation rules
and distributions for synthetic customer synthesis.
"""

import os
import json
import re
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from dotenv import load_dotenv

from .scenarios import SCENARIO_CONFIGS

# Ensure backend/.env is loaded without exposing secrets
env_path = Path(__file__).resolve().parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(dotenv_path=env_path)
else:
    load_dotenv()

GEMINI_MODEL = "gemini-3.5-flash-lite"


def _clean_json_text(text: str) -> str:
    """Extracts JSON substring from Gemini response, stripping markdown fences if present."""
    text = text.strip()
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if match:
        return match.group(1).strip()
    return text


def shape_telecom_rules(
    scenario: str,
    scenario_info: Dict[str, Any],
    user_overrides: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Asks Gemini to propose structured telecom generation rules and distributions
    for the chosen scenario. Validates and bounds the output strictly in Python.
    
    Returns:
        dict containing:
            - success: bool
            - source: "gemini" or "preset"
            - message: status explanation for the user
            - rules: dict of validated parameters (or empty if failed)
            - model: model identifier used
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return {
            "success": False,
            "source": "preset",
            "message": "Preset rules used (GEMINI_API_KEY not configured in backend/.env)",
            "rules": {},
            "model": GEMINI_MODEL
        }

    try:
        from google import genai
        client = genai.Client(api_key=api_key)
    except Exception as e:
        return {
            "success": False,
            "source": "preset",
            "message": f"Preset rules used (Gemini client initialization failed: {type(e).__name__})",
            "rules": {},
            "model": GEMINI_MODEL
        }

    scenario_name = scenario_info.get("name", scenario.replace("_", " ").title())
    scenario_desc = scenario_info.get("description", "")
    target_churn_hint = user_overrides.get("target_churn_rate") if user_overrides else None

    prompt = f"""You are an expert telecom data scientist shaping generation parameters for a synthetic telecom customer dataset.
Scenario: {scenario_name}
Scenario Description: {scenario_desc}
{"Requested Target Churn Rate Hint: " + str(target_churn_hint) if target_churn_hint is not None else ""}

Propose realistic, calibrated generation rules and parameter distributions for this telecom cohort.
Output ONLY a single valid JSON object with EXACTLY these keys:
{{
  "target_churn_rate": float between 0.05 and 0.75,
  "plan_distribution": {{"Basic": float, "Standard": float, "Premium": float}},
  "tenure_range": [int min_tenure, int max_tenure] between 1 and 72,
  "tenure_mean": float within tenure_range,
  "usage_pattern": one of "Low", "Medium", "High", "Mixed",
  "contract_distribution": {{"Month-to-month": float, "One year": float, "Two year": float}},
  "support_call_lambda": float between 0.8 and 6.0,
  "payment_delay_prob": float between 0.05 and 0.60,
  "price_multiplier": float between 0.80 and 1.30,
  "rationale": "1-2 concise sentences explaining why these parameters model the scenario."
}}
Ensure the probabilities in plan_distribution sum to 1.0, and contract_distribution sum to 1.0.
Output ONLY the JSON object, with no markdown fences or other text."""

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )
        
        raw_text = getattr(response, "text", "")
        if not raw_text:
            return {
                "success": False,
                "source": "preset",
                "message": "Preset rules used (Gemini returned an empty response)",
                "rules": {},
                "model": GEMINI_MODEL
            }

        cleaned = _clean_json_text(raw_text)
        data = json.loads(cleaned)

        # Validate and bound all fields in Python
        validated_rules = _validate_and_bound_rules(data, scenario_info)

        return {
            "success": True,
            "source": "gemini",
            "message": f"Gemini rules applied ({GEMINI_MODEL}): {validated_rules.get('rationale', 'Rules shaped successfully.')}",
            "rules": validated_rules,
            "model": GEMINI_MODEL
        }

    except Exception as e:
        err_msg = type(e).__name__
        if "getaddrinfo failed" in str(e).lower():
            err_msg = "Network connectivity unavailable"
        elif "quota" in str(e).lower() or "429" in str(e):
            err_msg = "API rate limit reached"
        elif "json" in str(e).lower() or "decode" in str(e).lower():
            err_msg = "Model output was not valid JSON"

        return {
            "success": False,
            "source": "preset",
            "message": f"Preset rules used (Gemini fallback: {err_msg})",
            "rules": {},
            "model": GEMINI_MODEL
        }


def _validate_and_bound_rules(data: Dict[str, Any], fallback_cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Strictly validates and bounds all parameter distributions proposed by Gemini."""
    rules: Dict[str, Any] = {}

    # 1. Target churn rate (bound 0.02 to 0.90)
    try:
        val = float(data.get("target_churn_rate", fallback_cfg.get("target_churn_rate", 0.26)))
        rules["target_churn_rate"] = round(max(0.02, min(0.90, val)), 4)
    except (ValueError, TypeError):
        rules["target_churn_rate"] = fallback_cfg.get("target_churn_rate", 0.26)

    # 2. Plan distribution (normalize Basic, Standard, Premium)
    plan_raw = data.get("plan_distribution") or fallback_cfg.get("plan_distribution", {})
    plans = ["Basic", "Standard", "Premium"]
    try:
        probs = [max(0.01, float(plan_raw.get(p, 0.33))) for p in plans]
        total = sum(probs)
        rules["plan_distribution"] = {p: round(probs[i] / total, 4) for i, p in enumerate(plans)}
    except Exception:
        rules["plan_distribution"] = fallback_cfg.get("plan_distribution", {"Basic": 0.35, "Standard": 0.45, "Premium": 0.20})

    # 3. Tenure range & mean
    try:
        t_range = data.get("tenure_range")
        if isinstance(t_range, (list, tuple)) and len(t_range) == 2:
            t_min = max(1, min(70, int(t_range[0])))
            t_max = max(t_min + 1, min(72, int(t_range[1])))
        else:
            t_min, t_max = fallback_cfg.get("tenure_range", (1, 72))
        rules["tenure_range"] = (t_min, t_max)

        mean_val = float(data.get("tenure_mean", (t_min + t_max) / 2.0))
        rules["tenure_mean"] = round(max(float(t_min), min(float(t_max), mean_val)), 1)
    except Exception:
        rules["tenure_range"] = fallback_cfg.get("tenure_range", (1, 72))
        rules["tenure_mean"] = fallback_cfg.get("tenure_mean", 30.0)

    # 4. Usage pattern
    usage = str(data.get("usage_pattern", fallback_cfg.get("usage_pattern", "Mixed"))).capitalize()
    if usage not in ["Low", "Medium", "High", "Mixed"]:
        usage = "Mixed"
    rules["usage_pattern"] = usage

    # 5. Contract distribution (normalize Month-to-month, One year, Two year)
    contracts = ["Month-to-month", "One year", "Two year"]
    contract_raw = data.get("contract_distribution") or fallback_cfg.get("contract_distribution", {})
    try:
        c_probs = [max(0.01, float(contract_raw.get(c, 0.33))) for c in contracts]
        c_total = sum(c_probs)
        rules["contract_distribution"] = {c: round(c_probs[i] / c_total, 4) for i, c in enumerate(contracts)}
    except Exception:
        rules["contract_distribution"] = fallback_cfg.get("contract_distribution", {"Month-to-month": 0.55, "One year": 0.25, "Two year": 0.20})

    # 6. Support call lambda (0.5 to 8.0)
    try:
        sc_val = float(data.get("support_call_lambda", fallback_cfg.get("support_call_lambda", 2.2)))
        rules["support_call_lambda"] = round(max(0.5, min(8.0, sc_val)), 2)
    except (ValueError, TypeError):
        rules["support_call_lambda"] = fallback_cfg.get("support_call_lambda", 2.2)

    # 7. Payment delay probability (0.02 to 0.80)
    try:
        pd_val = float(data.get("payment_delay_prob", fallback_cfg.get("payment_delay_prob", 0.20)))
        rules["payment_delay_prob"] = round(max(0.02, min(0.80, pd_val)), 4)
    except (ValueError, TypeError):
        rules["payment_delay_prob"] = fallback_cfg.get("payment_delay_prob", 0.20)

    # 8. Price multiplier (0.70 to 1.50)
    try:
        pm_val = float(data.get("price_multiplier", fallback_cfg.get("price_multiplier", 1.0)))
        rules["price_multiplier"] = round(max(0.70, min(1.50, pm_val)), 2)
    except (ValueError, TypeError):
        rules["price_multiplier"] = fallback_cfg.get("price_multiplier", 1.0)

    # 9. Rationale
    rationale = str(data.get("rationale", "")).strip()
    if not rationale:
        rationale = f"Calibrated {rules['usage_pattern']} usage rules with target churn rate {round(rules['target_churn_rate'] * 100, 1)}%."
    rules["rationale"] = rationale[:250]

    return rules


def _extract_count_from_prompt(prompt: str) -> Optional[int]:
    """Extracts requested record count from freeform text, bounded between 50 and 50000."""
    p_lower = prompt.lower()
    
    # Check for 'Xk' pattern (e.g., 5k, 10k)
    k_match = re.search(r"\b(\d+(?:\.\d+)?)\s*k\b", p_lower)
    if k_match:
        try:
            val = int(float(k_match.group(1)) * 1000)
            return max(50, min(50000, val))
        except (ValueError, TypeError):
            pass

    # Check for patterns like '5,000 customers', '1000 records', 'generate 500'
    patterns = [
        r"(\d{1,3}(?:,\d{3})+|\d+)\s*(?:customers?|records?|users?|rows?|subscribers?|samples?|cohort)",
        r"(?:generate|synthesize|create|simulate)\s*(?:about\s*|around\s*)?(\d{1,3}(?:,\d{3})+|\d+)",
        r"\b(\d{1,3}(?:,\d{3})+|\d{3,5})\b"
    ]
    for pattern in patterns:
        match = re.search(pattern, p_lower)
        if match:
            clean_str = match.group(1).replace(",", "")
            try:
                val = int(clean_str)
                if 50 <= val <= 50000:
                    return val
            except (ValueError, TypeError):
                continue
    return None


def _heuristic_chat_fallback(prompt: str, err_reason: str) -> Dict[str, Any]:
    """
    Fallback deterministic parser when Gemini API is unavailable or returns invalid data.
    Ensures safe, bounded execution without claiming Gemini was used.
    """
    p_lower = prompt.lower()
    rec_count = _extract_count_from_prompt(prompt) or 1000

    # Scenario detection
    if any(k in p_lower for k in ["high churn", "leaving", "churning", "dissatisfied", "churn risk", "cancel", "complaint"]):
        scenario = "high_churn"
    elif any(k in p_lower for k in ["low churn", "loyal", "retention", "retained", "satisfied"]):
        scenario = "low_churn"
    elif any(k in p_lower for k in ["premium", "vip", "enterprise", "fiber", "high tier", "high usage", "unlimited"]):
        scenario = "premium_plan"
    elif any(k in p_lower for k in ["new plan", "launch", "promotional", "onboarding", "new customer", "trial"]):
        scenario = "new_plan_launch"
    else:
        scenario = "mixed_usage"

    base_cfg = SCENARIO_CONFIGS.get(scenario, SCENARIO_CONFIGS["mixed_usage"])
    rules = dict(base_cfg)

    # Heuristic adjustments based on mentions
    if "month-to-month" in p_lower or "month to month" in p_lower or "prepaid" in p_lower:
        rules["contract_distribution"] = {"Month-to-month": 0.80, "One year": 0.15, "Two year": 0.05}
    elif "two year" in p_lower or "annual" in p_lower or "contract" in p_lower and "long" in p_lower:
        rules["contract_distribution"] = {"Month-to-month": 0.20, "One year": 0.40, "Two year": 0.40}

    if "high support" in p_lower or "frequent support" in p_lower or "calls" in p_lower:
        rules["support_call_lambda"] = 4.5
    elif "low support" in p_lower or "minimal support" in p_lower:
        rules["support_call_lambda"] = 1.0

    if "high churn" in p_lower and rules.get("target_churn_rate", 0.26) < 0.45:
        rules["target_churn_rate"] = 0.52
    elif "low churn" in p_lower and rules.get("target_churn_rate", 0.26) > 0.15:
        rules["target_churn_rate"] = 0.11

    rules["rationale"] = (
        f"Interpreted via preset heuristics for scenario '{base_cfg.get('name', scenario)}' "
        f"targeting {round(rules.get('target_churn_rate', 0.26) * 100, 1)}% churn."
    )

    return {
        "success": True,
        "source": "preset",
        "gemini_used": False,
        "gemini_status": "fallback",
        "message": f"Preset rules used (Gemini fallback: {err_reason})",
        "record_count": rec_count,
        "scenario": scenario,
        "rules": rules,
        "rationale": rules["rationale"],
        "model": GEMINI_MODEL
    }


def _validate_and_bound_chat_config(data: Dict[str, Any], prompt: str) -> Tuple[int, str, Dict[str, Any]]:
    """
    Validates, bounds, and normalizes Gemini's natural language interpretation.
    Returns: (record_count, scenario, rules_dict)
    """
    # 1. Record count
    rec_count = None
    try:
        raw_count = data.get("record_count")
        if raw_count is not None:
            rec_count = int(raw_count)
    except (ValueError, TypeError):
        rec_count = None

    if rec_count is None or not (50 <= rec_count <= 50000):
        # Check if regex extracted from prompt can salvage the count
        extracted = _extract_count_from_prompt(prompt)
        rec_count = extracted if extracted else 1000
    rec_count = max(50, min(50000, rec_count))

    # 2. Scenario
    valid_scenarios = ["high_churn", "low_churn", "premium_plan", "new_plan_launch", "mixed_usage"]
    raw_scenario = str(data.get("scenario", "")).lower().strip()
    if raw_scenario in valid_scenarios:
        scenario = raw_scenario
    else:
        # Fallback scenario mapping based on target churn
        try:
            target_cr = float(data.get("target_churn_rate", 0.26))
            if target_cr >= 0.40:
                scenario = "high_churn"
            elif target_cr <= 0.15:
                scenario = "low_churn"
            else:
                scenario = "mixed_usage"
        except (ValueError, TypeError):
            scenario = "mixed_usage"

    fallback_cfg = SCENARIO_CONFIGS.get(scenario, SCENARIO_CONFIGS["mixed_usage"])
    rules = _validate_and_bound_rules(data, fallback_cfg)

    return rec_count, scenario, rules


def interpret_chat_prompt(prompt: str) -> Dict[str, Any]:
    """
    Uses Gemini (gemini-3.5-flash-lite) to interpret natural language dataset requests
    into structured, strictly bounded telecom generation configurations.
    """
    if not prompt or not prompt.strip():
        return {
            "success": False,
            "source": "error",
            "gemini_used": False,
            "gemini_status": "error",
            "message": "Prompt cannot be empty. Please describe the customer dataset you would like to generate.",
            "record_count": 1000,
            "scenario": "mixed_usage",
            "rules": {},
            "model": GEMINI_MODEL
        }

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return _heuristic_chat_fallback(prompt, "GEMINI_API_KEY not configured in backend/.env")

    try:
        from google import genai
        client = genai.Client(api_key=api_key)
    except Exception as e:
        return _heuristic_chat_fallback(prompt, f"Gemini client initialization failed: {type(e).__name__}")

    system_prompt = f"""You are an expert telecom data scientist configuring synthetic customer data generation for ChurnTelSynth AI.
The user wants to generate a telecom customer cohort described in natural language.

User Request:
"{prompt}"

Translate this request into concrete, realistic telecom generation parameters.
Interpret all explicitly stated or implied customer traits, such as:
- Number of records requested (e.g. "5,000 customers", "500", "10k". Default to 1000 if not stated).
- Scenario: one of "high_churn", "low_churn", "premium_plan", "new_plan_launch", "mixed_usage".
- Target churn rate: float between 0.02 and 0.90.
- Plan proportions: Basic, Standard, Premium (must sum to 1.0).
- Contract proportions: Month-to-month, One year, Two year (must sum to 1.0).
- Tenure range: [min_tenure, max_tenure] in months between 1 and 72.
- Tenure mean: average months within tenure range.
- Usage pattern: one of "Low", "Medium", "High", "Mixed".
- Support call rate: support_call_lambda (average calls/mo, float between 0.5 and 8.0).
- Payment delay probability: payment_delay_prob (float between 0.02 and 0.80).
- Price multiplier: float between 0.70 and 1.50.
- Seed: integer if user specified a random seed, otherwise null.
- Rationale: 1-2 concise sentences summarizing the interpreted customer persona and distribution rules.

Output ONLY a single valid JSON object with EXACTLY this structure:
{{
  "record_count": 1000,
  "scenario": "high_churn",
  "target_churn_rate": 0.52,
  "plan_distribution": {{"Basic": 0.40, "Standard": 0.40, "Premium": 0.20}},
  "contract_distribution": {{"Month-to-month": 0.75, "One year": 0.15, "Two year": 0.10}},
  "tenure_range": [1, 24],
  "tenure_mean": 8.0,
  "usage_pattern": "Medium",
  "support_call_lambda": 4.0,
  "payment_delay_prob": 0.40,
  "price_multiplier": 1.20,
  "seed": null,
  "rationale": "High churn cohort dominated by short tenure and month-to-month contracts."
}}
Do NOT output any markdown ticks, preambles, or additional text."""

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=system_prompt
        )

        raw_text = getattr(response, "text", "")
        if not raw_text:
            return _heuristic_chat_fallback(prompt, "Gemini returned empty response")

        cleaned = _clean_json_text(raw_text)
        data = json.loads(cleaned)

        rec_count, scenario, validated_rules = _validate_and_bound_chat_config(data, prompt)

        rationale = validated_rules.get("rationale") or f"Interpreted {scenario} scenario with {rec_count:,} records."

        return {
            "success": True,
            "source": "gemini",
            "gemini_used": True,
            "gemini_status": "applied",
            "message": f"Gemini rules applied ({GEMINI_MODEL}): {rationale}",
            "record_count": rec_count,
            "scenario": scenario,
            "rules": validated_rules,
            "rationale": rationale,
            "model": GEMINI_MODEL
        }

    except Exception as e:
        err_msg = type(e).__name__
        err_str = str(e).lower()
        if "getaddrinfo failed" in err_str:
            err_msg = "Network connectivity unavailable"
        elif "quota" in err_str or "429" in err_str:
            err_msg = "API rate limit reached"
        elif "json" in err_str or "decode" in err_str:
            err_msg = "Model output was not valid JSON"

        return _heuristic_chat_fallback(prompt, err_msg)

