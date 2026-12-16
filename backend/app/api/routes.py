"""
ChurnTelSynth AI - API Route Handlers
Exposes endpoints for generation, visualization statistics, preview, export, and ML evaluation.
"""

from fastapi import APIRouter, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List

from ..generator.telecom_synth import TelecomSynthEngine
from ..generator.scenarios import SCENARIO_CONFIGS
from ..generator.gemini_shaper import shape_telecom_rules, interpret_chat_prompt
from ..ml.model_trainer import ChurnModelService
from ..storage.dataset_manager import dataset_manager

router = APIRouter(prefix="/api")

synth_engine = TelecomSynthEngine()
ml_service = ChurnModelService()

class ChatGenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=2, max_length=2000, description="Natural language dataset requirements")
    seed: Optional[int] = Field(default=None, description="Optional random seed override")

class GenerateRequest(BaseModel):
    n_records: int = Field(default=1000, ge=50, le=50000, description="Number of customer records to generate")
    scenario: str = Field(default="mixed_usage", description="Preset scenario key")
    use_gemini: bool = Field(default=False, description="Whether to use Gemini to shape telecom generation rules")
    target_churn_rate: Optional[float] = Field(default=None, ge=0.01, le=0.95, description="Target churn rate (0.01 to 0.95)")
    plan_distribution: Optional[Dict[str, float]] = None
    plan_proportions: Optional[Dict[str, float]] = None
    tenure_range: Optional[List[int]] = None
    usage_pattern: Optional[str] = None
    contract_distribution: Optional[Dict[str, float]] = None
    contract_proportions: Optional[Dict[str, float]] = None
    seed: Optional[int] = None
    random_state: Optional[int] = None

class TrainModelRequest(BaseModel):
    model_name: str = Field(default="random_forest", description="logistic_regression, random_forest, or gradient_boosting")
    test_size: float = Field(default=0.20, ge=0.10, le=0.40)
    random_state: int = Field(default=42)

@router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "ChurnTelSynth AI",
        "has_active_dataset": dataset_manager.get_dataset() is not None,
        "active_records": len(dataset_manager.get_dataset()) if dataset_manager.get_dataset() is not None else 0
    }

@router.get("/scenarios")
def get_scenarios():
    """Returns available scenarios with metadata and description."""
    return {
        "scenarios": [
            {
                "key": key,
                "name": cfg["name"],
                "description": cfg["description"],
                "target_churn_rate": cfg["target_churn_rate"],
                "plan_distribution": cfg["plan_distribution"],
                "tenure_range": cfg["tenure_range"],
                "usage_pattern": cfg["usage_pattern"],
                "contract_distribution": cfg["contract_distribution"]
            }
            for key, cfg in SCENARIO_CONFIGS.items()
        ]
    }

