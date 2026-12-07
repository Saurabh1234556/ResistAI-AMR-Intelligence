"""Pydantic request and response schemas for the ResistAI FastAPI service."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from src.ml.inference.prediction_schema import (
    BatchPredictionResponse,
    PredictionRecord,
)


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str = "ResistAI ML Inference API"
    registry_loaded: bool
    primary_models_count: int
    exploratory_models_count: int
    supported_primary_antibiotics: list[str]
    exploratory_antibiotics: list[str]


class PublicModelSummary(BaseModel):
    """Public-safe model metadata (omits internal filesystem paths)."""

    antibiotic: str
    validation_tier: Literal["primary", "exploratory_only"]
    model_algorithm: str
    feature_block: str
    n_features: int
    preprocessing_config: dict[str, Any]
    training_dataset_version: str
    training_evaluation_metadata: dict[str, Any]
    calibration_status: str
    use_calibrated_probabilities: bool
    default_threshold: float
    model_version: str
    known_limitations: list[str]


class PublicModelDetail(PublicModelSummary):
    required_features: list[str]


class SinglePredictRequest(BaseModel):
    sample_id: str = Field(..., min_length=1, max_length=128)
    antibiotic: str = Field(..., min_length=1)
    features: dict[str, int | float]
    allow_missing_as_zero: bool = True
    threshold: float | None = Field(default=None, gt=0.0, lt=1.0)
    include_explanations: bool = True
    top_k_features: int = Field(default=8, ge=1, le=30)


class BatchPredictRequest(BaseModel):
    antibiotic: str = Field(..., min_length=1)
    input_format: Literal["engineered_matrix", "amrfinder_annotations"] = "engineered_matrix"
    records: list[dict[str, Any]] = Field(..., min_length=1, max_length=5000)
    allow_missing_as_zero: bool = False
    reject_unexpected: bool = False
    threshold: float | None = Field(default=None, gt=0.0, lt=1.0)
    include_explanations: bool = False
    top_k_features: int = Field(default=8, ge=1, le=30)


__all__ = [
    "BatchPredictRequest",
    "BatchPredictionResponse",
    "HealthResponse",
    "PredictionRecord",
    "PublicModelDetail",
    "PublicModelSummary",
    "SinglePredictRequest",
]
