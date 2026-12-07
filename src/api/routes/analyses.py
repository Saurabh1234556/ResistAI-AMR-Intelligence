"""Owner-isolated Analysis history and Report persistence routes for ResistAI."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.analytics.summary import compute_overview_metrics
from src.auth.dependencies import get_current_user, verify_project_owner
from src.data_loader import load_dataset_by_id
from src.db.config import get_database_settings
from src.db.models import AnalysisRecord, AuditEvent, Dataset, ReportRecord, User
from src.db.session import get_db

router = APIRouter(tags=["analyses"])


class AnalysisCreate(BaseModel):
    analysis_type: str = Field(..., pattern="^(cohort_overview|gene_diversity_summary)$")
    catalog_dataset_id: str | None = Field(default="ecoli_500_v2")
    dataset_id: str | None = None
    generate_report: bool = True


class AnalysisPublic(BaseModel):
    id: str
    project_id: str
    user_id: str
    analysis_type: str
    dataset_id: str | None
    status: str
    parameters_json: dict[str, Any]
    result_summary_json: dict[str, Any]
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None


class ReportPublic(BaseModel):
    id: str
    project_id: str
    analysis_id: str | None
    report_type: str
    sha256: str
    created_at: datetime


def _to_analysis_public(a: AnalysisRecord) -> AnalysisPublic:
    return AnalysisPublic(
        id=a.id,
        project_id=a.project_id,
        user_id=a.user_id,
        analysis_type=a.analysis_type,
        dataset_id=a.dataset_id,
        status=a.status,
        parameters_json=a.parameters_json or {},
        result_summary_json=a.result_summary_json or {},
        error_message=a.error_message,
        created_at=a.created_at,
        completed_at=a.completed_at,
    )


@router.post(
    "/projects/{project_id}/analyses",
    response_model=AnalysisPublic,
    status_code=status.HTTP_201_CREATED,
)
def run_and_record_analysis(
    project_id: str,
    payload: AnalysisCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisPublic:
    verify_project_owner(project_id, current_user, db)

    if payload.dataset_id is not None:
        ds = db.get(Dataset, payload.dataset_id)
        if ds is None or ds.project_id != project_id:
            raise HTTPException(status_code=404, detail="Referenced project dataset not found.")

    rec = AnalysisRecord(
        project_id=project_id,
        user_id=current_user.id,
        analysis_type=payload.analysis_type,
        dataset_id=payload.dataset_id,
        status="running",
        parameters_json={"catalog_dataset_id": payload.catalog_dataset_id},
        result_summary_json={},
    )
    db.add(rec)
    db.flush()

    try:
        cat_id = payload.catalog_dataset_id or "ecoli_500_v2"
        loaded = load_dataset_by_id(cat_id)
        if loaded.import_status != "loaded" or loaded.dataframe is None:
            raise ValueError(f"Catalog dataset '{cat_id}' could not be loaded.")
        metrics = compute_overview_metrics(loaded.dataframe)
        rec.result_summary_json = metrics
        rec.status = "completed"
        rec.completed_at = datetime.now(timezone.utc)

        if payload.generate_report:
            settings = get_database_settings()
            rep_dir = settings.upload_dir / project_id / "reports"
            rep_dir.mkdir(parents=True, exist_ok=True)
            rep_path = rep_dir / f"{rec.id}.json"
            rep_bytes = json.dumps(
                {"analysis_id": rec.id, "dataset": cat_id, "metrics": metrics}, indent=2
            ).encode("utf-8")
            rep_path.write_bytes(rep_bytes)
            db.add(
                ReportRecord(
                    project_id=project_id,
                    analysis_id=rec.id,
                    report_type="json_summary",
                    storage_path=str(rep_path),
                    sha256=hashlib.sha256(rep_bytes).hexdigest(),
                )
            )
    except Exception as exc:
        # Record failure safely without exposing internal filesystem paths or secrets
        rec.status = "failed"
        rec.error_message = f"{type(exc).__name__}: analysis execution failed."
        rec.completed_at = datetime.now(timezone.utc)

    db.add(
        AuditEvent(
            user_id=current_user.id,
            project_id=project_id,
            event_type=f"analysis_{rec.status}",
            resource_type="analysis",
            resource_id=rec.id,
        )
    )
    db.commit()
    db.refresh(rec)
    return _to_analysis_public(rec)


@router.get("/projects/{project_id}/analyses", response_model=list[AnalysisPublic])
def list_project_analyses(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AnalysisPublic]:
    verify_project_owner(project_id, current_user, db)
    stmt = (
        select(AnalysisRecord)
        .where(AnalysisRecord.project_id == project_id)
        .order_by(AnalysisRecord.created_at.desc())
    )
    return [_to_analysis_public(a) for a in db.scalars(stmt).all()]


@router.get("/analyses/{analysis_id}", response_model=AnalysisPublic)
def get_analysis(
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisPublic:
    rec = db.get(AnalysisRecord, analysis_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Analysis record not found.")
    verify_project_owner(rec.project_id, current_user, db)
    return _to_analysis_public(rec)


@router.get("/projects/{project_id}/reports", response_model=list[ReportPublic])
def list_project_reports(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReportPublic]:
    verify_project_owner(project_id, current_user, db)
    stmt = (
        select(ReportRecord)
        .where(ReportRecord.project_id == project_id)
        .order_by(ReportRecord.created_at.desc())
    )
    return [
        ReportPublic(
            id=r.id,
            project_id=r.project_id,
            analysis_id=r.analysis_id,
            report_type=r.report_type,
            sha256=r.sha256,
            created_at=r.created_at,
        )
        for r in db.scalars(stmt).all()
    ]
