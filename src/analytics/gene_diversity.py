"""Gene prevalence, diversity, core/accessory, and sensitivity analytics for E. coli cohorts."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import networkx as nx
import numpy as np
import pandas as pd

from src.analytics.cooccurrence import compute_cooccurrence_edges
from src.analytics.summary import top_counts
from src.reporting.report_generator import get_environment_versions


def classify_amr_determinants(
    df: pd.DataFrame,
    catalog_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Classify each unique AMR determinant using AMRFinderPlus scope/subtype/method.

    Never infers categories from gene names alone. Uses ``scope``, ``element_type``,
    ``element_subtype``, and ``detection_method`` from the ReferenceGeneCatalog and
    NCBI detection records; unmapped elements are labeled ``Unclassified``.
    """
    cols = [
        "gene_symbol",
        "gene_family",
        "element_type",
        "element_subtype",
        "scope",
        "drug_class",
        "determinant_category",
        "annotation_provenance",
        "classification_confidence",
    ]
    if df is None or df.empty or "gene_symbol" not in df.columns:
        return pd.DataFrame(columns=cols)

    # Build catalog scope/subtype lookup keyed by allele, gene_family, hierarchy_node
    scope_lookup: dict[str, dict[str, str]] = {}
    if catalog_df is not None and not catalog_df.empty:
        amr_cat = catalog_df[catalog_df["type"].astype(str).str.upper() == "AMR"]
        for _, r in amr_cat.iterrows():
            entry = {
                "scope": str(r.get("scope") or "").strip(),
                "subtype": str(r.get("subtype") or "").strip(),
                "type": str(r.get("type") or "").strip(),
            }
            for kcol in ("allele", "gene_family", "hierarchy_node"):
                k = str(r.get(kcol) or "").strip()
                if k and k not in scope_lookup:
                    scope_lookup[k] = entry

    rows: list[dict[str, Any]] = []
    for gene, grp in df.groupby("gene_symbol"):
        gsym = str(gene)
        fam = (
            "; ".join(sorted(grp["gene_family"].dropna().astype(str).unique()))
            if "gene_family" in grp.columns
            else ""
        ) or pd.NA
        dcls = (
            "; ".join(sorted(grp["drug_class"].dropna().astype(str).unique()))
            if "drug_class" in grp.columns
            else ""
        ) or pd.NA
        etype = (
            "; ".join(sorted(grp["element_type"].dropna().astype(str).unique()))
            if "element_type" in grp.columns
            else ""
        ) or "AMR"
        esub = (
            "; ".join(sorted(grp["element_subtype"].dropna().astype(str).unique()))
            if "element_subtype" in grp.columns
            else ""
        ) or pd.NA
        methods = (
            set(grp["detection_method"].dropna().astype(str).str.upper().unique())
            if "detection_method" in grp.columns
            else set()
        )
        aprov = (
            "; ".join(sorted(grp["annotation_provenance"].dropna().astype(str).unique()))
            if "annotation_provenance" in grp.columns
            else "Source-provided"
        )

        cat_info = scope_lookup.get(gsym)
        if cat_info is None and "_" in gsym:
            cat_info = scope_lookup.get(gsym.split("_", 1)[0])

        scope_val = cat_info["scope"] if cat_info else ""
        if pd.isna(esub) and cat_info and cat_info["subtype"]:
            esub = cat_info["subtype"]

        sub_upper = str(esub).upper() if not pd.isna(esub) else ""
        if pd.isna(fam) and pd.isna(dcls) and "POINT" not in methods and "POINT" not in sub_upper:
            category = "Unclassified"
            confidence = "Low (unmapped in ReferenceGeneCatalog)"
            scope_out: Any = scope_val or pd.NA
        elif "POINT" in sub_upper or "POINT" in methods:
            category = "Point mutation or resistance-associated allele"
            confidence = "High (AMRFinderPlus POINT/allele model)"
            scope_out = scope_val or "core"
        elif scope_val == "plus" and "AMR" in str(etype).upper():
            category = "Intrinsic resistance-associated gene"
            confidence = "High (AMRFinderPlus plus-scope intrinsic/efflux)"
            scope_out = "plus"
        elif scope_val == "core" and "AMR" in str(etype).upper() and "AMR" in sub_upper:
            category = "Acquired antimicrobial resistance gene"
            confidence = "High (AMRFinderPlus core-scope AMR)"
            scope_out = "core"
        elif scope_val:
            category = "Other AMR-associated element"
            confidence = "Medium (catalog scope/subtype present)"
            scope_out = scope_val
        else:
            category = "Unclassified"
            confidence = "Low (insufficient catalog scope)"
            scope_out = pd.NA

        rows.append(
            {
                "gene_symbol": gsym,
                "gene_family": fam,
                "element_type": etype,
                "element_subtype": esub,
                "scope": scope_out,
                "drug_class": dcls,
                "determinant_category": category,
                "annotation_provenance": aprov,
                "classification_confidence": confidence,
            }
        )

    return pd.DataFrame(rows, columns=cols).sort_values("gene_symbol").reset_index(drop=True)


