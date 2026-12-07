"""Pydantic schemas and dataclasses for ResistAI ML inference."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ModelRegistryEntry(BaseModel):
    """Versioned metadata entry for a validated ResistAI AMR model."""

    antibiotic: str
    validation_tier: Literal["primary", "exploratory_only"]
    model_algorithm: str
    feature_block: str
    model_artifact_path: str
    background_artifact_path: str | None = None
    required_features: list[str]
    n_features: int
    preprocessing_config: dict[str, Any]
    training_dataset_version: str
    training_evaluation_metadata: dict[str, Any]
    calibration_status: str
    use_calibrated_probabilities: bool
    default_threshold: float = 0.5
    model_version: str
    artifact_sha256: str
    known_limitations: list[str]


class InputValidationReport(BaseModel):
    """Structured result of genomic input schema validation."""

    is_valid: bool
    input_format: Literal["engineered_matrix", "amrfinder_annotations"]
    n_samples: int
    n_matched_features: int
    n_required_features: int
    missing_features: list[str] = Field(default_factory=list)
    unexpected_features: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class FeatureContribution(BaseModel):
    """Single genomic feature attribution from Phase 3.3 SHAP explainer."""

    feature_name: str
    raw_symbol: str
    feature_category: str
    feature_value: float
    shap_value: float
    abs_shap_value: float
    direction: Literal["toward_resistant", "toward_susceptible", "neutral"]
    catalog_product_name: str = ""
    amr_class: str = ""
    attribution_note: str = "Model feature attribution (SHAP); not causal biological evidence."


class PredictionRecord(BaseModel):
    """Single-isolate AMR prediction output."""

    sample_id: str
    antibiotic: str
    validation_tier: Literal["primary", "exploratory_only"]
    predicted_resistance_probability: float = Field(..., ge=0.0, le=1.0)
    predicted_classification: Literal["Predicted Resistant (R)", "Predicted Susceptible (S)"]
    binary_prediction: int = Field(..., ge=0, le=1)
    model_version: str
    model_algorithm: str
    feature_block: str
    calibration_status: str
    threshold_used: float = Field(..., gt=0.0, lt=1.0)
    input_validation_status: Literal["valid", "valid_with_warnings"]
    non_clinical_disclaimer: str = (
        "Research/surveillance ML prediction only; not a clinical antimicrobial susceptibility test."
    )
    top_contributing_features: list[FeatureContribution] = Field(default_factory=list)


class BatchPredictionResponse(BaseModel):
    """Batch prediction response across one or more isolates."""

    antibiotic: str
    validation_tier: Literal["primary", "exploratory_only"]
    model_version: str
    feature_block: str
    calibration_status: str
    threshold_used: float
    validation_report: InputValidationReport
    predictions: list[PredictionRecord]
    warnings: list[str] = Field(default_factory=list)