@router.post("/generate")
def generate_dataset(req: GenerateRequest):
    """
    Generates synthetic telecom dataset according to user parameters, scenarios,
    and optional Gemini rule shaping.
    """
    # Resolve aliases between frontend and backend
    plan_dist = req.plan_distribution or req.plan_proportions
    contract_dist = req.contract_distribution or req.contract_proportions
    seed_val = req.seed if req.seed is not None else req.random_state

    # Collect explicit user overrides
    user_overrides = {}
    if req.target_churn_rate is not None:
        user_overrides["target_churn_rate"] = req.target_churn_rate
    if plan_dist is not None:
        user_overrides["plan_distribution"] = plan_dist
    if req.tenure_range is not None and len(req.tenure_range) == 2:
        user_overrides["tenure_range"] = (req.tenure_range[0], req.tenure_range[1])
    if req.usage_pattern is not None:
        user_overrides["usage_pattern"] = req.usage_pattern
    if contract_dist is not None:
        user_overrides["contract_distribution"] = contract_dist

    # Apply Gemini rule shaping if requested
    scenario_info = SCENARIO_CONFIGS.get(req.scenario, {})
    if req.use_gemini:
        gemini_result = shape_telecom_rules(
            scenario=req.scenario,
            scenario_info=scenario_info,
            user_overrides=user_overrides
        )
        if gemini_result["success"]:
            # Use Gemini's validated and bounded rules directly for generation
            final_config = dict(gemini_result["rules"])
            gemini_info = {
                "gemini_requested": True,
                "gemini_used": True,
                "gemini_status": "applied",
                "gemini_message": gemini_result["message"],
                "gemini_model": gemini_result.get("model", "gemini-3.5-flash-lite"),
                "gemini_rules": gemini_result["rules"]
            }
        else:
            # Fall back to preset rules if Gemini is unavailable
            final_config = user_overrides
            gemini_info = {
                "gemini_requested": True,
                "gemini_used": False,
                "gemini_status": "fallback",
                "gemini_message": gemini_result["message"],
                "gemini_model": gemini_result.get("model", "gemini-3.5-flash-lite"),
                "gemini_rules": None
            }
    else:
        # Standard preset generation
        final_config = user_overrides
        gemini_info = {
            "gemini_requested": False,
            "gemini_used": False,
            "gemini_status": "disabled",
            "gemini_message": "Preset scenario rules applied (Gemini disabled).",
            "gemini_model": None,
            "gemini_rules": None
        }

    try:
        # Python generates all customer rows
        df = synth_engine.generate(
            n_records=req.n_records,
            scenario=req.scenario,
            custom_config=final_config,
            seed=seed_val
        )
        dataset_manager.set_dataset(
            df,
            scenario=req.scenario,
            config=req.model_dump(),
            extra_meta=gemini_info
        )
        summary = synth_engine.get_dataset_summary(df)

        return {
            "success": True,
            "message": f"Successfully generated {len(df)} synthetic telecom customer records.",
            "metadata": dataset_manager.get_metadata(),
            "summary": summary,
            "gemini": gemini_info
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")

@router.post("/generate/chat")
def generate_dataset_from_chat(req: ChatGenerateRequest):
    """
    Interprets natural-language requirements using Gemini 3.5 Flash-Lite into
    structured telecom distributions and parameters, then synthesizes customer rows locally.
    """
    clean_prompt = req.prompt.strip()
    if not clean_prompt:
        raise HTTPException(status_code=400, detail="Prompt cannot be empty.")

    # 1. Use Gemini to interpret prompt into structured generation rules
    result = interpret_chat_prompt(clean_prompt)

    rec_count = result["record_count"]
    scenario = result["scenario"]
    rules = result["rules"]
    seed_val = req.seed if req.seed is not None else rules.get("seed")

    gemini_info = {
        "gemini_requested": True,
        "gemini_used": result.get("gemini_used", False),
        "gemini_status": result.get("gemini_status", "fallback"),
        "gemini_message": result.get("message", ""),
        "gemini_model": result.get("model", "gemini-3.5-flash-lite"),
        "gemini_rules": rules,
        "rationale": result.get("rationale", "")
    }

    try:
        # 2. Python synthesizes all records locally using the scalable generator
        df = synth_engine.generate(
            n_records=rec_count,
            scenario=scenario,
            custom_config=rules,
            seed=seed_val
        )

        dataset_manager.set_dataset(
            df,
            scenario=scenario,
            config={
                "prompt": clean_prompt,
                "record_count": rec_count,
                "interpreted_rules": rules
            },
            extra_meta=gemini_info
        )

        summary = synth_engine.get_dataset_summary(df)

        return {
            "success": True,
            "message": f"Successfully synthesized {len(df):,} customer records based on your description.",
            "prompt": clean_prompt,
            "interpreted": {
                "record_count": rec_count,
                "scenario": scenario,
                "target_churn_rate": rules.get("target_churn_rate"),
                "plan_distribution": rules.get("plan_distribution"),
                "contract_distribution": rules.get("contract_distribution"),
                "usage_pattern": rules.get("usage_pattern"),
                "tenure_range": list(rules.get("tenure_range", (1, 72))),
                "support_call_lambda": rules.get("support_call_lambda"),
                "payment_delay_prob": rules.get("payment_delay_prob"),
                "rationale": result.get("rationale", "")
            },
            "gemini": gemini_info,
            "metadata": dataset_manager.get_metadata(),
            "summary": summary
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")

@router.get("/dataset/summary")
def get_dataset_summary():
    """Returns statistical KPI summary and breakdown for visualization charts."""
    df = dataset_manager.get_dataset()
    if df is None:
        # Generate initial default dataset if none exists yet
        df = synth_engine.generate(n_records=1000, scenario="mixed_usage")
        dataset_manager.set_dataset(df, scenario="mixed_usage")

    summary = synth_engine.get_dataset_summary(df)
    return {
        "metadata": dataset_manager.get_metadata(),
        "summary": summary
    }

@router.get("/dataset/preview")
def get_dataset_preview(
    page: int = 1,
    page_size: int = 25,
    search: Optional[str] = None,
    churn_filter: Optional[str] = None,
    plan_filter: Optional[str] = None,
    contract_filter: Optional[str] = None,
    sort_by: Optional[str] = None,
    sort_asc: bool = True
):
    """Returns paginated and filtered records for the data preview table."""
    # Handle direct function call cases where Query defaults might be passed
    if not isinstance(search, str):
        search = None
    if not isinstance(churn_filter, str):
        churn_filter = None
    if not isinstance(plan_filter, str):
        plan_filter = None
    if not isinstance(contract_filter, str):
        contract_filter = None
    if not isinstance(sort_by, str):
        sort_by = None
    df = dataset_manager.get_dataset()
    if df is None:
        df = synth_engine.generate(n_records=1000, scenario="mixed_usage")
        dataset_manager.set_dataset(df, scenario="mixed_usage")

    preview = dataset_manager.get_preview(
        page=page,
        page_size=page_size,
        search=search,
        churn_filter=churn_filter,
        plan_filter=plan_filter,
        contract_filter=contract_filter,
        sort_by=sort_by,
        sort_asc=sort_asc
    )
    return preview

@router.get("/dataset/export/csv")
def export_csv():
    """Streams the current dataset as a downloadable CSV."""
    df = dataset_manager.get_dataset()
    if df is None:
        raise HTTPException(status_code=404, detail="No dataset available. Please generate one first.")
    
    stream = dataset_manager.export_csv()
    filename = f"churn_synthetic_data_{len(df)}_records.csv"
    return Response(
        content=stream.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Type": "text/csv; charset=utf-8",
            "X-Content-Type-Options": "nosniff"
        }
    )

@router.get("/dataset/export/excel")
def export_excel():
    """Streams the current dataset as a downloadable Excel (.xlsx) file."""
    df = dataset_manager.get_dataset()
    if df is None:
        raise HTTPException(status_code=404, detail="No dataset available. Please generate one first.")

    stream = dataset_manager.export_excel()
    filename = f"churn_synthetic_data_{len(df)}_records.xlsx"
    return Response(
        content=stream.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "X-Content-Type-Options": "nosniff"
        }
    )

