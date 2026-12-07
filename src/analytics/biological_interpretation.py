"""Phase 2.2: Biological interpretation, stratified networks, and robustness analysis."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.analytics.gene_diversity import (
    classify_amr_determinants,
    compute_gene_prevalence,
    compute_isolate_gene_richness,
    compute_matrix_cooccurrence,
)
from src.reporting.report_generator import get_environment_versions

ACQUIRED_CAT = "Acquired antimicrobial resistance gene"
INTRINSIC_CAT = "Intrinsic resistance-associated gene"
MUTATION_CAT = "Point mutation or resistance-associated allele"


def filter_detections_by_category(
    df: pd.DataFrame,
    det_class_df: pd.DataFrame,
    categories: tuple[str, ...],
) -> pd.DataFrame:
    """Filter canonical AMR detections to specified determinant categories."""
    if df is None or df.empty or det_class_df is None or det_class_df.empty:
        return pd.DataFrame(columns=df.columns if df is not None else [])
    cat_map = dict(zip(det_class_df["gene_symbol"], det_class_df["determinant_category"]))
    keep = df["gene_symbol"].map(cat_map).isin(categories)
    return df.loc[keep].copy()


def analyze_acquired_diversity(
    df: pd.DataFrame,
    det_class_df: pd.DataFrame,
    *,
    all_isolate_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Compute diversity, gene prevalence, family prevalence, and richness for acquired AMR genes."""
    acq_df = filter_detections_by_category(df, det_class_df, (ACQUIRED_CAT,))
    if all_isolate_ids is not None:
        denom = len(all_isolate_ids)
        base_ids = all_isolate_ids
    else:
        base_ids = sorted(df["sample_id"].dropna().astype(str).unique().tolist()) if df is not None else []
        denom = len(base_ids)

    if acq_df.empty or denom == 0:
        return {
            "acquired_df": acq_df,
            "gene_prevalence": pd.DataFrame(),
            "family_prevalence": pd.DataFrame(),
            "subclass_distribution": pd.DataFrame(),
            "isolate_richness": pd.DataFrame(columns=["sample_id", "gene_richness", "detection_count"]),
            "summary": {
                "total_isolates": denom,
                "acquired_detections": 0,
                "unique_acquired_genes": 0,
                "unique_acquired_families": 0,
                "isolates_with_acquired_gene": 0,
                "richness_stats": {},
            },
        }

    gene_prev = compute_gene_prevalence(acq_df, total_isolates=denom)

    # Family-level prevalence (unique isolates carrying >= 1 gene in that family)
    fam_work = acq_df.loc[acq_df["gene_family"].notna()].copy()
    fam_det = fam_work.groupby("gene_family").size().rename("detection_count")
    fam_iso = (
        fam_work.drop_duplicates(subset=["sample_id", "gene_family"])
        .groupby("gene_family")
        .size()
        .rename("isolate_count")
    )
    fam_genes = fam_work.groupby("gene_family")["gene_symbol"].nunique().rename("unique_genes")
    fam_prev = pd.concat([fam_iso, fam_det, fam_genes], axis=1).reset_index()
    fam_prev["denominator_isolates"] = denom
    fam_prev["prevalence_pct"] = (fam_prev["isolate_count"] / denom * 100.0).round(4)
    fam_prev = fam_prev.sort_values(["isolate_count", "gene_family"], ascending=[False, True]).reset_index(drop=True)

    # Subclass distribution
    subclass_df = pd.DataFrame(columns=["drug_subclass", "unique_genes", "isolate_count", "detection_count"])
    if "drug_subclass" in acq_df.columns and acq_df["drug_subclass"].notna().any():
        sub_work = acq_df.loc[acq_df["drug_subclass"].notna()]
        subclass_df = (
            sub_work.groupby("drug_subclass")
            .agg(
                unique_genes=("gene_symbol", "nunique"),
                isolate_count=("sample_id", "nunique"),
                detection_count=("gene_symbol", "count"),
            )
            .reset_index()
            .sort_values(["isolate_count", "detection_count"], ascending=False)
            .reset_index(drop=True)
        )

    # Richness across all isolates (including 0 for isolates with no acquired genes)
    rich_raw = compute_isolate_gene_richness(acq_df)
    full_rich = pd.DataFrame({"sample_id": base_ids}).merge(rich_raw, on="sample_id", how="left")
    full_rich["gene_richness"] = full_rich["gene_richness"].fillna(0).astype(int)
    full_rich["detection_count"] = full_rich["detection_count"].fillna(0).astype(int)
    r_vals = full_rich["gene_richness"]

    return {
        "acquired_df": acq_df,
        "gene_prevalence": gene_prev,
        "family_prevalence": fam_prev,
        "subclass_distribution": subclass_df,
        "isolate_richness": full_rich,
        "summary": {
            "total_isolates": denom,
            "acquired_detections": int(len(acq_df)),
            "unique_acquired_genes": int(len(gene_prev)),
            "unique_acquired_families": int(len(fam_prev)),
            "isolates_with_acquired_gene": int((r_vals > 0).sum()),
            "richness_stats": {
                "min": int(r_vals.min()),
                "q25": float(r_vals.quantile(0.25)),
                "median": float(r_vals.median()),
                "mean": round(float(r_vals.mean()), 2),
                "q75": float(r_vals.quantile(0.75)),
                "max": int(r_vals.max()),
            },
        },
    }


