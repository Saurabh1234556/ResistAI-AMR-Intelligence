"""Model-appropriate SHAP explainers for ResistAI AMR pipelines."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import shap
from sklearn.model_selection import StratifiedShuffleSplit
from sklearn.pipeline import Pipeline


def _stratified_subsample(
    X: pd.DataFrame,
    y: pd.Series | np.ndarray | None,
    *,
    max_samples: int,
    seed: int,
) -> pd.DataFrame:
    """Select a reproducible, stratified (when labels exist) subsample of rows."""
    if len(X) <= max_samples:
        return X
    if y is not None:
        y_arr = np.asarray(y, dtype=int)
        if len(np.unique(y_arr)) == 2 and np.min(np.bincount(y_arr)) >= 2:
            splitter = StratifiedShuffleSplit(n_splits=1, train_size=max_samples, random_state=seed)
            idx, _ = next(splitter.split(X, y_arr))
            return X.iloc[np.sort(idx)]
    rng = np.random.default_rng(seed)
    idx = np.sort(rng.choice(len(X), size=max_samples, replace=False))
    return X.iloc[idx]


def _extract_positive_class_shap(
    shap_vals: Any,
    expected_val: Any,
    n_samples: int,
    n_features: int,
) -> tuple[np.ndarray, float]:
    """Normalize SHAP output across binary classifier conventions to (n_samples, n_features)."""
    if isinstance(shap_vals, list):
        arr = np.asarray(shap_vals[1] if len(shap_vals) > 1 else shap_vals[0], dtype=float)
    else:
        arr = np.asarray(shap_vals, dtype=float)
        if arr.ndim == 3:
            arr = arr[:, :, 1] if arr.shape[2] > 1 else arr[:, :, 0]

    if arr.shape != (n_samples, n_features):
        raise ValueError(
            f"Unexpected SHAP array shape {arr.shape}; expected ({n_samples}, {n_features})."
        )
    if not np.all(np.isfinite(arr)):
        raise ValueError("SHAP output contains non-finite values (NaN/Inf).")

    if isinstance(expected_val, (list, tuple, np.ndarray)):
        ev_arr = np.asarray(expected_val, dtype=float).ravel()
        base_val = float(ev_arr[1] if len(ev_arr) > 1 else ev_arr[0])
    else:
        base_val = float(expected_val)

    return arr, base_val


def compute_shap_explanations(
    pipeline: Pipeline,
    model_name: str,
    X_background: pd.DataFrame,
    X_explain: pd.DataFrame,
    *,
    y_background: pd.Series | np.ndarray | None = None,
    y_explain: pd.Series | np.ndarray | None = None,
    max_background: int = 200,
    max_explain: int = 400,
    seed: int = 42,
) -> dict[str, Any]:
    """Compute model-appropriate SHAP values on the transformed feature matrix.

    Explains the fitted uncalibrated base ``Pipeline([('prep', ...), ('model', ...)])``
    without refitting preprocessing on test data.
    """
    if X_background.empty or X_explain.empty:
        raise ValueError("X_background and X_explain must both be non-empty.")
    if list(X_background.columns) != list(X_explain.columns):
        raise ValueError("Column mismatch between X_background and X_explain.")

    prep = pipeline.named_steps["prep"]
    clf = pipeline.named_steps["model"]
    feature_names = list(X_explain.columns)

    bg_df = _stratified_subsample(X_background, y_background, max_samples=max_background, seed=seed)
    exp_df = _stratified_subsample(X_explain, y_explain, max_samples=max_explain, seed=seed)

    X_bg_proc = np.asarray(prep.transform(bg_df), dtype=float)
    X_exp_proc = np.asarray(prep.transform(exp_df), dtype=float)

    if model_name in {"XGBoost", "RandomForest"}:
        explainer = shap.TreeExplainer(clf)
        raw_shap = explainer.shap_values(X_exp_proc)
        method = f"TreeExplainer ({model_name})"
        scale_unit = "log-odds (margin)" if model_name == "XGBoost" else "probability (class 1)"
        shap_matrix, base_value = _extract_positive_class_shap(
            raw_shap, explainer.expected_value, len(exp_df), len(feature_names)
        )
    elif model_name == "LogisticRegression":
        explainer = shap.LinearExplainer(clf, X_bg_proc)
        raw_shap = explainer.shap_values(X_exp_proc)
        method = "LinearExplainer (LogisticRegression)"
        scale_unit = "log-odds"
        shap_matrix, base_value = _extract_positive_class_shap(
            raw_shap, explainer.expected_value, len(exp_df), len(feature_names)
        )
    elif model_name == "SVM":
        # Exact Tree/Linear SHAP is unsupported for RBF SVM; use KernelExplainer on small subset.
        bg_small = _stratified_subsample(bg_df, None, max_samples=min(40, len(bg_df)), seed=seed)
        exp_small = _stratified_subsample(exp_df, None, max_samples=min(80, len(exp_df)), seed=seed)
        X_bg_s = np.asarray(prep.transform(bg_small), dtype=float)
        X_exp_s = np.asarray(prep.transform(exp_small), dtype=float)
        exp_df = exp_small
        X_exp_proc = X_exp_s
        explainer = shap.KernelExplainer(lambda z: clf.predict_proba(z)[:, 1], X_bg_s)
        raw_shap = explainer.shap_values(X_exp_s, nsamples=100, silent=True)
        method = "KernelExplainer (RBF SVM approximation, nsamples=100)"
        scale_unit = "probability (class 1)"
        shap_matrix, base_value = _extract_positive_class_shap(
            raw_shap, explainer.expected_value, len(exp_df), len(feature_names)
        )
    else:
        raise ValueError(f"Unsupported model_name '{model_name}' for SHAP explanation.")

    return {
        "shap_values": shap_matrix,
        "base_value": base_value,
        "feature_names": feature_names,
        "X_explain_raw": exp_df,
        "X_explain_proc": X_exp_proc,
        "background_n": int(len(bg_df)),
        "explain_n": int(len(exp_df)),
        "explainer_method": method,
        "scale_unit": scale_unit,
        "seed": seed,
    }
