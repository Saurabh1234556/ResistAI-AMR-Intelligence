"""Pytest suite for Phase 3.2.1: ML benchmark validation, group isolation, and leakage audit."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.ml.benchmark import select_outer_bioproject_split
from src.ml.trainers import train_with_grouped_cv_and_calibration
from src.ml.validation_audit import (
    audit_feature_and_label_leakage,
    select_best_by_inner_cv,
)


def test_test_metrics_cannot_influence_model_selection() -> None:
    rng = np.random.default_rng(123)
    n = 90
    X = pd.DataFrame(
        {
            "acq__g1": rng.integers(0, 2, size=n),
            "mut__m1": rng.integers(0, 2, size=n),
        },
        index=[f"ISO_{i}" for i in range(n)],
    )
    y = pd.Series(((X["acq__g1"] == 1) | (X["mut__m1"] == 1)).astype(int), index=X.index)
    groups = pd.Series([f"BP_{i // 9}" for i in range(n)], index=X.index)

    split = select_outer_bioproject_split(X, y, groups, n_splits=5, seed=42, min_test_bioprojects=2)
    X_tr, y_tr, g_tr = X.iloc[split["train_idx"]], y.iloc[split["train_idx"]], groups.iloc[split["train_idx"]]

    # Train without touching X_test at all
    res_none = train_with_grouped_cv_and_calibration(
        X_tr, y_tr, g_tr, X_test=None, model_name="LogisticRegression", inner_splits=3, seed=42
    )
    assert res_none["y_prob_uncal"] is None
    assert res_none["y_prob_cal"] is None

    # Train with X_test passed: inner CV score and params must be bit-for-bit identical
    X_te = X.iloc[split["test_idx"]]
    res_with_te = train_with_grouped_cv_and_calibration(
        X_tr, y_tr, g_tr, X_test=X_te, model_name="LogisticRegression", inner_splits=3, seed=42
    )
    assert res_none["inner_cv_pr_auc"] == res_with_te["inner_cv_pr_auc"]
    assert res_none["best_params"] == res_with_te["best_params"]

    # select_best_by_inner_cv must ignore any outer test score even if present
    cands = [
        {"feature_block": "E1", "model_name": "LogisticRegression", "inner_cv_pr_auc": 0.91, "pr_auc": 0.50},
        {"feature_block": "E3", "model_name": "XGBoost", "inner_cv_pr_auc": 0.85, "pr_auc": 0.99},
    ]
    winner = select_best_by_inner_cv(cands)
    assert winner["feature_block"] == "E1"
    assert winner["model_name"] == "LogisticRegression"


def test_multi_study_outer_split_and_small_group_fallback() -> None:
    rng = np.random.default_rng(42)
    n = 100
    X = pd.DataFrame({"acq__a": rng.integers(0, 2, size=n)}, index=[f"S_{i}" for i in range(n)])
    y = pd.Series(([1, 0] * (n // 2)), index=X.index)
    # 10 BioProjects
    groups = pd.Series([f"BP_{i // 10}" for i in range(n)], index=X.index)

    split = select_outer_bioproject_split(X, y, groups, n_splits=5, seed=42, min_test_bioprojects=2)
    assert split["test_bioprojects"] >= 2
    assert set(groups.iloc[split["train_idx"]]).isdisjoint(set(groups.iloc[split["test_idx"]]))

    # Small-group fallback when inner_splits > unique groups
    small_groups = pd.Series(["BP_A"] * 40 + ["BP_B"] * 40, index=X.index[:80])
    fit_res = train_with_grouped_cv_and_calibration(
        X.iloc[:80], y.iloc[:80], small_groups, X_test=None, model_name="LogisticRegression", inner_splits=5, seed=42
    )
    assert fit_res["grouping_controlled_inner_cv"] is False
    assert 0.0 <= fit_res["inner_cv_pr_auc"] <= 1.0


def test_leakage_audit_passes_on_ml_datasets() -> None:
    ml_dir = Path("data/processed/ml_datasets")
    if not (ml_dir / "genomic_features.csv.gz").is_file():
        pytest.skip("ML datasets not present.")
    df = audit_feature_and_label_leakage(ml_dir)
    assert not (df["status"] == "FAIL").any(), df.to_string(index=False)


def test_phase3_2_1_outputs_exist_and_valid() -> None:
    out_dir = Path("data/processed/ml_experiments/phase3_2_1")
    if not (out_dir / "revised_benchmark_results.tsv").is_file():
        pytest.skip("Phase 3.2.1 outputs not generated yet.")

    for fname in (
        "validation_audit.json",
        "selection_protocol.tsv",
        "group_split_audit.tsv",
        "leakage_audit.tsv",
        "revised_benchmark_results.tsv",
        "limitations.md",
    ):
        assert (out_dir / fname).is_file(), f"Missing Phase 3.2.1 file: {fname}"

    rev = pd.read_csv(out_dir / "revised_benchmark_results.tsv", sep="\t")
    assert len(rev) == 8
    assert (rev["selection_criterion"] == "inner_cv_pr_auc").all()
    assert (rev["test_bioprojects"] >= 2).all()
    assert (rev["multi_study_test"] == True).all()  # noqa: E712

    audit = json.loads((out_dir / "validation_audit.json").read_text(encoding="utf-8"))
    assert audit["audit_version"] == "3.2.1"
    assert audit["revised_primary_antibiotics"] == 7
