"""Cross-fold SHAP feature-importance stability evaluation across BioProject-grouped folds."""

from __future__ import annotations

from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from src.ml.explainability.shap_explainer import compute_shap_explanations
from src.ml.splitting import create_reproducible_splits
from src.ml.trainers import train_with_grouped_cv_and_calibration


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    union = a | b
    return float(len(a & b) / len(union)) if union else 0.0


def compute_pairwise_stability_metrics(
    fold_importance_dfs: list[pd.DataFrame],
) -> dict[str, Any]:
    """Compute pairwise Top-10, Top-20 Jaccard overlaps and Spearman rank correlation."""
    if len(fold_importance_dfs) < 2:
        raise ValueError("At least 2 folds are required to compute stability metrics.")

    top10_sets: list[set[str]] = []
    top20_sets: list[set[str]] = []
    imp_vectors: list[pd.Series] = []

    for df in fold_importance_dfs:
        ordered = df.sort_values(["mean_abs_shap", "feature_name"], ascending=[False, True])
        top10_sets.append(set(ordered["feature_name"].head(10)))
        top20_sets.append(set(ordered["feature_name"].head(20)))
        imp_vectors.append(ordered.set_index("feature_name")["mean_abs_shap"])

    aligned = pd.concat(imp_vectors, axis=1)
    aligned.columns = [f"fold_{i}" for i in range(len(fold_importance_dfs))]

    j10: list[float] = []
    j20: list[float] = []
    rhos: list[float] = []
    for i, j in combinations(range(len(fold_importance_dfs)), 2):
        j10.append(_jaccard(top10_sets[i], top10_sets[j]))
        j20.append(_jaccard(top20_sets[i], top20_sets[j]))
        rho, _ = spearmanr(aligned.iloc[:, i], aligned.iloc[:, j])
        if np.isfinite(rho):
            rhos.append(float(rho))

    # Per-feature mean and SD across folds
    ranks = aligned.rank(ascending=False, method="min")
    per_feature = pd.DataFrame(
        {
            "feature_name": aligned.index,
            "mean_abs_shap_across_folds": aligned.mean(axis=1).round(6),
            "sd_abs_shap_across_folds": aligned.std(axis=1, ddof=1).round(6),
            "mean_rank_across_folds": ranks.mean(axis=1).round(2),
            "sd_rank_across_folds": ranks.std(axis=1, ddof=1).round(2),
        }
    ).sort_values("mean_abs_shap_across_folds", ascending=False).reset_index(drop=True)

    return {
        "n_folds": len(fold_importance_dfs),
        "n_pairs": len(j10),
        "top10_jaccard_mean": round(float(np.mean(j10)), 4),
        "top10_jaccard_min": round(float(np.min(j10)), 4),
        "top20_jaccard_mean": round(float(np.mean(j20)), 4),
        "top20_jaccard_min": round(float(np.min(j20)), 4),
        "spearman_rho_mean": round(float(np.mean(rhos)), 4) if rhos else np.nan,
        "spearman_rho_min": round(float(np.min(rhos)), 4) if rhos else np.nan,
        "per_feature_stability": per_feature,
    }


def evaluate_cross_fold_stability(
    X_block: pd.DataFrame,
    y: pd.Series,
    groups: pd.Series,
    *,
    antibiotic: str,
    validation_tier: str,
    feature_block: str,
    model_name: str,
    n_splits: int = 5,
    inner_splits: int = 3,
    max_background: int = 150,
    max_explain: int = 250,
    seed: int = 42,
) -> dict[str, Any]:
    """Retrain the selected pipeline across 5 BioProject-grouped outer folds and measure SHAP stability.

    Outer test sets are never used for hyperparameter tuning or model selection.
    """
    splits = create_reproducible_splits(X_block, y, groups=groups, n_splits=n_splits, seed=seed)
    fold_dfs: list[pd.DataFrame] = []

    for fold_idx, (tr_idx, te_idx) in enumerate(splits["folds"]):
        X_tr, y_tr, g_tr = X_block.iloc[tr_idx], y.iloc[tr_idx], groups.iloc[tr_idx]
        X_te, y_te = X_block.iloc[te_idx], y.iloc[te_idx]

        fit_res = train_with_grouped_cv_and_calibration(
            X_tr,
            y_tr,
            g_tr,
            X_test=None,
            model_name=model_name,
            inner_splits=inner_splits,
            seed=seed,
        )
        shap_res = compute_shap_explanations(
            fit_res["uncalibrated_model"],
            model_name,
            X_tr,
            X_te,
            y_background=y_tr,
            y_explain=y_te,
            max_background=max_background,
            max_explain=max_explain,
            seed=seed + fold_idx,
        )
        mean_abs = np.mean(np.abs(shap_res["shap_values"]), axis=0)
        fold_dfs.append(
            pd.DataFrame(
                {
                    "feature_name": shap_res["feature_names"],
                    "mean_abs_shap": mean_abs,
                }
            )
        )

    metrics = compute_pairwise_stability_metrics(fold_dfs)
    per_feat = metrics.pop("per_feature_stability")
    per_feat.insert(0, "antibiotic", antibiotic)
    per_feat.insert(1, "validation_tier", validation_tier)
    per_feat.insert(2, "feature_block", feature_block)
    per_feat.insert(3, "model_name", model_name)

    summary_row = {
        "antibiotic": antibiotic,
        "validation_tier": validation_tier,
        "feature_block": feature_block,
        "model_name": model_name,
        "grouping_controlled": bool(splits["grouping_controlled"]),
        **metrics,
    }
    return {
        "summary": summary_row,
        "per_feature_stability": per_feat,
    }