def compute_gene_prevalence(
    df: pd.DataFrame | None,
    *,
    total_isolates: int | None = None,
) -> pd.DataFrame:
    """Calculate isolate-level AMR gene prevalence (%) from deduplicated sample presence."""
    cols = [
        "gene_symbol",
        "isolate_count",
        "denominator_isolates",
        "prevalence_pct",
        "detection_count",
        "gene_family",
        "drug_class",
        "annotation_provenance",
    ]
    if df is None or df.empty or "sample_id" not in df.columns or "gene_symbol" not in df.columns:
        return pd.DataFrame(columns=cols)

    work = df.loc[df["sample_id"].notna() & df["gene_symbol"].notna()].copy()
    if work.empty:
        return pd.DataFrame(columns=cols)

    denom = int(total_isolates) if total_isolates is not None else int(work["sample_id"].nunique())
    if denom <= 0:
        return pd.DataFrame(columns=cols)

    det_counts = work.groupby("gene_symbol").size().rename("detection_count")
    iso_counts = (
        work.drop_duplicates(subset=["sample_id", "gene_symbol"])
        .groupby("gene_symbol")
        .size()
        .rename("isolate_count")
    )

    def _first_non_na(col: str) -> pd.Series:
        if col not in work.columns:
            return pd.Series(dtype=object)
        return (
            work.groupby("gene_symbol")[col]
            .agg(lambda s: "; ".join(sorted(s.dropna().astype(str).unique())) or pd.NA)
        )

    out = pd.concat([iso_counts, det_counts], axis=1).reset_index()
    out["denominator_isolates"] = denom
    out["prevalence_pct"] = (out["isolate_count"] / denom * 100.0).round(4)
    out["gene_family"] = out["gene_symbol"].map(_first_non_na("gene_family"))
    out["drug_class"] = out["gene_symbol"].map(_first_non_na("drug_class"))
    if "annotation_provenance" in work.columns:
        out["annotation_provenance"] = out["gene_symbol"].map(
            _first_non_na("annotation_provenance")
        )
    else:
        out["annotation_provenance"] = "Source-provided"

    return (
        out[cols]
        .sort_values(["isolate_count", "detection_count", "gene_symbol"], ascending=[False, False, True])
        .reset_index(drop=True)
    )


def compute_isolate_gene_richness(df: pd.DataFrame | None) -> pd.DataFrame:
    """Compute unique AMR gene richness and total detections per isolate."""
    cols = ["sample_id", "gene_richness", "detection_count"]
    if df is None or df.empty or "sample_id" not in df.columns or "gene_symbol" not in df.columns:
        return pd.DataFrame(columns=cols)

    work = df.loc[df["sample_id"].notna() & df["gene_symbol"].notna()]
    if work.empty:
        return pd.DataFrame(columns=cols)

    rich = (
        work.groupby("sample_id")
        .agg(
            gene_richness=("gene_symbol", "nunique"),
            detection_count=("gene_symbol", "count"),
        )
        .reset_index()
        .sort_values(["gene_richness", "sample_id"], ascending=[False, True])
        .reset_index(drop=True)
    )
    return rich


