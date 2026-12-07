"""Pytest suite for Phase 3.2: ML benchmarking, group isolation, calibration, and artifacts."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.ml.benchmark import select_outer_bioproject_split
from src.ml.evaluation import compute_classification_metrics
from src.ml.model_registry import load_model_artifact, save_model_artifact
from src.ml.preprocessing import FEATURE_BLOCK_EXPERIMENTS, select_feature_block
from src.ml.trainers import train_with_grouped_cv_and_calibration


def test_feature_block_selection_and_no_metadata_leakage() -> None:
    X = pd.DataFrame(
        {
            "acq__sul2": [1, 0],
            "mut__gyrA_S83L": [0, 1],
            "int__acrF": [1, 1],
            "fam__sul2": [1, 0],
            "cls__SULFONAMIDE": [1, 0],
            "meta__country": ["USA", "UK"],
        },
        index=["S1", "S2"],
    )
    for exp_id, prefixes in FEATURE_BLOCK_EXPERIMENTS.items():
        sub = select_feature_block(X, exp_id)
        assert not sub.empty
        assert all(any(c.startswith(p) for p in prefixes) for c in sub.columns)
        assert "meta__country" not in sub.columns

    with pytest.raises(ValueError):
        select_feature_block(X, "E99")


def test_outer_bioproject_split_isolation_and_reproducibility() -> None:
    rng = np.random.default_rng(42)
    n = 60
    X = pd.DataFrame(
        {
            "acq__g1": rng.integers(0, 2, size=n),
            "mut__m1": rng.integers(0, 2, size=n),
        },
        index=[f"ISO_{i}" for i in range(n)],
    )
    y = pd.Series([1, 0] * (n // 2), index=X.index)
    groups = pd.Series([f"PRJ_{i // 6}" for i in range(n)], index=X.index)

    s1 = select_outer_bioproject_split(X, y, groups, n_splits=5, seed=42)
    s2 = select_outer_bioproject_split(X, y, groups, n_splits=5, seed=42)
    assert s1["test_ids"] == s2["test_ids"]
    assert set(s1["train_ids"]).isdisjoint(set(s1["test_ids"]))
    assert set(groups.iloc[s1["train_idx"]]).isdisjoint(set(groups.iloc[s1["test_idx"]]))


def test_training_only_preprocessing_calibration_and_serialization(tmp_path: Path) -> None:
    rng = np.random.default_rng(7)
    n = 80
    X = pd.DataFrame(
        {
            "acq__a1": rng.integers(0, 2, size=n),
            "acq__a2": rng.integers(0, 2, size=n),
            "mut__m1": rng.integers(0, 2, size=n),
        },
        index=[f"S{i}" for i in range(n)],
    )
    y = pd.Series(((X["acq__a1"] == 1) | (X["mut__m1"] == 1)).astype(int), index=X.index)
    groups = pd.Series([f"BP_{i // 8}" for i in range(n)], index=X.index)

    split = select_outer_bioproject_split(X, y, groups, n_splits=4, seed=42)
    X_tr, y_tr, g_tr = X.iloc[split["train_idx"]], y.iloc[split["train_idx"]], groups.iloc[split["train_idx"]]
    X_te, y_te = X.iloc[split["test_idx"]], y.iloc[split["test_idx"]]

    fit_res = train_with_grouped_cv_and_calibration(
        X_tr, y_tr, g_tr, X_te, model_name="LogisticRegression", inner_splits=3, seed=42
    )
    metrics = compute_classification_metrics(
        y_te.to_numpy(), fit_res["y_prob_uncal"], fit_res["y_prob_cal"]
    )
    assert 0.0 <= metrics["roc_auc"] <= 1.0
    assert 0.0 <= metrics["pr_auc"] <= 1.0
    assert 0.0 <= metrics["brier_calibrated"] <= 1.0
    assert metrics["tn"] + metrics["fp"] + metrics["fn"] + metrics["tp"] == len(y_te)

    mpath, _ = save_model_artifact(
        fit_res["calibrated_model"], {"model_name": "LogisticRegression"}, tmp_path, "lr_test"
    )
    loaded_model, loaded_meta = load_model_artifact(mpath)
    assert loaded_meta["model_name"] == "LogisticRegression"
    np.testing.assert_allclose(loaded_model.predict_proba(X_te)[:, 1], fit_res["y_prob_cal"])


def test_evaluation_handles_imbalanced_and_single_class() -> None:
    y_true = np.array([0, 0, 0, 0])
    probs = np.array([0.1, 0.2, 0.3, 0.4])
    m = compute_classification_metrics(y_true, probs)
    assert m["roc_auc"] is None
    assert m["pr_auc"] is None
    assert m["specificity"] == 1.0


def test_phase3_2_benchmark_outputs_exist_and_zero_leakage() -> None:
    exp_dir = Path("data/processed/ml_experiments")
    if not (exp_dir / "benchmark_results.tsv").is_file():
        pytest.skip("Benchmark outputs not generated yet.")

    for fname in (
        "experiment_manifest.json",
        "benchmark_results.tsv",
        "split_manifest.tsv",
        "class_distribution.tsv",
        "model_comparison.tsv",
        "feature_block_comparison.tsv",
    ):
        assert (exp_dir / fname).is_file(), f"Missing ML experiment file: {fname}"

    splits = pd.read_csv(exp_dir / "split_manifest.tsv", sep="\t")
    assert (splits["bioproject_overlap"] == 0).all()
    assert (splits["isolate_overlap"] == 0).all()
    primary_abx = {
        "ampicillin",
        "ciprofloxacin",
        "gentamicin",
        "trimethoprim-sulfamethoxazole",
        "tetracycline",
        "ceftriaxone",
        "amoxicillin-clavulanic acid",
    }
    assert primary_abx.issubset(set(splits["antibiotic"]))
    assert len(splits) == 8  # 7 primary + exploratory meropenem

    manifest = json.loads((exp_dir / "experiment_manifest.json").read_text(encoding="utf-8"))
    assert manifest["total_runs"] >= 28
