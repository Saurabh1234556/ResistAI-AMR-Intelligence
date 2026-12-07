"""FastAPI application factory for the ResistAI ML inference service."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api.routes.analytics import router as analytics_router
from src.api.routes.health import router as health_router
from src.api.routes.models import router as models_router
from src.api.routes.predictions import router as predictions_router
from src.api.routes.xai import router as xai_router
from src.ml.inference.inference_logger import get_inference_logger
from src.ml.inference.model_registry import DEFAULT_REGISTRY_PATH
from src.ml.inference.prediction_engine import AMRPredictionEngine


def create_app(
    engine: AMRPredictionEngine | None = None,
    *,
    registry_path: str | Path = DEFAULT_REGISTRY_PATH,
) -> FastAPI:
    """Create and configure the ResistAI FastAPI application."""
    app = FastAPI(
        title="ResistAI ML Inference API",
        description=(
            "Research and surveillance antimicrobial resistance prediction API powered by "
            "Phase 3.2.1 BioProject-validated models and Phase 3.3 SHAP explainability. "
            "Not a clinical diagnostic or susceptibility testing system."
        ),
        version="3.4.0",
    )
    logger = get_inference_logger("resistai.api")

    if engine is not None:
        app.state.engine = engine
    elif Path(registry_path).is_file():
        app.state.engine = AMRPredictionEngine(registry_path=registry_path)
    else:
        app.state.engine = None

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        # Log internally without exposing filesystem paths or internal tracebacks
        logger.error("Unhandled API exception: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal inference service error."},
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(models_router)
    app.include_router(predictions_router)
    app.include_router(xai_router)
    app.include_router(analytics_router)
    return app


app = create_app()