def compute_diversity_summary(
    df: pd.DataFrame | None,
    *,
    total_isolates: int | None = None,
) -> dict[str, Any]:
    """Compute descriptive AMR gene diversity, richness, family, and class distributions."""
    if df is None or df.empty:
        return {
            "total_isolates": 0,
            "total_detections": 0,
            "unique_genes": 0,
            "unique_gene_families": 0,
            "unique_drug_classes": 0,
            "richness_stats": {},
            "richness_distribution": [],
            "gene_family_distribution": [],
            "drug_class_distribution": [],
            "frequency_spectrum": {},
        }

    prev_df = compute_gene_prevalence(df, total_isolates=total_isolates)
    rich_df = compute_isolate_gene_richness(df)
    r_vals = rich_df["gene_richness"] if not rich_df.empty else pd.Series(dtype=float)

    richness_stats = (
        {
            "min": int(r_vals.min()),
            "q25": float(r_vals.quantile(0.25)),
            "median": float(r_vals.median()),
            "mean": round(float(r_vals.mean()), 2),
            "q75": float(r_vals.quantile(0.75)),
            "max": int(r_vals.max()),
        }
        if not r_vals.empty
        else {}
    )

    rich_dist = (
        rich_df["gene_richness"]
        .value_counts()
        .sort_index()
        .rename_axis("gene_richness")
        .reset_index(name="isolate_count")
        .to_dict(orient="records")
        if not rich_df.empty
        else []
    )

    fam_dist = top_counts(df, "gene_family", top_n=200).to_dict(orient="records")
    cls_dist = top_counts(df, "drug_class", top_n=100).to_dict(orient="records")

    freq_spec = {
        "singleton_genes_1_isolate": int((prev_df["isolate_count"] == 1).sum())
        if not prev_df.empty
        else 0,
        "genes_2_to_9_isolates": int(
            ((prev_df["isolate_count"] >= 2) & (prev_df["isolate_count"] <= 9)).sum()
        )
        if not prev_df.empty
        else 0,
        "genes_10_plus_isolates": int((prev_df["isolate_count"] >= 10).sum())
        if not prev_df.empty
        else 0,
    }

    return {
        "total_isolates": int(total_isolates)
        if total_isolates is not None
        else int(df["sample_id"].dropna().nunique()),
        "total_detections": int(len(df)),
        "unique_genes": int(len(prev_df)),
        "unique_gene_families": int(df["gene_family"].dropna().nunique())
        if "gene_family" in df.columns
        else 0,
        "unique_drug_classes": int(df["drug_class"].dropna().nunique())
        if "drug_class" in df.columns
        else 0,
        "richness_stats": richness_stats,
        "richness_distribution": rich_dist,
        "gene_family_distribution": fam_dist,
        "drug_class_distribution": cls_dist,
        "frequency_spectrum": freq_spec,
    }


def classify_core_accessory(
    prevalence_df: pd.DataFrame,
    *,
    core_threshold: float = 95.0,
    intermediate_threshold: float = 10.0,
) -> pd.DataFrame:
    """Assign operational Core / Intermediate / Rare-Accessory labels by prevalence."""
    if prevalence_df is None or prevalence_df.empty:
        return pd.DataFrame(
            columns=list(prevalence_df.columns) + ["gene_category", "operational_definition"]
            if prevalence_df is not None
            else ["gene_symbol", "prevalence_pct", "gene_category", "operational_definition"]
        )

    if intermediate_threshold >= core_threshold:
        raise ValueError("intermediate_threshold must be strictly less than core_threshold.")

    out = prevalence_df.copy()

    def _label(pct: float) -> str:
        if pct >= core_threshold:
            return "Core"
        if pct >= intermediate_threshold:
            return "Intermediate"
        return "Rare/Accessory"

    out["gene_category"] = out["prevalence_pct"].astype(float).apply(_label)
    out["operational_definition"] = (
        f"Operational thresholds: Core >= {core_threshold}%, "
        f"Intermediate {intermediate_threshold}%-<{core_threshold}%, "
        f"Rare/Accessory < {intermediate_threshold}%"
    )
    return out


