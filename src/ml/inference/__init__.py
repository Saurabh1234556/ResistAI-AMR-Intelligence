"""Production ML inference package for ResistAI."""

from src.ml.inference.model_loader import LoadedModelBundle, load_verified_model_bundle
from src.ml.inference.model_registry import (
    DEFAULT_MODELS_DIR,
    DEFAULT_REGISTRY_PATH,
    ModelRegistry,
    build_and_package_phase3_4_models,
)
from src.ml.inference.prediction_engine import AMRPredictionEngine
from src.ml.inference.prediction_schema import (
    BatchPredictionResponse,
    FeatureContribution,
    InputValidationReport,
    ModelRegistryEntry,
    PredictionRecord,
)

__all__ = [
    "AMRPredictionEngine",
    "BatchPredictionResponse",
    "DEFAULT_MODELS_DIR",
    "DEFAULT_REGISTRY_PATH",
    "FeatureContribution",
    "InputValidationReport",
    "LoadedModelBundle",
    "ModelRegistry",
    "ModelRegistryEntry",
    "PredictionRecord",
    "build_and_package_phase3_4_models",
    "load_verified_model_bundle",
]