@router.get("/models/list")
def list_models():
    """Lists supported churn prediction models."""
    return {
        "models": [
            {
                "id": "random_forest",
                "name": "Random Forest Classifier",
                "description": "Ensemble of balanced decision trees with feature importance calculation and non-linear split handling.",
                "type": "Ensemble"
            },
            {
                "id": "logistic_regression",
                "name": "Logistic Regression",
                "description": "Linear probabilistic classifier estimating log-odds of customer churn with balanced weights.",
                "type": "Linear Model"
            },
            {
                "id": "gradient_boosting",
                "name": "Gradient Boosting (GBM)",
                "description": "Sequential boosting model optimizing pseudo-residuals for high predictive accuracy.",
                "type": "Boosting"
            }
        ]
    }

@router.post("/models/train")
def train_model(req: TrainModelRequest):
    """
    Trains a selected machine learning model on the generated dataset and returns
    accuracy, precision, recall, F1-score, confusion matrix, and feature importances.
    """
    df = dataset_manager.get_dataset()
    if df is None:
        # Generate default dataset if not generated yet
        df = synth_engine.generate(n_records=1000, scenario="mixed_usage")
        dataset_manager.set_dataset(df, scenario="mixed_usage")

    try:
        evaluation = ml_service.train_and_evaluate(
            df=df,
            model_name=req.model_name,
            test_size=req.test_size,
            random_state=req.random_state
        )
        if "error" in evaluation:
            raise HTTPException(status_code=400, detail=evaluation["error"])
        return {
            "success": True,
            "evaluation": evaluation
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Model training failed: {str(e)}")
