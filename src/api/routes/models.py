"""Model registry inspection endpoints for ResistAI ML Inference API."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from src.api.schemas import PublicModelDetail, PublicModelSummary

router = APIRouter(prefix="/models", tags=["models"])


def _to_public_summary(entry) -> PublicModelSummary:
    return PublicModelSummary(
        antibiotic=entry.antibiotic,
        validation_tier=entry.validation_tier,
        model_algorithm=entry.model_algorithm,
        feature_block=entry.feature_block,
        n_features=entry.n_features,
        preprocessing_config=entry.preprocessing_config,
        training_dataset_version=entry.training_dataset_version,
        training_evaluation_metadata=entry.training_evaluation_metadata,
        calibration_status=entry.calibration_status,
        use_calibrated_probabilities=entry.use_calibrated_probabilities,
        default_threshold=entry.default_threshold,
        model_version=entry.model_version,
        known_limitations=entry.known_limitations,
    )


def _require_engine(request: Request):
    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        raise HTTPException(status_code=503, detail="Inference engine is not initialized.")
    return engine


@router.get("", response_model=list[PublicModelSummary])
def list_models(request: Request, include_exploratory: bool = True) -> list[PublicModelSummary]:
    engine = _require_engine(request)
    return [
        _to_public_summary(e)
        for e in engine.registry.list_entries(include_exploratory=include_exploratory)
    ]


@router.get("/{antibiotic}", response_model=PublicModelDetail)
def get_model_detail(antibiotic: str, request: Request) -> PublicModelDetail:
    engine = _require_engine(request)
    try:
        entry = engine.registry.get_entry(antibiotic)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    summary = _to_public_summary(entry)
    return PublicModelDetail(**summary.model_dump(), required_features=entry.required_features)