def analyze_antimicrobial_classes(
    acq_df: pd.DataFrame,
    *,
    total_isolates: int,
) -> pd.DataFrame:
    """Summarize acquired AMR determinants across antimicrobial classes."""
    cols = [
        "drug_class",
        "unique_genes",
        "unique_gene_families",
        "isolates_with_class",
        "isolate_prevalence_pct",
        "detection_count",
    ]
    if acq_df is None or acq_df.empty or "drug_class" not in acq_df.columns or total_isolates <= 0:
        return pd.DataFrame(columns=cols)

    work = acq_df.loc[acq_df["drug_class"].notna()].copy()
    if work.empty:
        return pd.DataFrame(columns=cols)

    grouped = (
        work.groupby("drug_class")
        .agg(
            unique_genes=("gene_symbol", "nunique"),
            unique_gene_families=("gene_family", "nunique"),
            isolates_with_class=("sample_id", "nunique"),
            detection_count=("gene_symbol", "count"),
        )
        .reset_index()
    )
    grouped["isolate_prevalence_pct"] = (
        grouped["isolates_with_class"] / total_isolates * 100.0
    ).round(2)
    return grouped[cols].sort_values(["isolates_with_class", "detection_count"], ascending=False).reset_index(drop=True)


def build_stratified_networks(
    matrix_df: pd.DataFrame,
    det_class_df: pd.DataFrame,
    prevalence_df: pd.DataFrame,
    *,
    min_prevalence_pct: float = 5.0,
    min_shared_isolates: int = 5,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Build three independent co-occurrence networks (Acquired, Acquired+Intrinsic, Mutations)."""
    cat_map = dict(zip(det_class_df["gene_symbol"], det_class_df["determinant_category"]))

    specs = {
        "Network A: Acquired AMR Genes Only": (ACQUIRED_CAT,),
        "Network B: Acquired + Intrinsic Determinants": (ACQUIRED_CAT, INTRINSIC_CAT),
        "Network C: Point Mutations Only": (MUTATION_CAT,),
    }

    networks: dict[str, Any] = {}
    summary_rows: list[dict[str, Any]] = []

    for label, cats in specs.items():
        cols = [c for c in matrix_df.columns if cat_map.get(c) in cats]
        sub_mat = matrix_df[cols] if cols else pd.DataFrame(index=matrix_df.index)
        net = compute_matrix_cooccurrence(
            sub_mat,
            prevalence_df,
            min_prevalence_pct=min_prevalence_pct,
            min_shared_isolates=min_shared_isolates,
            alpha=alpha,
            run_fisher=True,
        )
        ns = net["summary"]
        ts = net.get("testing_stats", {})
        networks[label] = net
        summary_rows.append(
            {
                "network": label,
                "category_scope": " + ".join(cats),
                "min_prevalence_pct": min_prevalence_pct,
                "min_shared_isolates": min_shared_isolates,
                "fdr_alpha": alpha,
                "nodes": ns["num_nodes"],
                "tested_pairs": ts.get("total_hypotheses_tested", 0),
                "significant_pairs_bh": ts.get("significant_before_display_filters", 0),
                "retained_edges": ns["num_edges"],
                "density": ns["density"],
                "connected_components": ns["connected_components"],
            }
        )

    return {
        "networks": networks,
        "summary_table": pd.DataFrame(summary_rows),
    }


def analyze_reference_version_sensitivity(
    df: pd.DataFrame,
    det_class_df: pd.DataFrame,
    *,
    matched_version: str = "2026-10-29.1",
) -> pd.DataFrame:
    """Compare all detections vs version-matched subset vs excluding unmapped annotations."""
    if df is None or df.empty:
        return pd.DataFrame()

    acq_genes = set(
        det_class_df.loc[
            det_class_df["determinant_category"] == ACQUIRED_CAT, "gene_symbol"
        ]
    )

    subsets: list[tuple[str, pd.DataFrame]] = [
        ("All detections (including cross-version)", df),
        (
            f"Version-matched only (refgene_db_version == {matched_version})",
            df[df["refgene_db_version"].astype(str) == matched_version],
        ),
        (
            "Excluding unmapped ReferenceGeneCatalog annotations",
            df[~df["annotation_provenance"].astype(str).str.startswith("Unmapped")],
        ),
    ]

    rows = []
    for label, sub in subsets:
        acq_sub = sub[sub["gene_symbol"].isin(acq_genes)]
        rows.append(
            {
                "subset": label,
                "isolates": int(sub["sample_id"].nunique()) if not sub.empty else 0,
                "total_detections": int(len(sub)),
                "unique_determinants": int(sub["gene_symbol"].nunique()) if not sub.empty else 0,
                "acquired_detections": int(len(acq_sub)),
                "unique_acquired_genes": int(acq_sub["gene_symbol"].nunique()) if not acq_sub.empty else 0,
                "unique_drug_classes": int(sub["drug_class"].dropna().nunique()) if not sub.empty else 0,
            }
        )
    return pd.DataFrame(rows)


def run_acquired_threshold_sensitivity(
    acq_matrix: pd.DataFrame,
    acq_prev: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[tuple[float, int, float], pd.DataFrame]]:
    """Evaluate acquired-gene co-occurrence network across prevalence, shared-isolate, and FDR grids."""
    rows: list[dict[str, Any]] = []
    grid_edges: dict[tuple[float, int, float], pd.DataFrame] = {}

    for prev_cut in (1.0, 5.0, 10.0):
        for min_sh in (5, 10, 20):
            for alpha in (0.01, 0.05):
                net = compute_matrix_cooccurrence(
                    acq_matrix,
                    acq_prev,
                    min_prevalence_pct=prev_cut,
                    min_shared_isolates=min_sh,
                    alpha=alpha,
                    run_fisher=True,
                )
                ns = net["summary"]
                ts = net.get("testing_stats", {})
                grid_edges[(prev_cut, min_sh, alpha)] = net["edges"]
                rows.append(
                    {
                        "min_prevalence_pct": prev_cut,
                        "min_shared_isolates": min_sh,
                        "fdr_alpha": alpha,
                        "nodes": ns["num_nodes"],
                        "tested_pairs": ts.get("total_hypotheses_tested", 0),
                        "significant_pairs_bh": ts.get("significant_before_display_filters", 0),
                        "retained_edges": ns["num_edges"],
                        "density": ns["density"],
                        "connected_components": ns["connected_components"],
                    }
                )
    return pd.DataFrame(rows), grid_edges


def identify_robust_acquired_associations(
    base_edges: pd.DataFrame,
    acq_prev: pd.DataFrame,
    grid_edges: dict[tuple[float, int, float], pd.DataFrame],
    *,
    top_n: int = 20,
) -> pd.DataFrame:
    """Track top acquired-gene associations across all threshold-sensitivity regimes."""
    if base_edges is None or base_edges.empty:
        return pd.DataFrame()

    prev_map = dict(zip(acq_prev["gene_symbol"], acq_prev["prevalence_pct"]))
    grid_sets = {
        k: {tuple(sorted((str(r["gene_a"]), str(r["gene_b"])))) for _, r in edf.iterrows()}
        for k, edf in grid_edges.items()
    }
    total_regimes = len(grid_sets)

    rows = []
    for _, r in base_edges.head(top_n).iterrows():
        ga, gb = str(r["gene_a"]), str(r["gene_b"])
        pair_key = tuple(sorted((ga, gb)))
        persisted = sum(1 for pset in grid_sets.values() if pair_key in pset)
        rows.append(
            {
                "gene_a": ga,
                "gene_b": gb,
                "prev_a_pct": round(float(prev_map.get(ga, 0.0)), 2),
                "prev_b_pct": round(float(prev_map.get(gb, 0.0)), 2),
                "shared_isolates": int(r["shared_isolates"]),
                "jaccard": float(r["jaccard"]),
                "phi": float(r["phi"]) if pd.notna(r["phi"]) else None,
                "p_value": float(r["p_value"]),
                "q_value": float(r["q_value"]),
                "regimes_persisted": persisted,
                "total_regimes": total_regimes,
                "persists_all_regimes": persisted == total_regimes,
            }
        )
    return pd.DataFrame(rows)


def _save_figures(
    fig_dir: Path,
    acq_prev: pd.DataFrame,
    class_df: pd.DataFrame,
    thresh_df: pd.DataFrame,
) -> list[Path]:
    """Save publication-quality PNG and SVG figures."""
    fig_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    # 1. Top 20 acquired genes
    if not acq_prev.empty:
        top20 = acq_prev.head(20).sort_values("prevalence_pct", ascending=True)
        fig, ax = plt.subplots(figsize=(8.5, 6.2))
        ax.barh(top20["gene_symbol"], top20["prevalence_pct"], color="#0891B2")
        ax.set_xlabel("Isolate Prevalence (%) [n=500]")
        ax.set_title("Top 20 Acquired AMR Genes in NCBI E. coli Cohort (v2)")
        ax.grid(axis="x", linestyle="--", alpha=0.35)
        fig.tight_layout()
        for ext in ("png", "svg"):
            p = fig_dir / f"acquired_top20_prevalence.{ext}"
            fig.savefig(p, dpi=180)
            saved.append(p)
        plt.close(fig)

    # 2. Antimicrobial class distribution
    if not class_df.empty:
        cplot = class_df.head(15).sort_values("isolate_prevalence_pct", ascending=True)
        fig, ax = plt.subplots(figsize=(8.5, 5.5))
        ax.barh(cplot["drug_class"], cplot["isolate_prevalence_pct"], color="#0D9488")
        ax.set_xlabel("Isolates Carrying >=1 Acquired Determinant (%)")
        ax.set_title("Acquired AMR Determinant Distribution Across Drug Classes")
        ax.grid(axis="x", linestyle="--", alpha=0.35)
        fig.tight_layout()
        for ext in ("png", "svg"):
            p = fig_dir / f"acquired_class_distribution.{ext}"
            fig.savefig(p, dpi=180)
            saved.append(p)
        plt.close(fig)

    # 3. Threshold sensitivity
    if not thresh_df.empty:
        sub05 = thresh_df[thresh_df["fdr_alpha"] == 0.05]
        fig, ax = plt.subplots(figsize=(7.5, 4.8))
        for prev_cut, grp in sub05.groupby("min_prevalence_pct"):
            ax.plot(
                grp["min_shared_isolates"],
                grp["retained_edges"],
                marker="o",
                label=f"Min prevalence >= {prev_cut}%",
            )
        ax.set_xlabel("Minimum Shared Isolates")
        ax.set_ylabel("Retained Edges (BH q <= 0.05)")
        ax.set_title("Acquired AMR Network Sensitivity to Prevalence & Shared-Isolate Thresholds")
        ax.legend()
        ax.grid(True, linestyle="--", alpha=0.35)
        fig.tight_layout()
        for ext in ("png", "svg"):
            p = fig_dir / f"threshold_sensitivity.{ext}"
            fig.savefig(p, dpi=180)
            saved.append(p)
        plt.close(fig)

    return saved


def run_phase2_2_pipeline(
    cohort_dir: str | Path = "data/processed/ecoli_500_v2",
    *,
    catalog_path: str | Path = "data/external/ncbi_pathogen_detection/raw/ReferenceGeneCatalog.txt",
) -> dict[str, Any]:
    """Run complete Phase 2.2 biological interpretation and save artifacts under analysis/phase2_2/."""
    from src.acquisition.source_importer import import_reference_gene_catalog
    from src.data_loader import load_ncbi_ecoli_cohort

    root = Path(cohort_dir)
    out_dir = root / "analysis" / "phase2_2"
    out_dir.mkdir(parents=True, exist_ok=True)

    df, _ = load_ncbi_ecoli_cohort(
        detections_path=root / "amr_detections.tsv",
        isolates_path=root / "isolates.tsv",
    )
    isolates_df = pd.read_csv(root / "isolates.tsv", sep="\t")
    all_ids = sorted(isolates_df["sample_id"].dropna().astype(str).unique().tolist())
    matrix_df = pd.read_csv(root / "isolate_gene_matrix.csv", index_col=0)
    manifest = json.loads((root / "cohort_manifest.json").read_text(encoding="utf-8"))
    cat_df = import_reference_gene_catalog(catalog_path) if Path(catalog_path).is_file() else None

    det_class_df = classify_amr_determinants(df, cat_df)
    full_prev_df = compute_gene_prevalence(df, total_isolates=len(all_ids))

    # 1. Acquired diversity
    acq = analyze_acquired_diversity(df, det_class_df, all_isolate_ids=all_ids)
    # 2. Antimicrobial class analysis
    class_df = analyze_antimicrobial_classes(acq["acquired_df"], total_isolates=len(all_ids))
    # 3. Separate networks (A, B, C)
    strat = build_stratified_networks(matrix_df, det_class_df, full_prev_df)
    # 4. Reference-version sensitivity
    ver_sens = analyze_reference_version_sensitivity(df, det_class_df)
    # 5. Threshold sensitivity on acquired matrix
    acq_cols = [
        c
        for c in matrix_df.columns
        if c in set(det_class_df.loc[det_class_df["determinant_category"] == ACQUIRED_CAT, "gene_symbol"])
    ]
    acq_matrix = matrix_df[acq_cols]
    thresh_sens, grid_edges = run_acquired_threshold_sensitivity(acq_matrix, acq["gene_prevalence"])
    # 6. Robust acquired associations
    net_a = strat["networks"]["Network A: Acquired AMR Genes Only"]
    robust_df = identify_robust_acquired_associations(
        net_a["edges"], acq["gene_prevalence"], grid_edges, top_n=20
    )

    # Save TSV tables
    acq["gene_prevalence"].to_csv(out_dir / "acquired_gene_prevalence.tsv", sep="\t", index=False)
    acq["family_prevalence"].to_csv(out_dir / "acquired_family_prevalence.tsv", sep="\t", index=False)
    class_df.to_csv(out_dir / "antimicrobial_class_summary.tsv", sep="\t", index=False)
    strat["summary_table"].to_csv(out_dir / "network_summary.tsv", sep="\t", index=False)
    net_a["edges"].to_csv(out_dir / "network_A_acquired_edges.tsv", sep="\t", index=False)
    net_a["nodes"].to_csv(out_dir / "network_A_acquired_nodes.tsv", sep="\t", index=False)
    strat["networks"]["Network B: Acquired + Intrinsic Determinants"]["edges"].to_csv(
        out_dir / "network_B_acquired_intrinsic_edges.tsv", sep="\t", index=False
    )
    strat["networks"]["Network C: Point Mutations Only"]["edges"].to_csv(
        out_dir / "network_C_mutations_edges.tsv", sep="\t", index=False
    )
    ver_sens.to_csv(out_dir / "reference_version_sensitivity.tsv", sep="\t", index=False)
    thresh_sens.to_csv(out_dir / "threshold_sensitivity.tsv", sep="\t", index=False)
    robust_df.to_csv(out_dir / "robust_acquired_associations.tsv", sep="\t", index=False)

    figures = _save_figures(out_dir / "figures", acq["gene_prevalence"], class_df, thresh_sens)

    config = {
        "phase": "2.2",
        "cohort_id": manifest.get("cohort_id", "ecoli_500_v2"),
        "source_snapshot": manifest.get("source_snapshot"),
        "source_file_checksums": manifest.get("source_file_checksums"),
        "random_seed": manifest.get("random_seed"),
        "total_isolates": len(all_ids),
        "acquired_summary": acq["summary"],
        "software_versions": get_environment_versions(),
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    with open(out_dir / "phase2_2_config.json", "w", encoding="utf-8") as fh:
        json.dump(config, fh, indent=2)

    return {
        "acquired": acq,
        "class_summary": class_df,
        "stratified_networks": strat,
        "version_sensitivity": ver_sens,
        "threshold_sensitivity": thresh_sens,
        "robust_associations": robust_df,
        "figures": [str(p) for p in figures],
        "config": config,
    }
