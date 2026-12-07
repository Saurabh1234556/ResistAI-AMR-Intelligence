"""Pytest suite for Phase 3.3: Explainable AI, SHAP, biological mapping, and stability."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.ml.explainability.biological_mapping import (
    annotate_features_with_catalog,
    classify_feature_category,
    load_reference_gene_catalog,
)
from src.ml.explainability.feature_importance import compute_global_importance
from src.ml.explainability.local_explanations import explain_representative_isolates
from src.ml.explainability.shap_explainer import compute_shap_explanations
from src.ml.explainability.stability import compute_pairwise_stability_metrics
from src.ml.trainers import train_with_grouped_cv_and_calibration


def _synthetic_amr_data(n: int = 80, seed: int = 42):
    rng = np.random.default_rng(seed)
    X = pd.DataFrame(
        {
            "acq__blaTEM-1": rng.integers(0, 2, size=n),
            "mut__gyrA_S83L": rng.integers(0, 2, size=n),
            "int__acrF": np.ones(n, dtype=int),
            "fam__blaTEM": rng.integers(0, 2, size=n),
            "cls__BETA-LACTAM": rng.integers(0, 2, size=n),
        },
        index=[f"ISO_{i}" for i in range(n)],
    )
    y = pd.Series(((X["acq__blaTEM-1"] == 1) | (X["mut__gyrA_S83L"] == 1)).astype(int), index=X.index)
    groups = pd.Series([f"PRJ_{i // 8}" for i in range(n)], index=X.index)
    return X, y, groups


def test_biological_category_mapping_and_missing_catalog() -> None:
    assert classify_feature_category("acq__blaTEM-1") == ("acq__", "Acquired AMR gene", "blaTEM-1")
    assert classify_feature_category("mut__gyrA_S83L") == ("mut__", "Point mutation", "gyrA_S83L")
    assert classify_feature_category("int__acrF") == ("int__", "Intrinsic determinant", "acrF")
    assert classify_feature_category("fam__blaTEM") == ("fam__", "Gene family", "blaTEM")
    assert classify_feature_category("cls__BETA-LACTAM") == ("cls__", "Drug class", "BETA-LACTAM")

    # Missing catalog path must return empty dict gracefully
    empty_lookup = load_reference_gene_catalog(Path("/nonexistent/ReferenceGeneCatalog.txt"))
    assert empty_lookup == {}

    ann = annotate_features_with_catalog(["acq__blaTEM-1", "mut__gyrA_S83L"], empty_lookup)
    assert len(ann) == 2
    assert (ann["catalog_matched"] == False).all()  # noqa: E712


@pytest.mark.parametrize("model_name", ["LogisticRegression", "RandomForest", "XGBoost", "SVM"])
def test_shap_dimensions_finite_local_and_reproducibility(model_name: str) -> None:
    X, y, groups = _synthetic_amr_data(n=80, seed=42)
    X_tr, y_tr, g_tr = X.iloc[:60], y.iloc[:60], groups.iloc[:60]
    X_te, y_te = X.iloc[60:], y.iloc[60:]

    fit_res = train_with_grouped_cv_and_calibration(
        X_tr, y_tr, g_tr, X_test=None, model_name=model_name, inner_splits=3, seed=42
    )
    s1 = compute_shap_explanations(
        fit_res["uncalibrated_model"], model_name, X_tr, X_te, y_background=y_tr, y_explain=y_te, seed=42
    )
    s2 = compute_shap_explanations(
        fit_res["uncalibrated_model"], model_name, X_tr, X_te, y_background=y_tr, y_explain=y_te, seed=42
    )

    assert s1["shap_values"].shape == (len(X_te), X_te.shape[1])
    assert np.all(np.isfinite(s1["shap_values"]))
    np.testing.assert_allclose(s1["shap_values"], s2["shap_values"], atol=1e-6)

    full_df, top_df = compute_global_importance(
        s1,
        fit_res["uncalibrated_model"],
        antibiotic="ampicillin",
        model_name=model_name,
        feature_block="E4",
        validation_tier="primary",
        top_n=3,
    )
    assert len(full_df) == X_te.shape[1]
    assert len(top_df) == 3
    assert full_df["rank"].tolist() == list(range(1, X_te.shape[1] + 1))

    local_df = explain_representative_isolates(
        s1,
        fit_res["uncalibrated_model"],
        fit_res["calibrated_model"],
        y_te,
        antibiotic="ampicillin",
        validation_tier="primary",
        model_name=model_name,
        feature_block="E4",
        top_k_features=3,
    )
    assert not local_df.empty
    assert (local_df["feature_rank"] <= 3).all()


def test_stability_calculation_metrics() -> None:
    feats = [f"acq__g{i}" for i in range(15)]
    f1 = pd.DataFrame({"feature_name": feats, "mean_abs_shap": np.linspace(1.0, 0.1, 15)})
    f2 = pd.DataFrame({"feature_name": feats, "mean_abs_shap": np.linspace(1.0, 0.1, 15)})
    res = compute_pairwise_stability_metrics([f1, f2])
    assert res["top10_jaccard_mean"] == 1.0
    assert res["top20_jaccard_mean"] == 1.0
    assert res["spearman_rho_mean"] == 1.0


def test_phase3_3_xai_outputs_exist_and_valid() -> None:
    out_dir = Path("data/processed/ml_experiments/phase3_3_xai")
    if not (out_dir / "xai_manifest.json").is_file():
        pytest.skip("Phase 3.3 XAI outputs not generated yet.")

    for fname in (
        "xai_manifest.json",
        "xai_validation_report.json",
        "global_feature_importance.tsv",
        "shap_values_summary.tsv",
        "local_explanations.tsv",
        "fold_stability.tsv",
        "biological_feature_annotations.tsv",
    ):
        assert (out_dir / fname).is_file(), f"Missing Phase 3.3 file: {fname}"

    val = json.loads((out_dir / "xai_validation_report.json").read_text(encoding="utf-8"))
    assert val["no_phenotype_leakage"] is True
    assert val["preprocessing_fitted_on_train_only"] is True
    assert val["primary_antibiotics_count"] == 7

    stab = pd.read_csv(out_dir / "fold_stability.tsv", sep="\t")
    assert len(stab) == 8
    assert (stab["grouping_controlled"] == True).all()  # noqa: E712
