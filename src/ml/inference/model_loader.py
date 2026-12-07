"""Trusted local model artifact loader with SHA-256 and metadata verification."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from src.ml.inference.model_registry import compute_file_sha256
from src.ml.inference.prediction_schema import ModelRegistryEntry


class LoadedModelBundle:
    """Verified model bundle containing inference pipeline, SHAP base pipeline, and background."""

    def __init__(
        self,
        entry: ModelRegistryEntry,
        uncalibrated_model: Any,
        calibrated_model: Any,
        background_df: pd.DataFrame | None = None,
    ) -> None:
        self.entry = entry
        self.uncalibrated_model = uncalibrated_model
        self.calibrated_model = calibrated_model
        self.background_df = background_df

    @property
    def active_predictor(self) -> Any:
        """Return calibrated or uncalibrated estimator per validated Phase 3.2.1 policy."""
        return (
            self.calibrated_model
            if self.entry.use_calibrated_probabilities
            else self.uncalibrated_model
        )


def load_verified_model_bundle(
    entry: ModelRegistryEntry,
    *,
    verify_checksum: bool = True,
) -> LoadedModelBundle:
    """Load a local model bundle after verifying checksum and embedded metadata."""
    artifact_path = Path(entry.model_artifact_path)
    if not artifact_path.is_file():
        raise FileNotFoundError(f"Model artifact missing for '{entry.antibiotic}': {artifact_path}")

    if verify_checksum and entry.artifact_sha256:
        actual_sha = compute_file_sha256(artifact_path)
        if actual_sha != entry.artifact_sha256:
            raise ValueError(
                f"Checksum mismatch for '{entry.antibiotic}' model artifact; refusing to load untrusted file."
            )

    bundle = joblib.load(artifact_path)
    if not isinstance(bundle, dict) or "metadata" not in bundle:
        raise ValueError(f"Invalid model bundle format for '{entry.antibiotic}'.")

    meta = bundle["metadata"]
    if meta.get("antibiotic") != entry.antibiotic:
        raise ValueError(
            f"Metadata antibiotic mismatch: expected '{entry.antibiotic}', got '{meta.get('antibiotic')}'."
        )
    if meta.get("feature_block") != entry.feature_block:
        raise ValueError(
            f"Metadata feature_block mismatch for '{entry.antibiotic}'."
        )
    if meta.get("model_algorithm") != entry.model_algorithm:
        raise ValueError(
            f"Metadata model_algorithm mismatch for '{entry.antibiotic}'."
        )
    if meta.get("required_features") != entry.required_features:
        raise ValueError(
            f"Metadata required_features mismatch for '{entry.antibiotic}'."
        )

    bg_df = None
    if entry.background_artifact_path:
        bg_path = Path(entry.background_artifact_path)
        if bg_path.is_file():
            bg_df = pd.read_csv(bg_path, index_col=0)
            bg_df = bg_df.reindex(columns=entry.required_features, fill_value=0)

    return LoadedModelBundle(
        entry=entry,
        uncalibrated_model=bundle["uncalibrated_model"],
        calibrated_model=bundle["calibrated_model"],
        background_df=bg_df,
    )
