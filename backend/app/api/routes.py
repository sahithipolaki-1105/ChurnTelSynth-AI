"""
ChurnTelSynth AI - API Route Handlers
Exposes authenticated, user-isolated endpoints for generation, visualization statistics,
dataset history, preview, export, and ML evaluation.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from ..auth import get_current_user
from ..generator.gemini_shaper import interpret_chat_prompt, shape_telecom_rules
from ..generator.scenarios import SCENARIO_CONFIGS
from ..generator.telecom_synth import TelecomSynthEngine
from ..ml.model_trainer import ChurnModelService
from ..storage.dataset_manager import DatasetManager, get_dataset_manager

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
    dataset_id: Optional[int] = Field(default=None, description="Optional dataset ID owned by the authenticated user")


@router.get("/health")
def health_check():
    """Public health check endpoint."""
    return {
        "status": "healthy",
        "service": "ChurnTelSynth AI",
    }


@router.get("/scenarios")
def get_scenarios(current_user: Dict[str, Any] = Depends(get_current_user)):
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
                "contract_distribution": cfg["contract_distribution"],
            }
            for key, cfg in SCENARIO_CONFIGS.items()
        ]
    }


@router.post("/generate")
def generate_dataset(
    req: GenerateRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    mgr: DatasetManager = Depends(get_dataset_manager),
):
    """
    Generates synthetic telecom dataset for the authenticated user according to
    user parameters, scenarios, and optional Gemini rule shaping.
    """
    plan_dist = req.plan_distribution or req.plan_proportions
    contract_dist = req.contract_distribution or req.contract_proportions
    seed_val = req.seed if req.seed is not None else req.random_state

    user_overrides: Dict[str, Any] = {}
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

    scenario_info = SCENARIO_CONFIGS.get(req.scenario, {})
    if req.use_gemini:
        gemini_result = shape_telecom_rules(
            scenario=req.scenario,
            scenario_info=scenario_info,
            user_overrides=user_overrides,
        )
        if gemini_result["success"]:
            final_config = dict(gemini_result["rules"])
            gemini_info = {
                "gemini_requested": True,
                "gemini_used": True,
                "gemini_status": "applied",
                "gemini_message": gemini_result["message"],
                "gemini_model": gemini_result.get("model", "gemini-3.5-flash-lite"),
                "gemini_rules": gemini_result["rules"],
            }
        else:
            final_config = user_overrides
            gemini_info = {
                "gemini_requested": True,
                "gemini_used": False,
                "gemini_status": "fallback",
                "gemini_message": gemini_result["message"],
                "gemini_model": gemini_result.get("model", "gemini-3.5-flash-lite"),
                "gemini_rules": None,
            }
    else:
        final_config = user_overrides
        gemini_info = {
            "gemini_requested": False,
            "gemini_used": False,
            "gemini_status": "disabled",
            "gemini_message": "Preset scenario rules applied (Gemini disabled).",
            "gemini_model": None,
            "gemini_rules": None,
        }

    try:
        df = synth_engine.generate(
            n_records=req.n_records,
            scenario=req.scenario,
            custom_config=final_config,
            seed=seed_val,
        )
        metadata = mgr.save_dataset_for_user(
            user_id=current_user["id"],
            df=df,
            scenario=req.scenario,
            config=req.model_dump(),
            extra_meta=gemini_info,
        )
        summary = synth_engine.get_dataset_summary(df)

        return {
            "success": True,
            "message": f"Successfully generated {len(df)} synthetic telecom customer records.",
            "metadata": metadata,
            "summary": summary,
            "gemini": gemini_info,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")


@router.post("/generate/chat")
def generate_dataset_from_chat(
    req: ChatGenerateRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    mgr: DatasetManager = Depends(get_dataset_manager),
):
    """
    Interprets natural-language requirements using Gemini 3.5 Flash-Lite into
    structured telecom distributions and parameters, then synthesizes customer rows locally
    under the authenticated user's ownership.
    """
    clean_prompt = req.prompt.strip()
    if not clean_prompt:
        raise HTTPException(status_code=400, detail="Prompt cannot be empty.")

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
        "rationale": result.get("rationale", ""),
    }

    try:
        df = synth_engine.generate(
            n_records=rec_count,
            scenario=scenario,
            custom_config=rules,
            seed=seed_val,
        )

        metadata = mgr.save_dataset_for_user(
            user_id=current_user["id"],
            df=df,
            scenario=scenario,
            config={
                "prompt": clean_prompt,
                "record_count": rec_count,
                "interpreted_rules": rules,
            },
            extra_meta=gemini_info,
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
                "rationale": result.get("rationale", ""),
            },
            "gemini": gemini_info,
            "metadata": metadata,
            "summary": summary,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")


@router.get("/datasets")
@router.get("/dataset/history")
def list_user_datasets(
    limit: int = 50,
    current_user: Dict[str, Any] = Depends(get_current_user),
    mgr: DatasetManager = Depends(get_dataset_manager),
):
    """Returns dataset generation history strictly belonging to the authenticated user."""
    bounded_limit = max(1, min(200, limit))
    datasets = mgr.list_user_datasets(user_id=current_user["id"], limit=bounded_limit)
    return {
        "datasets": datasets,
        "total": len(datasets),
    }


@router.get("/dataset/summary")
def get_dataset_summary(
    dataset_id: Optional[int] = None,
    current_user: Dict[str, Any] = Depends(get_current_user),
    mgr: DatasetManager = Depends(get_dataset_manager),
):
    """Returns statistical KPI summary and breakdown for the authenticated user's dataset."""
    df, metadata = mgr.get_dataset_for_user(
        user_id=current_user["id"],
        dataset_id=dataset_id,
    )
    if df is None or metadata is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found for your account. Please generate a dataset first.",
        )

    summary = synth_engine.get_dataset_summary(df)
    return {
        "metadata": metadata,
        "summary": summary,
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
    sort_asc: bool = True,
    dataset_id: Optional[int] = None,
    current_user: Dict[str, Any] = Depends(get_current_user),
    mgr: DatasetManager = Depends(get_dataset_manager),
):
    """Returns paginated and filtered records for the authenticated user's dataset."""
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

    preview = mgr.get_preview_for_user(
        user_id=current_user["id"],
        dataset_id=dataset_id,
        page=page,
        page_size=page_size,
        search=search,
        churn_filter=churn_filter,
        plan_filter=plan_filter,
        contract_filter=contract_filter,
        sort_by=sort_by,
        sort_asc=sort_asc,
    )
    if preview is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found for your account. Please generate a dataset first.",
        )
    return preview


