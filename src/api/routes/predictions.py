"""Single and batch AMR prediction endpoints for ResistAI ML Inference API."""

from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, HTTPException, Request

from src.api.schemas import (
    BatchPredictionResponse,
    BatchPredictRequest,
    PredictionRecord,
    SinglePredictRequest,
)

router = APIRouter(prefix="/predict", tags=["predictions"])


def _require_engine(request: Request):
    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        raise HTTPException(status_code=503, detail="Inference engine is not initialized.")
    return engine


@router.post("", response_model=PredictionRecord)
def predict_single(payload: SinglePredictRequest, request: Request) -> PredictionRecord:
    engine = _require_engine(request)
    try:
        return engine.predict_single(
            payload.antibiotic,
            payload.sample_id,
            payload.features,
            allow_missing_as_zero=payload.allow_missing_as_zero,
            threshold=payload.threshold,
            include_explanations=payload.include_explanations,
            top_k_features=payload.top_k_features,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/batch", response_model=BatchPredictionResponse)
def predict_batch(payload: BatchPredictRequest, request: Request) -> BatchPredictionResponse:
    engine = _require_engine(request)
    df = pd.DataFrame(payload.records)
    try:
        return engine.predict_batch(
            payload.antibiotic,
            df,
            input_format=payload.input_format,
            allow_missing_as_zero=payload.allow_missing_as_zero,
            reject_unexpected=payload.reject_unexpected,
            threshold=payload.threshold,
            include_explanations=payload.include_explanations,
            top_k_features=payload.top_k_features,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
