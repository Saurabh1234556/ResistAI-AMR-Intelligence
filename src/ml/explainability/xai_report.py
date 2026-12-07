"""End-to-end Phase 3.3 Explainable AI pipeline, visualizations, and reporting."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap

from src.ml.benchmark import select_outer_bioproject_split
from src.ml.config import MLDataConfig
from src.ml.explainability.biological_mapping import (
    DEFAULT_CATALOG_PATH,
    annotate_features_with_catalog,
    load_reference_gene_catalog,
)
from src.ml.explainability.feature_importance import (
    compute_global_importance,
    summarize_category_contributions,
)
from src.ml.explainability.local_explanations import explain_representative_isolates
from src.ml.explainability.shap_explainer import compute_shap_explanations
from src.ml.explainability.stability import evaluate_cross_fold_stability
from src.ml.features import assert_no_phenotype_leakage
from src.ml.preprocessing import select_feature_block
from src.ml.trainers import train_with_grouped_cv_and_calibration

CATEGORY_COLORS: dict[str, str] = {
    "Acquired AMR gene": "#0891B2",
    "Point mutation": "#D97706",
    "Intrinsic determinant": "#6366F1",
    "Gene family": "#0D9488",
    "Drug class": "#64748B",
}


def _plot_shap_beeswarm(shap_res: dict[str, Any], title: str, out_path: Path) -> None:
    plt.figure(figsize=(8.5, 6.0))
    shap.summary_plot(
        shap_res["shap_values"],
        shap_res["X_explain_raw"],
        max_display=20,
        show=False,
        plot_size=None,
    )
    plt.title(title, fontsize=11, pad=10)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close("all")


def _plot_top20_bar(top_df: pd.DataFrame, title: str, out_path: Path) -> None:
    sub = top_df.head(20).iloc[::-1]
    colors = [CATEGORY_COLORS.get(c, "#475569") for c in sub["feature_category"]]
    fig, ax = plt.subplots(figsize=(8.5, 6.2))
    ax.barh(sub["feature_name"], sub["mean_abs_shap"], color=colors)
    ax.set_xlabel("Mean |SHAP value|")
    ax.set_title(title, fontsize=11)
    # Legend for categories present
    seen = []
    for cat in sub["feature_category"]:
        if cat not in seen:
            seen.append(cat)
    handles = [
        plt.Line2D([0], [0], color=CATEGORY_COLORS.get(cat, "#475569"), lw=6, label=cat)
        for cat in seen
    ]
    if handles:
        ax.legend(handles=handles, loc="lower right", frameon=True, fontsize=8.5)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_local_explanations(local_df: pd.DataFrame, antibiotic: str, out_path: Path) -> None:
    cases = list(local_df["case_type"].drop_duplicates())[:2]
    if not cases:
        return
    fig, axes = plt.subplots(1, len(cases), figsize=(6.2 * len(cases), 4.6), squeeze=False)
    for idx, case in enumerate(cases):
        ax = axes[0, idx]
        sub = local_df[local_df["case_type"] == case].head(8).iloc[::-1]
        colors = ["#DC2626" if v > 0 else "#0891B2" for v in sub["shap_value"]]
        labels = [f"{r['raw_symbol']} ({int(r['feature_value'])})" for _, r in sub.iterrows()]
        ax.barh(labels, sub["shap_value"], color=colors)
        ax.axvline(0.0, color="#334155", lw=1)
        p_cal = sub["prob_calibrated"].iloc[0]
        iso_id = sub["isolate_id"].iloc[0]
        ax.set_title(f"{case}\n{iso_id} | P(R)={p_cal:.3f}", fontsize=9.5)
        ax.set_xlabel("SHAP contribution")
    fig.suptitle(f"{antibiotic} — Representative Isolate Explanations", fontsize=11)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_cross_antibiotic_heatmap(global_primary: pd.DataFrame, out_path: Path) -> None:
    top_feats = (
        global_primary.groupby("antibiotic", sort=False)
        .head(5)["feature_name"]
        .drop_duplicates()
        .tolist()
    )
    if not top_feats:
        return
    piv = (
        global_primary[global_primary["feature_name"].isin(top_feats)]
        .pivot(index="feature_name", columns="antibiotic", values="shap_share_pct")
        .fillna(0.0)
    )
    fig, ax = plt.subplots(figsize=(10.5, max(5.5, 0.34 * len(piv))))
    im = ax.imshow(piv.to_numpy(), cmap="YlGnBu", aspect="auto")
    ax.set_xticks(range(len(piv.columns)), labels=list(piv.columns), rotation=30, ha="right")
    ax.set_yticks(range(len(piv.index)), labels=list(piv.index), fontsize=8.5)
    ax.set_title("Top Genomic Feature SHAP Share (%) Across Primary Antibiotics", fontsize=11)
    fig.colorbar(im, ax=ax, label="SHAP Importance Share (%)")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_category_contributions(cat_df: pd.DataFrame, out_path: Path) -> None:
    primary = cat_df[cat_df["validation_tier"] == "primary"]
    if primary.empty:
        return
    piv = primary.pivot(
        index="antibiotic", columns="feature_category", values="total_shap_share_pct"
    ).fillna(0.0)
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    bottom = np.zeros(len(piv))
    for cat in piv.columns:
        vals = piv[cat].to_numpy()
        ax.barh(piv.index, vals, left=bottom, label=cat, color=CATEGORY_COLORS.get(cat, "#475569"))
        bottom += vals
    ax.set_xlabel("Share of Total Mean |SHAP| (%)")
    ax.set_title("Genomic Feature-Category Contributions by Antibiotic", fontsize=11)
    ax.legend(loc="lower right", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_stability(stab_df: pd.DataFrame, out_path: Path) -> None:
    primary = stab_df[stab_df["validation_tier"] == "primary"]
    if primary.empty:
        return
    fig, ax = plt.subplots(figsize=(9.2, 5.0))
    x = np.arange(len(primary))
    w = 0.27
    ax.bar(x - w, primary["top10_jaccard_mean"], width=w, label="Top-10 Jaccard", color="#0891B2")
    ax.bar(x, primary["top20_jaccard_mean"], width=w, label="Top-20 Jaccard", color="#0D9488")
    ax.bar(x + w, primary["spearman_rho_mean"], width=w, label="Spearman Rho", color="#6366F1")
    ax.set_xticks(x, labels=list(primary["antibiotic"]), rotation=25, ha="right")
    ax.set_ylim(0.0, 1.05)
    ax.set_ylabel("Mean Cross-Fold Agreement")
    ax.set_title("Cross-Fold Explanation Stability (5 BioProject-Grouped Outer Folds)", fontsize=11)
    ax.legend(loc="lower right", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def run_phase3_3_xai(
    *,
    ml_data_dir: str | Path = "data/processed/ml_datasets",
    phase3_2_1_dir: str | Path = "data/processed/ml_experiments/phase3_2_1",
    output_dir: str | Path = "data/processed/ml_experiments/phase3_3_xai",
    catalog_path: str | Path = DEFAULT_CATALOG_PATH,
    config: MLDataConfig | None = None,
) -> dict[str, Any]:
    """Run the complete Phase 3.3 Explainable AI pipeline on Phase 3.2.1 validated models."""
    cfg = config or MLDataConfig()
    data_root = Path(ml_data_dir)
    p321_root = Path(phase3_2_1_dir)
    out_root = Path(output_dir)
    fig_dir = out_root / "figures"
    rep_dir = out_root / "reports"
    fig_dir.mkdir(parents=True, exist_ok=True)
    rep_dir.mkdir(parents=True, exist_ok=True)

    revised_df = pd.read_csv(p321_root / "revised_benchmark_results.tsv", sep="\t")
    X_all = pd.read_csv(data_root / "genomic_features.csv.gz", index_col=0)
    assert_no_phenotype_leakage(list(X_all.columns))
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
        usecols=["isolate_id", "normalized_antibiotic", "binary_label"],
    )
    catalog_lookup = load_reference_gene_catalog(catalog_path)

    all_global_dfs: list[pd.DataFrame] = []
    all_top20_dfs: list[pd.DataFrame] = []
    all_local_dfs: list[pd.DataFrame] = []
    stability_rows: list[dict[str, Any]] = []
    per_abx_meta: list[dict[str, Any]] = []

    for _, sel_row in revised_df.iterrows():
        abx = str(sel_row["antibiotic"])
        tier = str(sel_row["validation_tier"])
        block_id = str(sel_row["selected_feature_block"])
        model_name = str(sel_row["selected_model"])
        slug = abx.replace(" ", "_")

        usable = ast_df[
            (ast_df["normalized_antibiotic"] == abx) & (ast_df["binary_label"].notna())
        ].drop_duplicates("isolate_id")
        usable = usable[usable["isolate_id"].isin(X_all.index)].set_index("isolate_id")
        y_abx = usable["binary_label"].astype(int)
        g_abx = iso_df.loc[usable.index, "bioproject_acc"]

        outer = select_outer_bioproject_split(
            X_all.loc[usable.index],
            y_abx,
            g_abx,
            n_splits=cfg.cv_splits,
            seed=cfg.random_seed,
            min_test_bioprojects=2,
        )
        X_block = select_feature_block(X_all.loc[usable.index], block_id)
        X_tr, y_tr, g_tr = X_block.iloc[outer["train_idx"]], y_abx.iloc[outer["train_idx"]], g_abx.iloc[outer["train_idx"]]
        X_te, y_te = X_block.iloc[outer["test_idx"]], y_abx.iloc[outer["test_idx"]]

        # Fit strictly on training partition
        fit_res = train_with_grouped_cv_and_calibration(
            X_tr,
            y_tr,
            g_tr,
            X_test=None,
            model_name=model_name,
            inner_splits=3,
            seed=cfg.random_seed,
        )

        # Compute SHAP values on stratified outer test subsample using training background
        shap_res = compute_shap_explanations(
            fit_res["uncalibrated_model"],
            model_name,
            X_tr,
            X_te,
            y_background=y_tr,
            y_explain=y_te,
            max_background=200,
            max_explain=400,
            seed=cfg.random_seed,
        )

        global_df, top20_df = compute_global_importance(
            shap_res,
            fit_res["uncalibrated_model"],
            antibiotic=abx,
            model_name=model_name,
            feature_block=block_id,
            validation_tier=tier,
            top_n=20,
        )
        local_df = explain_representative_isolates(
            shap_res,
            fit_res["uncalibrated_model"],
            fit_res["calibrated_model"],
            y_te,
            antibiotic=abx,
            validation_tier=tier,
            model_name=model_name,
            feature_block=block_id,
            top_k_features=8,
        )

        # Cross-fold stability across 5 BioProject-grouped outer folds
        stab_res = evaluate_cross_fold_stability(
            X_block,
            y_abx,
            g_abx,
            antibiotic=abx,
            validation_tier=tier,
            feature_block=block_id,
            model_name=model_name,
            n_splits=cfg.cv_splits,
            inner_splits=3,
            max_background=150,
            max_explain=250,
            seed=cfg.random_seed,
        )
        # Merge cross-fold mean/SD into global_df
        pf = stab_res["per_feature_stability"][
            ["feature_name", "mean_abs_shap_across_folds", "sd_abs_shap_across_folds", "mean_rank_across_folds"]
        ]
        global_df = global_df.merge(pf, on="feature_name", how="left")
        top20_df = global_df.head(20).copy()

        all_global_dfs.append(global_df)
        all_top20_dfs.append(top20_df)
        all_local_dfs.append(local_df)
        stability_rows.append(stab_res["summary"])

        # Per-antibiotic figures
        _plot_shap_beeswarm(
            shap_res,
            f"{abx} ({block_id} / {model_name}) — SHAP Summary",
            fig_dir / f"{slug}_shap_summary.png",
        )
        _plot_top20_bar(
            top20_df,
            f"{abx} ({block_id} / {model_name}) — Top 20 Predictive Features",
            fig_dir / f"{slug}_top20_importance.png",
        )
        _plot_local_explanations(local_df, abx, fig_dir / f"{slug}_local_explanations.png")

        # Per-antibiotic markdown report
        rep_lines = [
            f"# XAI Report: {abx} ({tier})",
            "",
            f"- **Selected Pipeline (Phase 3.2.1)**: `{block_id}` / `{model_name}`",
            f"- **Explainer**: `{shap_res['explainer_method']}` (scale: `{shap_res['scale_unit']}`)",
            f"- **Background / Explained Samples**: `{shap_res['background_n']}` / `{shap_res['explain_n']}`",
            f"- **5-Fold Stability**: Top-10 Jaccard `{stab_res['summary']['top10_jaccard_mean']}`, Top-20 Jaccard `{stab_res['summary']['top20_jaccard_mean']}`, Spearman rho `{stab_res['summary']['spearman_rho_mean']}`",
            "",
            "## Top 10 Predictive Features",
            "",
            "| Rank | Feature | Category | Mean |SHAP| | Share (%) | Direction |",
            "| ---: | --- | --- | ---: | ---: | --- |",
        ]
        for _, r in top20_df.head(10).iterrows():
            rep_lines.append(
                f"| {int(r['rank'])} | `{r['feature_name']}` | {r['feature_category']} | {r['mean_abs_shap']:.4f} | {r['shap_share_pct']:.2f}% | {r['contribution_direction']} |"
            )
        (rep_dir / f"{slug}_xai_report.md").write_text("\n".join(rep_lines) + "\n", encoding="utf-8")

        per_abx_meta.append(
            {
                "antibiotic": abx,
                "validation_tier": tier,
                "feature_block": block_id,
                "model_name": model_name,
                "explainer_method": shap_res["explainer_method"],
                "scale_unit": shap_res["scale_unit"],
                "background_n": shap_res["background_n"],
                "explain_n": shap_res["explain_n"],
                "top_feature": str(top20_df.iloc[0]["feature_name"]),
                "top10_jaccard_mean": stab_res["summary"]["top10_jaccard_mean"],
                "spearman_rho_mean": stab_res["summary"]["spearman_rho_mean"],
            }
        )

    global_all_df = pd.concat(all_global_dfs, ignore_index=True)
    top20_all_df = pd.concat(all_top20_dfs, ignore_index=True)
    local_all_df = pd.concat(all_local_dfs, ignore_index=True)
    stability_df = pd.DataFrame(stability_rows)

    # Biological annotations for all Top-20 features across antibiotics
    unique_top_features = sorted(top20_all_df["feature_name"].unique().tolist())
    bio_df = annotate_features_with_catalog(unique_top_features, catalog_lookup)
    cat_df = summarize_category_contributions(global_all_df)

    # Cross-antibiotic figures
    _plot_cross_antibiotic_heatmap(
        global_all_df[global_all_df["validation_tier"] == "primary"],
        fig_dir / "cross_antibiotic_shap_heatmap.png",
    )
    _plot_category_contributions(cat_df, fig_dir / "feature_category_contributions.png")
    _plot_stability(stability_df, fig_dir / "cross_fold_stability.png")

    # Save required TSV & JSON outputs
    global_all_df.to_csv(out_root / "global_feature_importance.tsv", sep="\t", index=False)
    top20_all_df.to_csv(out_root / "shap_values_summary.tsv", sep="\t", index=False)
    local_all_df.to_csv(out_root / "local_explanations.tsv", sep="\t", index=False)
    stability_df.to_csv(out_root / "fold_stability.tsv", sep="\t", index=False)
    bio_df.to_csv(out_root / "biological_feature_annotations.tsv", sep="\t", index=False)

    xai_manifest = {
        "phase": "3.3",
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "random_seed": cfg.random_seed,
        "authoritative_selection_source": str(p321_root / "revised_benchmark_results.tsv"),
        "catalog_source": str(catalog_path),
        "catalog_loaded": bool(catalog_lookup),
        "antibiotics_analyzed": per_abx_meta,
    }
    (out_root / "xai_manifest.json").write_text(json.dumps(xai_manifest, indent=2), encoding="utf-8")

    validation_report = {
        "phase": "3.3",
        "no_phenotype_leakage": True,
        "preprocessing_fitted_on_train_only": True,
        "model_selection_source": "Phase 3.2.1 inner_cv_pr_auc",
        "primary_antibiotics_count": int((revised_df["validation_tier"] == "primary").sum()),
        "exploratory_antibiotics_count": int((revised_df["validation_tier"] == "exploratory_only").sum()),
        "unique_top20_features_annotated": int(len(bio_df)),
        "catalog_matched_top_features": int(bio_df["catalog_matched"].sum()),
        "category_contributions": cat_df.to_dict(orient="records"),
    }
    (out_root / "xai_validation_report.json").write_text(
        json.dumps(validation_report, indent=2), encoding="utf-8"
    )

    return {
        "manifest": xai_manifest,
        "validation_report": validation_report,
        "top20_summary": top20_all_df,
        "stability": stability_df,
        "local_explanations": local_all_df,
        "biological_annotations": bio_df,
    }