def compute_matrix_cooccurrence(
    matrix_df: pd.DataFrame,
    prevalence_df: pd.DataFrame | None = None,
    *,
    min_prevalence_pct: float = 1.0,
    min_shared_isolates: int = 5,
    min_jaccard: float = 0.0,
    min_abs_phi: float = 0.0,
    max_genes: int = 60,
    alpha: float = 0.05,
    run_fisher: bool = True,
) -> dict[str, Any]:
    """Compute sample-level co-occurrence edges and NetworkX graph from binary matrix."""
    if matrix_df is None or matrix_df.empty or matrix_df.shape[0] < 2:
        return {
            "edges": pd.DataFrame(),
            "nodes": pd.DataFrame(),
            "graph": nx.Graph(),
            "summary": {
                "total_isolates": 0,
                "eligible_genes": 0,
                "num_nodes": 0,
                "num_edges": 0,
                "density": 0.0,
                "connected_components": 0,
            },
        }

    bin_mat = (matrix_df > 0).astype(int)
    n_isolates = int(bin_mat.shape[0])
    gene_counts = bin_mat.sum(axis=0)
    gene_prev = gene_counts / n_isolates * 100.0

    eligible_genes = gene_prev[gene_prev >= min_prevalence_pct].sort_values(ascending=False)
    if len(eligible_genes) > max_genes:
        eligible_genes = eligible_genes.head(max_genes)

    sub_mat = bin_mat[list(eligible_genes.index)]
    edges = compute_cooccurrence_edges(
        sub_mat,
        min_shared_samples=min_shared_isolates,
        min_jaccard=min_jaccard,
        min_abs_phi=min_abs_phi,
        association_method="Combined" if min_abs_phi > 0 else "Jaccard",
        run_fisher=run_fisher,
        fdr_alpha=alpha,
    )
    testing_stats = dict(edges.attrs.get("testing_stats", {}))

    if not edges.empty:
        edges = edges.rename(columns={"shared_samples": "shared_isolates"})
        edges["gene_a_only"] = edges["gene_a_samples"] - edges["shared_isolates"]
        edges["gene_b_only"] = edges["gene_b_samples"] - edges["shared_isolates"]
        edges["neither"] = n_isolates - (
            edges["shared_isolates"] + edges["gene_a_only"] + edges["gene_b_only"]
        )
        edges["total_isolates"] = n_isolates
        if run_fisher and "q_value" in edges.columns and alpha < 1.0:
            edges = edges[edges["q_value"].isna() | (edges["q_value"] <= alpha)].reset_index(drop=True)
        testing_stats["retained_after_fdr_and_display_filters"] = int(len(edges))

    prev_lookup = (
        prevalence_df.set_index("gene_symbol").to_dict(orient="index")
        if prevalence_df is not None and not prevalence_df.empty
        else {}
    )

    graph = nx.Graph()
    for gene in sub_mat.columns:
        meta = prev_lookup.get(str(gene), {})
        graph.add_node(
            str(gene),
            sample_count=int(gene_counts[gene]),
            prevalence_pct=round(float(gene_prev[gene]), 2),
            gene_family=str(meta.get("gene_family") or "Not annotated"),
            drug_class=str(meta.get("drug_class") or "Not annotated"),
            annotation_provenance=str(meta.get("annotation_provenance") or "Source-provided"),
        )

    for _, row in edges.iterrows():
        graph.add_edge(
            str(row["gene_a"]),
            str(row["gene_b"]),
            shared_isolates=int(row["shared_isolates"]),
            jaccard=float(row["jaccard"]),
            phi=None if pd.isna(row["phi"]) else float(row["phi"]),
            q_value=None if pd.isna(row["q_value"]) else float(row["q_value"]),
        )

    node_rows = [
        {
            "gene_symbol": node,
            "degree": int(graph.degree(node)),
            "isolate_count": attrs["sample_count"],
            "prevalence_pct": attrs["prevalence_pct"],
            "gene_family": attrs["gene_family"],
            "drug_class": attrs["drug_class"],
            "annotation_provenance": attrs["annotation_provenance"],
        }
        for node, attrs in graph.nodes(data=True)
    ]
    nodes_df = (
        pd.DataFrame(node_rows)
        .sort_values(["degree", "isolate_count"], ascending=False)
        .reset_index(drop=True)
        if node_rows
        else pd.DataFrame()
    )

    return {
        "edges": edges,
        "nodes": nodes_df,
        "graph": graph,
        "testing_stats": testing_stats if "testing_stats" in locals() else {},
        "summary": {
            "total_isolates": n_isolates,
            "eligible_genes": int(sub_mat.shape[1]),
            "num_nodes": int(graph.number_of_nodes()),
            "num_edges": int(graph.number_of_edges()),
            "density": round(float(nx.density(graph)), 4) if graph.number_of_nodes() > 1 else 0.0,
            "connected_components": int(nx.number_connected_components(graph))
            if graph.number_of_nodes() > 0
            else 0,
        },
    }


