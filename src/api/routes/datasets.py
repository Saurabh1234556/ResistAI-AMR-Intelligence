"""Owner-isolated Dataset registry API routes with controlled file upload storage."""

from __future__ import annotations

import hashlib
import io
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.auth.dependencies import get_current_user, verify_project_owner
from src.db.config import get_database_settings
from src.db.models import AuditEvent, Dataset, User
from src.db.session import get_db

router = APIRouter(tags=["datasets"])

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_ALLOWED_EXTS = {".csv", ".tsv"}


class DatasetPublic(BaseModel):
    id: str
    project_id: str
    name: str
    source: str
    file_format: str
    file_size: int
    sha256: str
    raw_file_retained: bool
    validation_status: str
    metadata_json: dict[str, Any]
    created_at: datetime


def _to_public(ds: Dataset) -> DatasetPublic:
    return DatasetPublic(
        id=ds.id,
        project_id=ds.project_id,
        name=ds.name,
        source=ds.source,
        file_format=ds.file_format,
        file_size=ds.file_size,
        sha256=ds.sha256,
        raw_file_retained=bool(ds.storage_path),
        validation_status=ds.validation_status,
        metadata_json=ds.metadata_json or {},
        created_at=ds.created_at,
    )


def _sanitize_filename(filename: str) -> tuple[str, str]:
    base = Path(filename or "dataset.csv").name
    ext = Path(base).suffix.lower()
    if ext not in _ALLOWED_EXTS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file extension '{ext}'. Allowed: {sorted(_ALLOWED_EXTS)}.",
        )
    safe = _SAFE_NAME_RE.sub("_", base).strip("._") or f"dataset{ext}"
    return safe, ext.lstrip(".")


@router.post(
    "/projects/{project_id}/datasets",
    response_model=DatasetPublic,
    status_code=status.HTTP_201_CREATED,
)
async def upload_project_dataset(
    project_id: str,
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    source: str = Form(default="user_upload"),
    retain_raw_file: bool = Form(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DatasetPublic:
    verify_project_owner(project_id, current_user, db)
    settings = get_database_settings()
    safe_name, fmt = _sanitize_filename(file.filename or "dataset.csv")

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum upload limit ({settings.max_upload_bytes} bytes).",
        )

    # Content validation
    sep = "\t" if fmt == "tsv" else ","
    try:
        df = pd.read_csv(io.BytesIO(raw_bytes), sep=sep)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid {fmt.upper()} content.") from exc

    if df.empty or df.shape[1] < 2:
        raise HTTPException(status_code=400, detail="Dataset must contain at least 1 row and 2 columns.")

    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    storage_path: str | None = None
    if retain_raw_file:
        proj_dir = settings.upload_dir / project_id
        proj_dir.mkdir(parents=True, exist_ok=True)
        dest = proj_dir / f"{sha256[:12]}_{safe_name}"
        dest.write_bytes(raw_bytes)
        storage_path = str(dest)

    ds = Dataset(
        project_id=project_id,
        name=(name.strip() if name and name.strip() else safe_name),
        source=source.strip() or "user_upload",
        file_format=fmt,
        file_size=len(raw_bytes),
        sha256=sha256,
        storage_path=storage_path,
        validation_status="validated",
        metadata_json={
            "n_rows": int(len(df)),
            "n_columns": int(df.shape[1]),
            "columns_preview": [str(c) for c in df.columns[:20]],
            "raw_file_retained": retain_raw_file,
        },
    )
    db.add(ds)
    db.flush()
    db.add(
        AuditEvent(
            user_id=current_user.id,
            project_id=project_id,
            event_type="dataset_registered",
            resource_type="dataset",
            resource_id=ds.id,
        )
    )
    db.commit()
    db.refresh(ds)
    return _to_public(ds)


@router.get("/projects/{project_id}/datasets", response_model=list[DatasetPublic])
def list_project_datasets(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DatasetPublic]:
    verify_project_owner(project_id, current_user, db)
    stmt = (
        select(Dataset)
        .where(Dataset.project_id == project_id)
        .order_by(Dataset.created_at.desc())
    )
    return [_to_public(d) for d in db.scalars(stmt).all()]


@router.get("/datasets/{dataset_id}", response_model=DatasetPublic)
def get_dataset(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DatasetPublic:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    verify_project_owner(ds.project_id, current_user, db)
    return _to_public(ds)


@router.delete("/datasets/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    verify_project_owner(ds.project_id, current_user, db)

    if ds.storage_path:
        settings = get_database_settings()
        p = Path(ds.storage_path).resolve()
        upload_root = settings.upload_dir.resolve()
        if upload_root in p.parents and p.is_file():
            p.unlink()

    db.delete(ds)
    db.commit()