@router.get("/dataset/export/csv")
def export_csv(
    dataset_id: Optional[int] = None,
    current_user: Dict[str, Any] = Depends(get_current_user),
    mgr: DatasetManager = Depends(get_dataset_manager),
):
    """Streams the authenticated user's dataset as a downloadable CSV."""
    stream, record_count = mgr.export_csv_for_user(
        user_id=current_user["id"],
        dataset_id=dataset_id,
    )
    if stream is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found for your account. Please generate one first.",
        )

    filename = f"churn_synthetic_data_{record_count}_records.csv"
    return Response(
        content=stream.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Type": "text/csv; charset=utf-8",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/dataset/export/excel")
def export_excel(
    dataset_id: Optional[int] = None,
    current_user: Dict[str, Any] = Depends(get_current_user),
    mgr: DatasetManager = Depends(get_dataset_manager),
):
    """Streams the authenticated user's dataset as a downloadable Excel (.xlsx) file."""
    stream, record_count = mgr.export_excel_for_user(
        user_id=current_user["id"],
        dataset_id=dataset_id,
    )
    if stream is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found for your account. Please generate one first.",
        )

    filename = f"churn_synthetic_data_{record_count}_records.xlsx"
    return Response(
        content=stream.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/models/list")
def list_models(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Lists supported churn prediction models."""
    return {
        "models": [
            {
                "id": "random_forest",
                "name": "Random Forest Classifier",
                "description": "Ensemble of balanced decision trees with feature importance calculation and non-linear split handling.",
                "type": "Ensemble",
            },
            {
                "id": "logistic_regression",
                "name": "Logistic Regression",
                "description": "Linear probabilistic classifier estimating log-odds of customer churn with balanced weights.",
                "type": "Linear Model",
            },
            {
                "id": "gradient_boosting",
                "name": "Gradient Boosting (GBM)",
                "description": "Sequential boosting model optimizing pseudo-residuals for high predictive accuracy.",
                "type": "Boosting",
            },
        ]
    }


@router.post("/models/train")
def train_model(
    req: TrainModelRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    mgr: DatasetManager = Depends(get_dataset_manager),
):
    """
    Trains a selected machine learning model on the authenticated user's dataset and returns
    accuracy, precision, recall, F1-score, confusion matrix, and feature importances.
    """
    df, metadata = mgr.get_dataset_for_user(
        user_id=current_user["id"],
        dataset_id=req.dataset_id,
    )
    if df is None or metadata is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found for your account. Please generate a dataset first.",
        )

    try:
        evaluation = ml_service.train_and_evaluate(
            df=df,
            model_name=req.model_name,
            test_size=req.test_size,
            random_state=req.random_state,
        )
        if "error" in evaluation:
            raise HTTPException(status_code=400, detail=evaluation["error"])

        eval_id = mgr.save_model_evaluation_for_user(
            user_id=current_user["id"],
            dataset_id=metadata["dataset_id"],
            model_name=req.model_name,
            test_size=req.test_size,
            evaluation=evaluation,
        )
        evaluation["evaluation_id"] = eval_id
        evaluation["dataset_id"] = metadata["dataset_id"]

        return {
            "success": True,
            "evaluation": evaluation,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Model training failed: {str(e)}")


@router.get("/models/history")
def get_model_history(
    dataset_id: Optional[int] = None,
    limit: int = 20,
    current_user: Dict[str, Any] = Depends(get_current_user),
    mgr: DatasetManager = Depends(get_dataset_manager),
):
    """Returns ML model evaluation history strictly belonging to the authenticated user."""
    if dataset_id is not None:
        _, meta = mgr.get_dataset_for_user(
            user_id=current_user["id"],
            dataset_id=dataset_id,
        )
        if meta is None:
            raise HTTPException(
                status_code=404,
                detail="Dataset not found for your account.",
            )

    bounded_limit = max(1, min(100, limit))
    evaluations = mgr.list_model_evaluations_for_user(
        user_id=current_user["id"],
        dataset_id=dataset_id,
        limit=bounded_limit,
    )
    return {
        "evaluations": evaluations,
        "total": len(evaluations),
    }
