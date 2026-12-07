"""Health check endpoint for ResistAI ML Inference API."""

from __future__ import annotations

from fastapi import APIRouter, Request

from src.api.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(request: Request) -> HealthResponse:
    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        return HealthResponse(
            status="degraded",
            registry_loaded=False,
            primary_models_count=0,
            exploratory_models_count=0,
            supported_primary_antibiotics=[],
            exploratory_antibiotics=[],
        )
    primary = engine.registry.list_antibiotics(include_exploratory=False)
    all_abx = engine.registry.list_antibiotics(include_exploratory=True)
    exploratory = [a for a in all_abx if a not in primary]
    return HealthResponse(
        status="ok",
        registry_loaded=True,
        primary_models_count=len(primary),
        exploratory_models_count=len(exploratory),
        supported_primary_antibiotics=primary,
        exploratory_antibiotics=exploratory,
    )
