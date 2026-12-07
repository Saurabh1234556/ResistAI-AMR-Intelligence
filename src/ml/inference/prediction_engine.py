"""Production-ready ML inference engine for ResistAI AMR prediction."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.ml.explainability.biological_mapping import (
    DEFAULT_CATALOG_PATH,
    classify_feature_category,
    load_reference_gene_catalog,
)
from src.ml.explainability.shap_explainer import compute_shap_explanations
from src.ml.inference.feature_transformer import (
    transform_amrfinder_annotations,
    transform_engineered_matrix,
)
from src.ml.inference.inference_logger import get_inference_logger, log_inference_event
from src.ml.inference.model_loader import LoadedModelBundle, load_verified_model_bundle
from src.ml.inference.model_registry import DEFAULT_REGISTRY_PATH, ModelRegistry
from src.ml.inference.prediction_schema import (
    BatchPredictionResponse,
    FeatureContribution,
    PredictionRecord,
)


class AMRPredictionEngine:
    """Reproducible, validated ML inference engine backed by Phase 3.2.1 models & Phase 3.3 XAI."""

    def __init__(
        self,
        registry: ModelRegistry | None = None,
        *,
        registry_path: str | Path = DEFAULT_REGISTRY_PATH,
        catalog_path: str | Path = DEFAULT_CATALOG_PATH,
        verify_checksums: bool = True,
    ) -> None:
        self.registry = registry if registry is not None else ModelRegistry.load(registry_path)
        self.verify_checksums = verify_checksums
        self._bundle_cache: dict[str, LoadedModelBundle] = {}
        self._catalog_lookup = load_reference_gene_catalog(catalog_path)
        self._logger = get_inference_logger()

    def get_bundle(self, antibiotic: str) -> LoadedModelBundle:
        """Load and cache the verified model bundle for an exact antibiotic."""
        entry = self.registry.get_entry(antibiotic)
        if entry.antibiotic not in self._bundle_cache:
            self._bundle_cache[entry.antibiotic] = load_verified_model_bundle(
                entry, verify_checksum=self.verify_checksums
            )
            log_inference_event(
                self._logger,
                "model_loaded",
                antibiotic=entry.antibiotic,
                model_version=entry.model_version,
                feature_block=entry.feature_block,
                model_algorithm=entry.model_algorithm,
            )
        return self._bundle_cache[entry.antibiotic]

    def _build_contributions(
        self,
        bundle: LoadedModelBundle,
        X_aligned: pd.DataFrame,
        row_idx: int,
        shap_matrix: np.ndarray,
        top_k: int,
    ) -> list[FeatureContribution]:
        row_shap = shap_matrix[row_idx]
        row_x = X_aligned.iloc[row_idx].to_numpy(dtype=float)
        feats = bundle.entry.required_features
        top_idx = np.argsort(np.abs(row_shap))[::-1][:top_k]

        contribs: list[FeatureContribution] = []
        for j in top_idx:
            feat = feats[j]
            prefix, category, raw_sym = classify_feature_category(feat)
            sv = float(row_shap[j])
            hit = self._catalog_lookup.get(raw_sym) or self._catalog_lookup.get(raw_sym.lower())
            if hit is None and prefix == "mut__" and "_" in raw_sym:
                gene_part = raw_sym.split("_", 1)[0]
                hit = self._catalog_lookup.get(gene_part) or self._catalog_lookup.get(gene_part.lower())

            contribs.append(
                FeatureContribution(
                    feature_name=feat,
                    raw_symbol=raw_sym,
                    feature_category=category,
                    feature_value=float(row_x[j]),
                    shap_value=round(sv, 6),
                    abs_shap_value=round(abs(sv), 6),
                    direction="toward_resistant" if sv > 0 else ("toward_susceptible" if sv < 0 else "neutral"),
                    catalog_product_name=hit["product_name"] if hit else "",
                    amr_class=hit["amr_class"] if hit else (raw_sym if prefix == "cls__" else ""),
                )
            )
        return contribs

    def predict_batch(
        self,
        antibiotic: str,
        input_df: pd.DataFrame,
        *,
        input_format: str = "engineered_matrix",
        allow_missing_as_zero: bool = False,
        reject_unexpected: bool = False,
        threshold: float | None = None,
        include_explanations: bool = False,
        top_k_features: int = 8,
    ) -> BatchPredictionResponse:
        """Validate genomic inputs, run deterministic inference, and optionally attach SHAP."""
        bundle = self.get_bundle(antibiotic)
        entry = bundle.entry

        eff_threshold = entry.default_threshold if threshold is None else float(threshold)
        if not (0.0 < eff_threshold < 1.0):
            raise ValueError(f"Classification threshold must be strictly between 0 and 1; got {eff_threshold}.")

        if input_format == "engineered_matrix":
            X_aligned, val_report = transform_engineered_matrix(
                input_df,
                entry.required_features,
                allow_missing_as_zero=allow_missing_as_zero,
                reject_unexpected=reject_unexpected,
            )
        elif input_format == "amrfinder_annotations":
            X_aligned, val_report = transform_amrfinder_annotations(
                input_df,
                entry.required_features,
                catalog_lookup=self._catalog_lookup,
            )
        else:
            raise ValueError(
                f"Unsupported input_format '{input_format}'. Expected 'engineered_matrix' or 'amrfinder_annotations'."
            )

        probs = np.asarray(bundle.active_predictor.predict_proba(X_aligned)[:, 1], dtype=float)
        probs = np.clip(probs, 0.0, 1.0)
        preds = (probs >= eff_threshold).astype(int)

        shap_matrix: np.ndarray | None = None
        if include_explanations:
            bg_df = (
                bundle.background_df
                if bundle.background_df is not None and not bundle.background_df.empty
                else pd.DataFrame(0, index=["bg_0"], columns=entry.required_features)
            )
            shap_res = compute_shap_explanations(
                bundle.uncalibrated_model,
                entry.model_algorithm,
                bg_df,
                X_aligned,
                max_background=len(bg_df),
                max_explain=len(X_aligned),
                seed=42,
            )
            shap_matrix = shap_res["shap_values"]

        val_status = "valid_with_warnings" if val_report.warnings else "valid"
        resp_warnings = list(val_report.warnings)
        if entry.validation_tier == "exploratory_only":
            resp_warnings.append(
                f"Model for '{entry.antibiotic}' is EXPLORATORY ONLY (1.62% resistant prevalence in training cohort)."
            )

        records: list[PredictionRecord] = []
        for idx, sid in enumerate(X_aligned.index):
            contribs = (
                self._build_contributions(bundle, X_aligned, idx, shap_matrix, top_k_features)
                if shap_matrix is not None
                else []
            )
            b_pred = int(preds[idx])
            records.append(
                PredictionRecord(
                    sample_id=str(sid),
                    antibiotic=entry.antibiotic,
                    validation_tier=entry.validation_tier,
                    predicted_resistance_probability=round(float(probs[idx]), 6),
                    predicted_classification=(
                        "Predicted Resistant (R)" if b_pred == 1 else "Predicted Susceptible (S)"
                    ),
                    binary_prediction=b_pred,
                    model_version=entry.model_version,
                    model_algorithm=entry.model_algorithm,
                    feature_block=entry.feature_block,
                    calibration_status=entry.calibration_status,
                    threshold_used=eff_threshold,
                    input_validation_status=val_status,
                    top_contributing_features=contribs,
                )
            )

        log_inference_event(
            self._logger,
            "batch_prediction_completed",
            antibiotic=entry.antibiotic,
            n_samples=len(records),
            threshold=eff_threshold,
            include_explanations=include_explanations,
        )

        return BatchPredictionResponse(
            antibiotic=entry.antibiotic,
            validation_tier=entry.validation_tier,
            model_version=entry.model_version,
            feature_block=entry.feature_block,
            calibration_status=entry.calibration_status,
            threshold_used=eff_threshold,
            validation_report=val_report,
            predictions=records,
            warnings=resp_warnings,
        )

    def predict_single(
        self,
        antibiotic: str,
        sample_id: str,
        features: dict[str, Any],
        *,
        allow_missing_as_zero: bool = True,
        threshold: float | None = None,
        include_explanations: bool = True,
        top_k_features: int = 8,
    ) -> PredictionRecord:
        """Predict resistance for a single isolate feature dictionary."""
        df = pd.DataFrame([features], index=[str(sample_id)])
        df.index.name = "sample_id"
        batch_res = self.predict_batch(
            antibiotic,
            df,
            input_format="engineered_matrix",
            allow_missing_as_zero=allow_missing_as_zero,
            threshold=threshold,
            include_explanations=include_explanations,
            top_k_features=top_k_features,
        )
        return batch_res.predictions[0]
