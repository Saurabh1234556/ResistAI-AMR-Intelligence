"""Gene co-occurrence network construction and statistical association analysis."""

from __future__ import annotations

from typing import Any, Iterable

import networkx as nx
import numpy as np
import pandas as pd
from scipy.stats import fisher_exact


def benjamini_hochberg(p_values: np.ndarray) -> np.ndarray:
    """Apply Benjamini-Hochberg FDR correction to a 1D array of p-values."""
    n = len(p_values)
    if n == 0:
        return np.array([], dtype=float)
    order = np.argsort(p_values)
    ranked = p_values[order]
    raw_q = ranked * n / np.arange(1, n + 1)
    adj_q = np.minimum.accumulate(raw_q[::-1])[::-1]
    adj_q = np.clip(adj_q, 0.0, 1.0)
    out = np.empty(n, dtype=float)
    out[order] = adj_q
    return out


def build_presence_absence_matrix(
    df: pd.DataFrame | None,
    *,
    gene_families: Iterable[str] | None = None,
    max_genes: int = 50,
) -> pd.DataFrame:
    """Construct a binary sample-by-gene presence/absence matrix.

    Deduplicates multiple detections of the same gene within a sample so every
    entry is strictly 0 or 1.
    """
    if (
        df is None
        or df.empty
        or "sample_id" not in df.columns
        or "gene_symbol" not in df.columns
    ):
        return pd.DataFrame()

    work = df.loc[df["sample_id"].notna() & df["gene_symbol"].notna()].copy()
    if gene_families and "gene_family" in work.columns:
        sel = list(gene_families)
        work = work[work["gene_family"].astype(str).isin(sel)]

    if work.empty:
        return pd.DataFrame()

    dedup = work.drop_duplicates(subset=["sample_id", "gene_symbol"])
    if dedup["sample_id"].nunique() < 2 or dedup["gene_symbol"].nunique() < 2:
        return pd.DataFrame()

    top_genes = dedup["gene_symbol"].astype(str).value_counts().head(max_genes).index
    dedup = dedup[dedup["gene_symbol"].astype(str).isin(top_genes)]

    matrix = pd.crosstab(dedup["sample_id"], dedup["gene_symbol"])
    return (matrix > 0).astype(int)


def compute_cooccurrence_edges(
    matrix: pd.DataFrame,
    *,
    min_shared_samples: int = 1,
    min_jaccard: float = 0.0,
    min_abs_phi: float = 0.0,
    association_method: str = "Jaccard",
    run_fisher: bool = False,
    fdr_alpha: float = 0.05,
) -> pd.DataFrame:
    """Compute pairwise gene co-occurrence counts and association statistics.

    Multiple-testing correction (Benjamini-Hochberg) is applied across the
    complete family of all ``k*(k-1)/2`` gene pairs in ``matrix`` *before*
    applying display/edge-filtering thresholds (``min_shared_samples``,
    ``min_jaccard``, ``min_abs_phi``).
    """
    columns = [
        "gene_a",
        "gene_b",
        "shared_samples",
        "gene_a_samples",
        "gene_b_samples",
        "jaccard",
        "phi",
        "p_value",
        "q_value",
    ]
    empty_stats = {
        "total_hypotheses_tested": 0,
        "valid_p_value_tests": 0,
        "significant_before_display_filters": 0,
        "retained_after_display_filters": 0,
    }
    if matrix.empty or matrix.shape[0] < 2 or matrix.shape[1] < 2:
        out = pd.DataFrame(columns=columns)
        out.attrs["testing_stats"] = empty_stats
        return out

    n_samples = int(matrix.shape[0])
    genes = list(matrix.columns)
    arr = (matrix.to_numpy(dtype=int) > 0).astype(int)
    co_mat = arr.T @ arr
    totals = arr.sum(axis=0)

    all_records: list[dict[str, Any]] = []
    n_genes = len(genes)
    for i in range(n_genes):
        for j in range(i + 1, n_genes):
            a = int(co_mat[i, j])
            tot_i = int(totals[i])
            tot_j = int(totals[j])
            b = tot_i - a
            c = tot_j - a
            d = n_samples - (a + b + c)

            union = a + b + c
            jaccard = float(a / union) if union > 0 else 0.0

            denom = float((a + b) * (c + d) * (a + c) * (b + d))
            phi = float((a * d - b * c) / np.sqrt(denom)) if denom > 0.0 else np.nan

            p_val = np.nan
            if run_fisher:
                _, p_val = fisher_exact([[a, b], [c, d]], alternative="two-sided")

            all_records.append(
                {
                    "gene_a": genes[i],
                    "gene_b": genes[j],
                    "shared_samples": a,
                    "gene_a_samples": tot_i,
                    "gene_b_samples": tot_j,
                    "jaccard": round(jaccard, 4),
                    "phi": round(phi, 4) if not np.isnan(phi) else np.nan,
                    "p_value": float(p_val) if not np.isnan(p_val) else np.nan,
                    "q_value": np.nan,
                }
            )

    if not all_records:
        out = pd.DataFrame(columns=columns)
        out.attrs["testing_stats"] = empty_stats
        return out

    all_df = pd.DataFrame(all_records)
    valid_p_count = 0
    sig_before_filter = 0
    if run_fisher and all_df["p_value"].notna().any():
        valid_mask = all_df["p_value"].notna()
        valid_p_count = int(valid_mask.sum())
        all_df.loc[valid_mask, "q_value"] = benjamini_hochberg(
            all_df.loc[valid_mask, "p_value"].to_numpy(dtype=float)
        )
        sig_before_filter = int((all_df.loc[valid_mask, "q_value"] <= fdr_alpha).sum())

    # Apply display/edge-filtering thresholds *after* complete-family BH correction
    mask = (all_df["shared_samples"] >= min_shared_samples) & (
        all_df["jaccard"] >= min_jaccard
    )
    if association_method == "Phi correlation":
        mask &= all_df["phi"].notna() & (all_df["phi"].abs() >= min_abs_phi)
    elif association_method == "Combined" and min_abs_phi > 0:
        mask &= all_df["phi"].notna() & (all_df["phi"].abs() >= min_abs_phi)

    filtered_df = all_df.loc[mask].copy()
    sort_col = "phi" if association_method == "Phi correlation" else "jaccard"
    filtered_df = filtered_df.sort_values(
        by=[sort_col, "shared_samples"],
        ascending=False,
        na_position="last",
    ).reset_index(drop=True)

    filtered_df.attrs["testing_stats"] = {
        "total_hypotheses_tested": int(len(all_df)),
        "valid_p_value_tests": valid_p_count,
        "significant_before_display_filters": sig_before_filter,
        "retained_after_display_filters": int(len(filtered_df)),
    }
    return filtered_df


