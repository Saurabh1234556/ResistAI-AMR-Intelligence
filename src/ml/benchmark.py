"""Reproducible BioProject-grouped ML benchmarking engine for ResistAI."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.ml.config import MLDataConfig
from src.ml.evaluation import compute_classification_metrics, save_diagnostic_plots
from src.ml.experiment_tracker import ExperimentTracker
from src.ml.model_registry import save_model_artifact
from src.ml.preprocessing import EXPERIMENT_DESCRIPTIONS, select_feature_block
from src.ml.splitting import create_reproducible_splits, detect_split_leakage
from src.ml.trainers import MODEL_NAMES, train_with_grouped_cv_and_calibration


def select_outer_bioproject_split(
    X: pd.DataFrame,
    y: pd.Series,
    groups: pd.Series,
    *,
    n_splits: int = 5,
    seed: int = 42,
    min_test_bioprojects: int = 1,
) -> dict[str, Any]:
    """Select a BioProject-isolated outer train/test partition via StratifiedGroupKFold."""
    split_res = create_reproducible_splits(X, y, groups=groups, n_splits=n_splits, seed=seed)
    if not split_res["grouping_controlled"]:
        raise ValueError("BioProject grouping could not be enforced for outer split.")

    overall_pos_rate = float(y.mean())
    eligible_indices: list[int] = []
    for idx, (_tr_idx, te_idx) in enumerate(split_res["folds"]):
        if int(groups.iloc[te_idx].nunique()) >= min_test_bioprojects:
            eligible_indices.append(idx)

    if not eligible_indices:
        eligible_indices = list(range(len(split_res["folds"])))

    best_fold_idx = eligible_indices[0]
    best_diff = float("inf")
    for idx in eligible_indices:
        _tr_idx, te_idx = split_res["folds"][idx]
        te_rate = float(y.iloc[te_idx].mean())
        diff = abs(te_rate - overall_pos_rate)
        if diff < best_diff:
            best_diff = diff
            best_fold_idx = idx

    tr_idx, te_idx = split_res["folds"][best_fold_idx]
    tr_ids = X.index[tr_idx].tolist()
    te_ids = X.index[te_idx].tolist()
    tr_grp = groups.iloc[tr_idx].tolist()
    te_grp = groups.iloc[te_idx].tolist()

    leak = detect_split_leakage(tr_ids, te_ids, train_groups=tr_grp, test_groups=te_grp)
    if leak["has_leakage"]:
        raise RuntimeError(f"Outer split leakage detected: {leak}")

    return {
        "train_idx": tr_idx,
        "test_idx": te_idx,
        "train_ids": tr_ids,
        "test_ids": te_ids,
        "train_bioprojects": int(groups.iloc[tr_idx].nunique()),
        "test_bioprojects": int(groups.iloc[te_idx].nunique()),
        "train_n": int(len(tr_idx)),
        "test_n": int(len(te_idx)),
        "train_pos": int((y.iloc[tr_idx] == 1).sum()),
        "train_neg": int((y.iloc[tr_idx] == 0).sum()),
        "test_pos": int((y.iloc[te_idx] == 1).sum()),
        "test_neg": int((y.iloc[te_idx] == 0).sum()),
    }


def run_ml_benchmark(
    *,
    ml_data_dir: str | Path = "data/processed/ml_datasets",
    output_dir: str | Path = "data/processed/ml_experiments",
    config: MLDataConfig | None = None,
) -> dict[str, Any]:
    """Execute BioProject-isolated ML benchmarking across antibiotics, models, and feature blocks."""
    cfg = config or MLDataConfig()
    data_root = Path(ml_data_dir)
    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    X_all = pd.read_csv(data_root / "genomic_features.csv.gz", index_col=0)
    iso_df = pd.read_csv(
        data_root / "ml_isolates.tsv",
        sep="\t",
        usecols=["sample_id", "bioproject_acc"],
        dtype=str,
        keep_default_na=False,
    ).set_index("sample_id")
    ast_df = pd.read_csv(
        data_root / "harmonized_ast_labels.tsv.gz",
        sep="\t",
        usecols=["isolate_id", "normalized_antibiotic", "ast_interpretation", "binary_label"],
    )
    dm = json.loads((data_root / "dataset_manifest.json").read_text(encoding="utf-8"))
    dataset_checksum = json.dumps(dm.get("source_checksums", {}), sort_keys=True)

    tracker = ExperimentTracker(out_root / "experiment_manifest.json")
    all_results: list[dict[str, Any]] = []
    split_rows: list[dict[str, Any]] = []
    class_rows: list[dict[str, Any]] = []

    best_runs: dict[str, dict[str, Any]] = {}

    for abx in cfg.target_antibiotics:
        abx_all = ast_df[ast_df["normalized_antibiotic"] == abx]
        vc_all = abx_all["ast_interpretation"].value_counts()
        usable = abx_all[abx_all["binary_label"].notna()].drop_duplicates("isolate_id")
        usable = usable[usable["isolate_id"].isin(X_all.index)].set_index("isolate_id")

        y_abx = usable["binary_label"].astype(int)
        g_abx = iso_df.loc[usable.index, "bioproject_acc"]

        class_rows.append(
            {
                "antibiotic": abx,
                "usable_rs_isolates": int(len(y_abx)),
                "resistant_R": int((y_abx == 1).sum()),
                "susceptible_S": int((y_abx == 0).sum()),
                "resistant_pct": round(float((y_abx == 1).mean() * 100.0), 2),
                "excluded_intermediate_I": int(vc_all.get("Intermediate", 0)),
                "excluded_nd": int(vc_all.get("Not Determined", 0)),
                "excluded_conflicting": int(vc_all.get("Conflicting", 0)),
                "bioproject_count": int(g_abx.nunique()),
            }
        )

        outer = select_outer_bioproject_split(
            X_all.loc[usable.index],
            y_abx,
            g_abx,
            n_splits=cfg.cv_splits,
            seed=cfg.random_seed,
        )
        split_rows.append(
            {
                "antibiotic": abx,
                "train_n": outer["train_n"],
                "train_R": outer["train_pos"],
                "train_S": outer["train_neg"],
                "train_bioprojects": outer["train_bioprojects"],
                "test_n": outer["test_n"],
                "test_R": outer["test_pos"],
                "test_S": outer["test_neg"],
                "test_bioprojects": outer["test_bioprojects"],
                "bioproject_overlap": 0,
                "isolate_overlap": 0,
            }
        )

        y_train = y_abx.iloc[outer["train_idx"]]
        y_test = y_abx.iloc[outer["test_idx"]]
        g_train = g_abx.iloc[outer["train_idx"]]

        # 1. Model comparison on E3 (Acquired genes + mutations) across all 4 models
        # 2. Feature-block comparison (E1..E6) with LogisticRegression & XGBoost
        run_plan: list[tuple[str, str]] = [("E3", m) for m in MODEL_NAMES]
        for exp_id in EXPERIMENT_DESCRIPTIONS:
            if exp_id == "E3":
                continue
            run_plan.append((exp_id, "LogisticRegression"))
            run_plan.append((exp_id, "XGBoost"))

        for exp_id, model_name in run_plan:
            X_block = select_feature_block(X_all.loc[usable.index], exp_id)
            X_train = X_block.iloc[outer["train_idx"]]
            X_test = X_block.iloc[outer["test_idx"]]

            fit_res = train_with_grouped_cv_and_calibration(
                X_train,
                y_train,
                g_train,
                X_test,
                model_name=model_name,
                inner_splits=3,
                seed=cfg.random_seed,
            )
            metrics = compute_classification_metrics(
                y_test.to_numpy(),
                fit_res["y_prob_uncal"],
                fit_res["y_prob_cal"],
            )

            exp_key = f"{abx}__{exp_id}__{model_name}".replace(" ", "_")
            row_rec = {
                "experiment_id": exp_key,
                "antibiotic": abx,
                "feature_block": exp_id,
                "feature_block_desc": EXPERIMENT_DESCRIPTIONS[exp_id],
                "n_features": int(X_block.shape[1]),
                "model_name": model_name,
                "train_n": outer["train_n"],
                "test_n": outer["test_n"],
                "test_R": outer["test_pos"],
                "test_S": outer["test_neg"],
                "test_bioprojects": outer["test_bioprojects"],
                "inner_cv_pr_auc": fit_res["inner_cv_pr_auc"],
                **metrics,
                "best_params": json.dumps(fit_res["best_params"]),
            }
            all_results.append(row_rec)

            tracker.log_run(
                experiment_id=exp_key,
                antibiotic=abx,
                feature_block=exp_id,
                model_name=model_name,
                hyperparameters=fit_res["best_params"],
                random_seed=cfg.random_seed,
                split_summary={
                    "train_n": outer["train_n"],
                    "test_n": outer["test_n"],
                    "train_bioprojects": outer["train_bioprojects"],
                    "test_bioprojects": outer["test_bioprojects"],
                },
                metrics=metrics,
                dataset_checksum=dataset_checksum,
                feature_count=int(X_block.shape[1]),
            )

            # Select best model/feature-block strictly by training-only inner CV PR-AUC
            score_tuple = (float(fit_res["inner_cv_pr_auc"]),)
            prev_best = best_runs.get(abx)
            if prev_best is None or score_tuple > prev_best["score"]:
                best_runs[abx] = {
                    "score": score_tuple,
                    "row": row_rec,
                    "fit_res": fit_res,
                    "y_test": y_test.to_numpy(),
                    "slug": f"{abx.replace(' ', '_')}_{exp_id}_{model_name}",
                    "feature_names": list(X_block.columns),
                }

    # Save diagnostic plots & best model artifact per antibiotic
    for abx, best in best_runs.items():
        save_diagnostic_plots(
            y_true=best["y_test"],
            y_prob_uncal=best["fit_res"]["y_prob_uncal"],
            y_prob_cal=best["fit_res"]["y_prob_cal"],
            metrics=best["row"],
            title_prefix=f"{abx} ({best['row']['feature_block']} / {best['row']['model_name']})",
            slug=best["slug"],
            output_root=out_root,
        )
        save_model_artifact(
            best["fit_res"]["calibrated_model"],
            {
                "antibiotic": abx,
                "feature_block": best["row"]["feature_block"],
                "model_name": best["row"]["model_name"],
                "feature_names": best["feature_names"],
                "best_params": best["fit_res"]["best_params"],
                "metrics": {k: best["row"][k] for k in ("roc_auc", "pr_auc", "f1", "balanced_accuracy", "brier_calibrated")},
                "random_seed": cfg.random_seed,
            },
            out_root / "model_artifacts",
            best["slug"],
        )

    results_df = pd.DataFrame(all_results)
    results_df.to_csv(out_root / "benchmark_results.tsv", sep="\t", index=False)
    pd.DataFrame(split_rows).to_csv(out_root / "split_manifest.tsv", sep="\t", index=False)
    pd.DataFrame(class_rows).to_csv(out_root / "class_distribution.tsv", sep="\t", index=False)

    model_comp = results_df[results_df["feature_block"] == "E3"].sort_values(
        ["antibiotic", "pr_auc"], ascending=[True, False]
    )
    model_comp.to_csv(out_root / "model_comparison.tsv", sep="\t", index=False)

    feat_comp = results_df[
        results_df["model_name"].isin(["LogisticRegression", "XGBoost"])
    ].sort_values(["antibiotic", "model_name", "pr_auc"], ascending=[True, True, False])
    feat_comp.to_csv(out_root / "feature_block_comparison.tsv", sep="\t", index=False)

    tracker.save()

    return {
        "total_runs": len(results_df),
        "results_df": results_df,
        "model_comparison": model_comp,
        "feature_block_comparison": feat_comp,
        "best_per_antibiotic": {abx: b["row"] for abx, b in best_runs.items()},
    }