def compute_metadata_prevalence(
    df: pd.DataFrame,
    group_col: str,
    *,
    min_group_isolates: int = 10,
    top_n_genes: int = 10,
) -> pd.DataFrame:
    """Compute gene prevalence (%) within metadata groups meeting a minimum isolate count."""
    if (
        df is None
        or df.empty
        or group_col not in df.columns
        or "sample_id" not in df.columns
        or "gene_symbol" not in df.columns
    ):
        return pd.DataFrame()

    work = df.loc[df[group_col].notna() & df["sample_id"].notna()].copy()
    if work.empty:
        return pd.DataFrame()

    group_sizes = work.groupby(group_col)["sample_id"].nunique()
    eligible_groups = group_sizes[group_sizes >= min_group_isolates].index
    work = work[work[group_col].isin(eligible_groups)]
    if work.empty:
        return pd.DataFrame()

    top_genes = work["gene_symbol"].astype(str).value_counts().head(top_n_genes).index
    sub = work[work["gene_symbol"].astype(str).isin(top_genes)].drop_duplicates(
        subset=[group_col, "sample_id", "gene_symbol"]
    )
    counts = (
        sub.groupby([group_col, "gene_symbol"])
        .size()
        .reset_index(name="isolate_count")
    )
    counts["group_total_isolates"] = counts[group_col].map(group_sizes)
    counts["prevalence_pct"] = (
        counts["isolate_count"] / counts["group_total_isolates"] * 100.0
    ).round(2)
    return counts.sort_values([group_col, "prevalence_pct"], ascending=[True, False]).reset_index(drop=True)


def run_sensitivity_analyses(
    df: pd.DataFrame,
    matrix_df: pd.DataFrame,
) -> dict[str, pd.DataFrame]:
    """Run exploratory sensitivity checks across prevalence, shared-isolate, and DB version strata."""
    prev_df = compute_gene_prevalence(df)

    # 1. Prevalence cutoff sensitivity (1%, 5%, 10%)
    prev_rows = []
    for cutoff in (1.0, 5.0, 10.0):
        net = compute_matrix_cooccurrence(
            matrix_df,
            prev_df,
            min_prevalence_pct=cutoff,
            min_shared_isolates=5,
            alpha=0.05,
            run_fisher=True,
        )
        s = net["summary"]
        prev_rows.append(
            {
                "min_prevalence_pct": cutoff,
                "eligible_genes": s["eligible_genes"],
                "network_edges_q05": s["num_edges"],
                "network_density": s["density"],
                "connected_components": s["connected_components"],
            }
        )

    # 2. Shared-isolate threshold sensitivity
    shared_rows = []
    for min_sh in (2, 5, 10, 20):
        net = compute_matrix_cooccurrence(
            matrix_df,
            prev_df,
            min_prevalence_pct=5.0,
            min_shared_isolates=min_sh,
            alpha=0.05,
            run_fisher=True,
        )
        s = net["summary"]
        shared_rows.append(
            {
                "min_shared_isolates": min_sh,
                "eligible_genes_ge_5pct": s["eligible_genes"],
                "network_edges_q05": s["num_edges"],
                "network_density": s["density"],
                "connected_components": s["connected_components"],
            }
        )

    # 3. Reference DB version sensitivity
    ver_rows = []
    if "refgene_db_version" in df.columns and df["refgene_db_version"].notna().any():
        for ver, grp in df.groupby("refgene_db_version"):
            n_iso = int(grp["sample_id"].nunique())
            rich = compute_isolate_gene_richness(grp)
            ver_rows.append(
                {
                    "refgene_db_version": str(ver),
                    "isolate_count": n_iso,
                    "detection_count": int(len(grp)),
                    "unique_genes": int(grp["gene_symbol"].nunique()),
                    "median_gene_richness": float(rich["gene_richness"].median())
                    if not rich.empty
                    else 0.0,
                }
            )

    return {
        "prevalence_cutoffs": pd.DataFrame(prev_rows),
        "shared_isolate_cutoffs": pd.DataFrame(shared_rows),
        "refgene_db_versions": pd.DataFrame(ver_rows),
    }