def build_cooccurrence_network(
    df: pd.DataFrame | None,
    *,
    min_shared_samples: int = 2,
    min_jaccard: float = 0.0,
    min_abs_phi: float = 0.0,
    association_method: str = "Jaccard",
    max_genes: int = 40,
    gene_families: Iterable[str] | None = None,
    run_fisher: bool = False,
) -> dict[str, Any]:
    """Build a NetworkX gene co-occurrence graph and node/edge summary tables."""
    matrix = build_presence_absence_matrix(
        df, gene_families=gene_families, max_genes=max_genes
    )
    if matrix.empty:
        return {
            "matrix": matrix,
            "edges": pd.DataFrame(),
            "nodes": pd.DataFrame(),
            "graph": nx.Graph(),
            "testing_stats": {
                "total_hypotheses_tested": 0,
                "valid_p_value_tests": 0,
                "significant_before_display_filters": 0,
                "retained_after_display_filters": 0,
            },
            "summary": {
                "num_samples": 0,
                "num_genes": 0,
                "num_edges": 0,
                "density": 0.0,
                "connected_components": 0,
            },
        }

    edges_df = compute_cooccurrence_edges(
        matrix,
        min_shared_samples=min_shared_samples,
        min_jaccard=min_jaccard,
        min_abs_phi=min_abs_phi,
        association_method=association_method,
        run_fisher=run_fisher,
    )

    gene_meta: dict[str, dict[str, str]] = {}
    if df is not None and not df.empty:
        for gene, grp in df.groupby("gene_symbol"):
            fam = (
                "; ".join(sorted(grp["gene_family"].dropna().astype(str).unique()))
                if "gene_family" in grp.columns
                else ""
            )
            cls = (
                "; ".join(sorted(grp["drug_class"].dropna().astype(str).unique()))
                if "drug_class" in grp.columns
                else ""
            )
            gene_meta[str(gene)] = {"gene_family": fam, "drug_class": cls}

    graph = nx.Graph()
    sample_counts = matrix.sum(axis=0).to_dict()
    for gene in matrix.columns:
        meta = gene_meta.get(str(gene), {})
        graph.add_node(
            str(gene),
            sample_count=int(sample_counts.get(gene, 0)),
            gene_family=meta.get("gene_family", "") or "Not annotated",
            drug_class=meta.get("drug_class", "") or "Not annotated",
        )

    for _, row in edges_df.iterrows():
        graph.add_edge(
            str(row["gene_a"]),
            str(row["gene_b"]),
            shared_samples=int(row["shared_samples"]),
            jaccard=float(row["jaccard"]),
            phi=None if pd.isna(row["phi"]) else float(row["phi"]),
        )

    node_rows = []
    for node, attrs in graph.nodes(data=True):
        node_rows.append(
            {
                "gene_symbol": node,
                "degree": int(graph.degree(node)),
                "sample_count": attrs.get("sample_count", 0),
                "gene_family": attrs.get("gene_family", "Not annotated"),
                "drug_class": attrs.get("drug_class", "Not annotated"),
            }
        )
    nodes_df = (
        pd.DataFrame(node_rows)
        .sort_values(["degree", "sample_count"], ascending=False)
        .reset_index(drop=True)
    )

    return {
        "matrix": matrix,
        "edges": edges_df,
        "nodes": nodes_df,
        "graph": graph,
        "testing_stats": edges_df.attrs.get("testing_stats", {}),
        "summary": {
            "num_samples": int(matrix.shape[0]),
            "num_genes": int(graph.number_of_nodes()),
            "num_edges": int(graph.number_of_edges()),
            "density": round(float(nx.density(graph)), 4) if graph.number_of_nodes() > 1 else 0.0,
            "connected_components": int(nx.number_connected_components(graph))
            if graph.number_of_nodes() > 0
            else 0,
        },
    }
