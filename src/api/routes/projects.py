"""Owner-isolated Project management API routes for ResistAI."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.auth.dependencies import get_current_user, verify_project_owner
from src.db.models import AuditEvent, Project, User
from src.db.session import get_db

router = APIRouter(prefix="/projects", tags=["projects"])


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: str = Field(default="", max_length=2000)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    status: str | None = Field(default=None, pattern="^(active|archived)$")


class ProjectPublic(BaseModel):
    id: str
    owner_id: str
    name: str
    description: str
    status: str
    created_at: datetime
    updated_at: datetime


def _to_public(p: Project) -> ProjectPublic:
    return ProjectPublic(
        id=p.id,
        owner_id=p.owner_id,
        name=p.name,
        description=p.description,
        status=p.status,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


@router.post("", response_model=ProjectPublic, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectPublic:
    proj = Project(
        owner_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        status="active",
    )
    db.add(proj)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="You already have a project with this name."
        ) from exc

    db.add(
        AuditEvent(
            user_id=current_user.id,
            project_id=proj.id,
            event_type="project_created",
            resource_type="project",
            resource_id=proj.id,
        )
    )
    db.commit()
    db.refresh(proj)
    return _to_public(proj)


@router.get("", response_model=list[ProjectPublic])
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProjectPublic]:
    stmt = (
        select(Project)
        .where(Project.owner_id == current_user.id)
        .order_by(Project.created_at.desc())
    )
    return [_to_public(p) for p in db.scalars(stmt).all()]


@router.get("/{project_id}", response_model=ProjectPublic)
def get_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectPublic:
    proj = verify_project_owner(project_id, current_user, db)
    return _to_public(proj)


@router.patch("/{project_id}", response_model=ProjectPublic)
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectPublic:
    proj = verify_project_owner(project_id, current_user, db)
    if payload.name is not None:
        proj.name = payload.name.strip()
    if payload.description is not None:
        proj.description = payload.description.strip()
    if payload.status is not None:
        proj.status = payload.status
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Project name already exists.") from exc

    db.add(
        AuditEvent(
            user_id=current_user.id,
            project_id=proj.id,
            event_type="project_updated",
            resource_type="project",
            resource_id=proj.id,
        )
    )
    db.commit()
    db.refresh(proj)
    return _to_public(proj)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    proj = verify_project_owner(project_id, current_user, db)
    db.delete(proj)
    db.commit()