def run_and_save_ecoli_analysis(
    cohort_dir: str | Path = "data/processed/ecoli_500_v2",
    *,
    catalog_path: str | Path = "data/external/ncbi_pathogen_detection/raw/ReferenceGeneCatalog.txt",
    core_threshold: float = 95.0,
    intermediate_threshold: float = 10.0,
    min_prevalence_pct: float = 5.0,
    min_shared_isolates: int = 5,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Execute Phase B-I & 2.1 analysis on ecoli_500_v2 and persist outputs under analysis/."""
    from src.acquisition.source_importer import import_reference_gene_catalog
    from src.data_loader import load_ncbi_ecoli_cohort

    root = Path(cohort_dir)
    analysis_dir = root / "analysis"
    analysis_dir.mkdir(parents=True, exist_ok=True)

    df, _ = load_ncbi_ecoli_cohort(
        detections_path=root / "amr_detections.tsv",
        isolates_path=root / "isolates.tsv",
    )
    matrix_df = pd.read_csv(root / "isolate_gene_matrix.csv", index_col=0)
    manifest = json.loads((root / "cohort_manifest.json").read_text(encoding="utf-8"))
    cat_df = import_reference_gene_catalog(catalog_path) if Path(catalog_path).is_file() else None

    n_isolates = int(matrix_df.shape[0])
    det_class_df = classify_amr_determinants(df, cat_df)
    cat_map = dict(zip(det_class_df["gene_symbol"], det_class_df["determinant_category"]))

    prevalence_df = compute_gene_prevalence(df, total_isolates=n_isolates)
    prevalence_df["determinant_category"] = prevalence_df["gene_symbol"].map(cat_map).fillna("Unclassified")

    core_acc_df = classify_core_accessory(
        prevalence_df,
        core_threshold=core_threshold,
        intermediate_threshold=intermediate_threshold,
    )
    diversity_summary = compute_diversity_summary(df, total_isolates=n_isolates)
    diversity_summary["determinant_category_counts"] = {
        str(k): int(v) for k, v in det_class_df["determinant_category"].value_counts().items()
    }
    diversity_summary["unique_acquired_resistance_genes"] = int(
        (det_class_df["determinant_category"] == "Acquired antimicrobial resistance gene").sum()
    )
    diversity_summary["unique_intrinsic_genes"] = int(
        (det_class_df["determinant_category"] == "Intrinsic resistance-associated gene").sum()
    )
    diversity_summary["unique_resistance_mutations"] = int(
        (det_class_df["determinant_category"] == "Point mutation or resistance-associated allele").sum()
    )
    diversity_summary["unique_unclassified_elements"] = int(
        (det_class_df["determinant_category"] == "Unclassified").sum()
    )
    diversity_summary["core_accessory_counts"] = {
        str(k): int(v)
        for k, v in core_acc_df["gene_category"].value_counts().items()
    }
    diversity_summary["core_accessory_by_category"] = {
        f"{cat} | {tier}": int(cnt)
        for (cat, tier), cnt in core_acc_df.groupby(["determinant_category", "gene_category"]).size().items()
    }

    # Category-specific binary matrices (preserving isolate_gene_matrix.csv untouched)
    for cat_label, fname in (
        ("Acquired antimicrobial resistance gene", "acquired_gene_matrix.csv"),
        ("Point mutation or resistance-associated allele", "mutation_allele_matrix.csv"),
        ("Intrinsic resistance-associated gene", "intrinsic_gene_matrix.csv"),
    ):
        cols = [c for c in matrix_df.columns if cat_map.get(c) == cat_label]
        matrix_df[cols].to_csv(analysis_dir / fname, index=True)

    net = compute_matrix_cooccurrence(
        matrix_df,
        prevalence_df,
        min_prevalence_pct=min_prevalence_pct,
        min_shared_isolates=min_shared_isolates,
        alpha=alpha,
        run_fisher=True,
    )
    sensitivity = run_sensitivity_analyses(df, matrix_df)

    # Save required artifacts
    det_class_df.to_csv(analysis_dir / "determinant_classification.tsv", sep="\t", index=False)
    prevalence_df.to_csv(analysis_dir / "gene_prevalence.tsv", sep="\t", index=False)
    core_acc_df.to_csv(analysis_dir / "core_accessory_genes.tsv", sep="\t", index=False)
    net["edges"].to_csv(analysis_dir / "cooccurrence_edges.tsv", sep="\t", index=False)
    net["nodes"].to_csv(analysis_dir / "network_nodes.tsv", sep="\t", index=False)
    net["edges"].to_csv(analysis_dir / "network_edges.tsv", sep="\t", index=False)

    with open(analysis_dir / "gene_diversity_summary.json", "w", encoding="utf-8") as fh:
        json.dump(diversity_summary, fh, indent=2)

    config = {
        "cohort_id": manifest.get("cohort_id", "ecoli_500_v2"),
        "source_snapshot": manifest.get("source_snapshot"),
        "source_file_checksums": manifest.get("source_file_checksums"),
        "random_seed": manifest.get("random_seed"),
        "sample_count": n_isolates,
        "annotation_source": "Gene symbols from NCBI amr.metadata.tsv; gene_family/drug_class/scope mapped via ReferenceGeneCatalog 2026-10-29.1",
        "refgene_db_versions": {
            str(k): int(v)
            for k, v in df.drop_duplicates("sample_id")["refgene_db_version"]
            .fillna("Missing")
            .value_counts()
            .items()
        },
        "analysis_parameters": {
            "core_threshold_pct": core_threshold,
            "intermediate_threshold_pct": intermediate_threshold,
            "cooccurrence_min_prevalence_pct": min_prevalence_pct,
            "cooccurrence_min_shared_isolates": min_shared_isolates,
            "fdr_alpha": alpha,
            "bh_correction_scope": "Complete (k choose 2) hypothesis-testing family prior to display filters",
        },
        "cooccurrence_testing_stats": net.get("testing_stats", {}),
        "statistical_methods": [
            "Isolate-level deduplicated gene prevalence (%)",
            "Binary isolate-by-gene presence/absence matrix",
            "Jaccard similarity",
            "Phi correlation (zero-variance genes excluded)",
            "Two-sided Fisher's exact test + complete-family Benjamini-Hochberg FDR",
        ],
        "software_versions": get_environment_versions(),
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    with open(analysis_dir / "analysis_config.json", "w", encoding="utf-8") as fh:
        json.dump(config, fh, indent=2)

    return {
        "df": df,
        "matrix_df": matrix_df,
        "determinant_classification": det_class_df,
        "prevalence_df": prevalence_df,
        "core_acc_df": core_acc_df,
        "diversity_summary": diversity_summary,
        "network": net,
        "sensitivity": sensitivity,
        "config": config,
    }
