"""Local isolate-level SHAP explanations for representative resistant and susceptible cases."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

from src.ml.explainability.biological_mapping import classify_feature_category


def explain_representative_isolates(
    shap_result: dict[str, Any],
    uncalibrated_pipeline: Pipeline,
    calibrated_pipeline: Any,
    y_explain: pd.Series,
    *,
    antibiotic: str,
    validation_tier: str,
    model_name: str,
    feature_block: str,
    top_k_features: int = 8,
) -> pd.DataFrame:
    """Generate local SHAP explanations for representative TP, TN, and error isolates."""
    X_exp = shap_result["X_explain_raw"]
    shap_vals = np.asarray(shap_result["shap_values"], dtype=float)
    base_val = float(shap_result["base_value"])
    feature_names: list[str] = shap_result["feature_names"]

    y_true = y_explain.loc[X_exp.index].to_numpy(dtype=int)
    prob_uncal = uncalibrated_pipeline.predict_proba(X_exp)[:, 1]
    prob_cal = calibrated_pipeline.predict_proba(X_exp)[:, 1]
    y_pred = (prob_cal >= 0.5).astype(int)

    # Pick representative indices: highest-prob TP, lowest-prob TN, highest-confidence FN/FP if any
    selected: list[tuple[str, int]] = []
    tp_idx = np.where((y_true == 1) & (y_pred == 1))[0]
    tn_idx = np.where((y_true == 0) & (y_pred == 0))[0]
    fn_idx = np.where((y_true == 1) & (y_pred == 0))[0]
    fp_idx = np.where((y_true == 0) & (y_pred == 1))[0]

    if len(tp_idx) > 0:
        selected.append(("Representative_TP_Resistant", int(tp_idx[np.argmax(prob_cal[tp_idx])])))
    if len(tn_idx) > 0:
        selected.append(("Representative_TN_Susceptible", int(tn_idx[np.argmin(prob_cal[tn_idx])])))
    if len(fn_idx) > 0:
        selected.append(("Representative_FN_MissedResistant", int(fn_idx[np.argmin(prob_cal[fn_idx])])))
    if len(fp_idx) > 0:
        selected.append(("Representative_FP_FalseResistant", int(fp_idx[np.argmax(prob_cal[fp_idx])])))

    rows: list[dict[str, Any]] = []
    for case_type, pos in selected:
        iso_id = str(X_exp.index[pos])
        row_shap = shap_vals[pos]
        row_x = X_exp.iloc[pos].to_numpy(dtype=float)
        top_feat_idx = np.argsort(np.abs(row_shap))[::-1][:top_k_features]

        for rank_idx, j in enumerate(top_feat_idx, start=1):
            feat = feature_names[j]
            prefix, category, raw_sym = classify_feature_category(feat)
            sv = float(row_shap[j])
            rows.append(
                {
                    "antibiotic": antibiotic,
                    "validation_tier": validation_tier,
                    "feature_block": feature_block,
                    "model_name": model_name,
                    "case_type": case_type,
                    "isolate_id": iso_id,
                    "true_ast_label": int(y_true[pos]),
                    "pred_label": int(y_pred[pos]),
                    "prob_uncalibrated": round(float(prob_uncal[pos]), 4),
                    "prob_calibrated": round(float(prob_cal[pos]), 4),
                    "shap_base_value": round(base_val, 6),
                    "feature_rank": rank_idx,
                    "feature_name": feat,
                    "feature_category": category,
                    "raw_symbol": raw_sym,
                    "feature_value": float(row_x[j]),
                    "shap_value": round(sv, 6),
                    "abs_shap_value": round(abs(sv), 6),
                    "direction": "toward_resistant" if sv > 0 else ("toward_susceptible" if sv < 0 else "neutral"),
                }
            )
    return pd.DataFrame(rows)
