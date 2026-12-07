"""Global feature importance, directionality, and category contribution summaries."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

from src.ml.explainability.biological_mapping import classify_feature_category


def _native_model_importance(pipeline: Pipeline, model_name: str, n_features: int) -> np.ndarray:
    clf = pipeline.named_steps["model"]
    if model_name == "LogisticRegression" and hasattr(clf, "coef_"):
        return np.abs(np.asarray(clf.coef_, dtype=float).ravel())
    if hasattr(clf, "feature_importances_"):
        return np.asarray(clf.feature_importances_, dtype=float).ravel()
    return np.full(n_features, np.nan, dtype=float)


def compute_global_importance(
    shap_result: dict[str, Any],
    pipeline: Pipeline,
    *,
    antibiotic: str,
    model_name: str,
    feature_block: str,
    validation_tier: str,
    top_n: int = 20,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute ranked global SHAP importance and top-N feature summary tables."""
    shap_vals = np.asarray(shap_result["shap_values"], dtype=float)
    X_raw = shap_result["X_explain_raw"]
    feature_names: list[str] = shap_result["feature_names"]

    mean_abs = np.mean(np.abs(shap_vals), axis=0)
    mean_signed = np.mean(shap_vals, axis=0)
    std_shap = np.std(shap_vals, axis=0)
    native_imp = _native_model_importance(pipeline, model_name, len(feature_names))

    # Direction when feature is present (>0) vs absent
    X_arr = X_raw.to_numpy(dtype=float)
    mean_shap_when_present = np.zeros(len(feature_names), dtype=float)
    prevalence_pct = np.zeros(len(feature_names), dtype=float)
    for j in range(len(feature_names)):
        present_mask = X_arr[:, j] > 0
        prevalence_pct[j] = float(np.mean(present_mask) * 100.0)
        if np.any(present_mask):
            mean_shap_when_present[j] = float(np.mean(shap_vals[present_mask, j]))

    rows: list[dict[str, Any]] = []
    for j, feat in enumerate(feature_names):
        prefix, category, raw_sym = classify_feature_category(feat)
        if mean_shap_when_present[j] > 1e-6:
            direction = "increases_predicted_resistance"
        elif mean_shap_when_present[j] < -1e-6:
            direction = "decreases_predicted_resistance"
        else:
            direction = "neutral_or_absent"

        rows.append(
            {
                "antibiotic": antibiotic,
                "validation_tier": validation_tier,
                "feature_block": feature_block,
                "model_name": model_name,
                "explainer_method": shap_result["explainer_method"],
                "feature_name": feat,
                "feature_prefix": prefix,
                "feature_category": category,
                "raw_symbol": raw_sym,
                "mean_abs_shap": round(float(mean_abs[j]), 6),
                "mean_signed_shap": round(float(mean_signed[j]), 6),
                "std_shap": round(float(std_shap[j]), 6),
                "mean_shap_when_present": round(float(mean_shap_when_present[j]), 6),
                "explain_prevalence_pct": round(float(prevalence_pct[j]), 2),
                "native_importance": round(float(native_imp[j]), 6) if np.isfinite(native_imp[j]) else np.nan,
                "contribution_direction": direction,
            }
        )

    full_df = pd.DataFrame(rows).sort_values(
        ["mean_abs_shap", "feature_name"], ascending=[False, True]
    ).reset_index(drop=True)
    full_df["rank"] = np.arange(1, len(full_df) + 1)

    total_abs = float(full_df["mean_abs_shap"].sum())
    full_df["shap_share_pct"] = (
        (full_df["mean_abs_shap"] / total_abs * 100.0).round(4) if total_abs > 0 else 0.0
    )

    top_df = full_df.head(top_n).copy()
    return full_df, top_df


def summarize_category_contributions(global_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate total and relative SHAP importance by genomic feature category."""
    if global_df.empty:
        return pd.DataFrame()
    grouped = (
        global_df.groupby(["antibiotic", "validation_tier", "feature_category"], as_index=False)
        .agg(
            n_features=("feature_name", "count"),
            total_mean_abs_shap=("mean_abs_shap", "sum"),
            total_shap_share_pct=("shap_share_pct", "sum"),
        )
        .sort_values(["antibiotic", "total_shap_share_pct"], ascending=[True, False])
    )
    grouped["total_mean_abs_shap"] = grouped["total_mean_abs_shap"].round(6)
    grouped["total_shap_share_pct"] = grouped["total_shap_share_pct"].round(2)
    return grouped
