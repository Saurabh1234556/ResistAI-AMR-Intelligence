"""Single, batch, and persistent prediction-history endpoints for ResistAI."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.api.schemas import (
    BatchPredictionResponse,
    BatchPredictRequest,
    PredictionRecord,
    SinglePredictRequest,
)
from src.auth.dependencies import (
    get_current_user,
    get_optional_current_user,
    verify_project_owner,
)
from src.db.models import AuditEvent, PredictionRecordDB, User
from src.db.session import get_db

router = APIRouter(tags=["predictions"])


class PersistedPredictionPublic(BaseModel):
    id: str
    project_id: str
    user_id: str
    antibiotic: str
    model_name: str
    model_version: str
    feature_block: str
    probability: float
    classification: str
    threshold: float
    input_type: str
    input_sha256: str
    feature_schema_version: str
    created_at: datetime


def _to_persisted_public(r: PredictionRecordDB) -> PersistedPredictionPublic:
    return PersistedPredictionPublic(
        id=r.id,
        project_id=r.project_id,
        user_id=r.user_id,
        antibiotic=r.antibiotic,
        model_name=r.model_name,
        model_version=r.model_version,
        feature_block=r.feature_block,
        probability=r.probability,
        classification=r.classification,
        threshold=r.threshold,
        input_type=r.input_type,
        input_sha256=r.input_sha256,
        feature_schema_version=r.feature_schema_version,
        created_at=r.created_at,
    )


def _require_engine(request: Request):
    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        raise HTTPException(status_code=503, detail="Inference engine is not initialized.")
    return engine


def _persist_predictions(
    db: Session,
    *,
    project_id: str,
    user: User,
    records: list[PredictionRecord],
    input_type: str,
    input_payload: object,
) -> None:
    input_sha = hashlib.sha256(
        json.dumps(input_payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    for rec in records:
        db_rec = PredictionRecordDB(
            project_id=project_id,
            user_id=user.id,
            antibiotic=rec.antibiotic,
            model_name=rec.model_algorithm,
            model_version=rec.model_version,
            feature_block=rec.feature_block,
            probability=rec.predicted_resistance_probability,
            classification=rec.predicted_classification,
            threshold=rec.threshold_used,
            input_type=input_type,
            input_sha256=input_sha,
            feature_schema_version="phase3_4_v1",
        )
        db.add(db_rec)
        db.flush()
        db.add(
            AuditEvent(
                user_id=user.id,
                project_id=project_id,
                event_type="prediction_recorded",
                resource_type="prediction",
                resource_id=db_rec.id,
            )
        )
    db.commit()


@router.post("/predict", response_model=PredictionRecord)
def predict_single(
    payload: SinglePredictRequest,
    request: Request,
    project_id: str | None = Query(default=None),
    current_user: User | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> PredictionRecord:
    engine = _require_engine(request)
    if project_id is not None:
        if current_user is None:
            raise HTTPException(status_code=401, detail="Authentication required to persist predictions to a project.")
        verify_project_owner(project_id, current_user, db)

    try:
        rec = engine.predict_single(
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

    if project_id is not None and current_user is not None:
        _persist_predictions(
            db,
            project_id=project_id,
            user=current_user,
            records=[rec],
            input_type="single_engineered",
            input_payload={"sample_id": payload.sample_id, "features": payload.features},
        )
    return rec


@router.post("/predict/batch", response_model=BatchPredictionResponse)
def predict_batch(
    payload: BatchPredictRequest,
    request: Request,
    project_id: str | None = Query(default=None),
    current_user: User | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> BatchPredictionResponse:
    engine = _require_engine(request)
    if project_id is not None:
        if current_user is None:
            raise HTTPException(status_code=401, detail="Authentication required to persist predictions to a project.")
        verify_project_owner(project_id, current_user, db)

    df = pd.DataFrame(payload.records)
    try:
        resp = engine.predict_batch(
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

    if project_id is not None and current_user is not None:
        _persist_predictions(
            db,
            project_id=project_id,
            user=current_user,
            records=resp.predictions,
            input_type=payload.input_format,
            input_payload=payload.records,
        )
    return resp


@router.get("/projects/{project_id}/predictions", response_model=list[PersistedPredictionPublic])
def list_project_predictions(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PersistedPredictionPublic]:
    verify_project_owner(project_id, current_user, db)
    stmt = (
        select(PredictionRecordDB)
        .where(PredictionRecordDB.project_id == project_id)
        .order_by(PredictionRecordDB.created_at.desc())
    )
    return [_to_persisted_public(r) for r in db.scalars(stmt).all()]


@router.get("/predictions/{prediction_id}", response_model=PersistedPredictionPublic)
def get_prediction(
    prediction_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PersistedPredictionPublic:
    rec = db.get(PredictionRecordDB, prediction_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Prediction record not found.")
    verify_project_owner(rec.project_id, current_user, db)
    return _to_persisted_public(rec)


@router.delete("/predictions/{prediction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_prediction(
    prediction_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    rec = db.get(PredictionRecordDB, prediction_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Prediction record not found.")
    verify_project_owner(rec.project_id, current_user, db)
    db.delete(rec)
    db.commit()
