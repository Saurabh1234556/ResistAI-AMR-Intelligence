"""Streamlit ML Resistance Inference page powered by ResistAI AMRPredictionEngine."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.ml.inference.model_registry import DEFAULT_REGISTRY_PATH
from src.ml.inference.prediction_engine import AMRPredictionEngine


@st.cache_resource(show_spinner=False)
def _get_inference_engine() -> AMRPredictionEngine:
    return AMRPredictionEngine(registry_path=DEFAULT_REGISTRY_PATH)


def render_ml_inference() -> None:
    """Render the ML Resistance Inference UI without modifying existing analytics pages."""
    st.header("ML Resistance Inference")
    st.warning(
        "**Research & Surveillance Use Only**: Predicted probabilities and classifications are "
        "statistical model outputs from public NCBI surveillance genomes. They are **not** clinical "
        "antimicrobial susceptibility testing (AST) results and must not guide patient treatment."
    )

    if not DEFAULT_REGISTRY_PATH.is_file():
        st.error(
            "Inference model registry (`data/processed/ml_experiments/phase3_4_models/registry.json`) "
            "has not been packaged yet."
        )
        return

    engine = _get_inference_engine()
    primary_abx = engine.registry.list_antibiotics(include_exploratory=False)
    all_abx = engine.registry.list_antibiotics(include_exploratory=True)

    col1, col2 = st.columns([2, 1])
    with col1:
        selected_abx = st.multiselect(
            "Select Target Antibiotics",
            options=all_abx,
            default=primary_abx[:3] if len(primary_abx) >= 3 else primary_abx,
            help="Meropenem is marked exploratory_only due to severe class imbalance (1.62% resistant).",
        )
    with col2:
        input_format = st.selectbox(
            "Input Format",
            options=["engineered_matrix", "amrfinder_annotations"],
            format_func=lambda x: (
                "Engineered Genomic Feature Matrix (CSV/TSV)"
                if x == "engineered_matrix"
                else "AMRFinderPlus Annotation Table (CSV/TSV)"
            ),
        )

    col3, col4, col5 = st.columns(3)
    with col3:
        threshold = st.slider("Classification Threshold", min_value=0.05, max_value=0.95, value=0.50, step=0.05)
    with col4:
        allow_missing = st.checkbox("Zero-fill missing schema features", value=True)
    with col5:
        include_shap = st.checkbox("Compute SHAP explanations (slower for large batches)", value=False)

    uploaded = st.file_uploader(
        "Upload Genomic Feature Matrix or AMRFinderPlus Table (CSV or TSV)",
        type=["csv", "tsv"],
    )

    if uploaded is None:
        st.info("Upload a CSV/TSV file with a `sample_id` column and binary genomic features (or AMRFinderPlus rows) to run inference.")
        return

    sep = "\t" if uploaded.name.lower().endswith(".tsv") else ","
    try:
        input_df = pd.read_csv(uploaded, sep=sep)
    except Exception as exc:
        st.error(f"Failed to parse uploaded file: {exc}")
        return

    st.caption(f"Loaded `{uploaded.name}`: {len(input_df)} rows × {input_df.shape[1]} columns.")

    if not selected_abx:
        st.warning("Select at least one antibiotic to run inference.")
        return

    if st.button("Run ML Inference", type="primary"):
        all_rows = []
        expl_rows = []

        for abx in selected_abx:
            try:
                resp = engine.predict_batch(
                    abx,
                    input_df,
                    input_format=input_format,
                    allow_missing_as_zero=allow_missing,
                    threshold=threshold,
                    include_explanations=include_shap,
                )
            except Exception as exc:
                st.error(f"**{abx}** validation/inference error: {exc}")
                continue

            if resp.warnings:
                for w in resp.warnings:
                    st.warning(f"**{abx}**: {w}")

            for rec in resp.predictions:
                all_rows.append(
                    {
                        "sample_id": rec.sample_id,
                        "antibiotic": rec.antibiotic,
                        "validation_tier": rec.validation_tier,
                        "predicted_probability": rec.predicted_resistance_probability,
                        "classification": rec.predicted_classification,
                        "model_algorithm": rec.model_algorithm,
                        "feature_block": rec.feature_block,
                        "calibration_status": rec.calibration_status,
                        "threshold_used": rec.threshold_used,
                        "model_version": rec.model_version,
                    }
                )
                for feat in rec.top_contributing_features:
                    expl_rows.append(
                        {
                            "sample_id": rec.sample_id,
                            "antibiotic": rec.antibiotic,
                            "feature_name": feat.feature_name,
                            "category": feat.feature_category,
                            "value": feat.feature_value,
                            "shap_value": feat.shap_value,
                            "direction": feat.direction,
                            "catalog_product": feat.catalog_product_name,
                        }
                    )

        if all_rows:
            res_df = pd.DataFrame(all_rows)
            st.subheader("Prediction Results")
            st.dataframe(res_df, use_container_width=True)
            st.download_button(
                "Download Predictions (CSV)",
                data=res_df.to_csv(index=False).encode("utf-8"),
                file_name="resistai_ml_predictions.csv",
                mime="text/csv",
            )

        if expl_rows:
            st.subheader("SHAP Feature Attributions (Model Attribution Only, Not Causal)")
            st.dataframe(pd.DataFrame(expl_rows), use_container_width=True)
