"""Summary statistics, frequency tables, and filtering helpers for ResistAI."""

from __future__ import annotations

from typing import Any, Iterable

import pandas as pd


def compute_overview_metrics(df: pd.DataFrame) -> dict[str, Any]:
    """Compute descriptive overview metrics from a canonical AMR DataFrame.

    Only computes metrics supported by populated columns; avoids fabricated defaults
    or division-by-zero on empty datasets.
    """
    if df is None or df.empty:
        return {
            "total_records": 0,
            "unique_genes": 0,
            "unique_contigs": 0,
            "unique_samples": 0,
            "has_multi_sample": False,
            "unique_drug_classes": None,
            "unique_gene_families": None,
            "unique_mechanisms": None,
            "mean_identity_pct": None,
            "mean_coverage_pct": None,
            "provenance_values": [],
        }

    total_records = int(len(df))
    unique_genes = (
        int(df["gene_symbol"].dropna().nunique()) if "gene_symbol" in df.columns else 0
    )
    unique_contigs = (
        int(df["contig"].dropna().nunique()) if "contig" in df.columns else 0
    )
    unique_samples = (
        int(df["sample_id"].dropna().nunique()) if "sample_id" in df.columns else 0
    )

    def _opt_nunique(col: str) -> int | None:
        if col not in df.columns or df[col].dropna().empty:
            return None
        return int(df[col].dropna().nunique())

    def _opt_mean(col: str) -> float | None:
        if col not in df.columns:
            return None
        vals = pd.to_numeric(df[col], errors="coerce").dropna()
        return round(float(vals.mean()), 2) if not vals.empty else None

    prov_values = (
        sorted(df["data_source_type"].dropna().astype(str).unique().tolist())
        if "data_source_type" in df.columns
        else []
    )

    return {
        "total_records": total_records,
        "unique_genes": unique_genes,
        "unique_contigs": unique_contigs,
        "unique_samples": unique_samples,
        "has_multi_sample": unique_samples > 1,
        "unique_drug_classes": _opt_nunique("drug_class"),
        "unique_gene_families": _opt_nunique("gene_family"),
        "unique_mechanisms": _opt_nunique("resistance_mechanism"),
        "mean_identity_pct": _opt_mean("identity_pct"),
        "mean_coverage_pct": _opt_mean("coverage_pct"),
        "provenance_values": prov_values,
    }


def top_counts(
    df: pd.DataFrame,
    column: str,
    *,
    top_n: int = 15,
) -> pd.DataFrame:
    """Return a frequency table (value, count) for a canonical column."""
    if df is None or df.empty or column not in df.columns:
        return pd.DataFrame(columns=[column, "count"])

    series = df[column].dropna().astype(str).str.strip()
    series = series[series != ""]
    if series.empty:
        return pd.DataFrame(columns=[column, "count"])

    counts = series.value_counts().head(top_n).reset_index()
    counts.columns = [column, "count"]
    return counts


def filter_amr_records(
    df: pd.DataFrame,
    *,
    search_gene: str = "",
    gene_families: Iterable[str] | None = None,
    drug_classes: Iterable[str] | None = None,
    mechanisms: Iterable[str] | None = None,
    detection_methods: Iterable[str] | None = None,
    sort_by: str = "gene_symbol",
    ascending: bool = True,
) -> pd.DataFrame:
    """Filter and sort canonical AMR records cleanly."""
    if df is None or df.empty:
        return df.copy() if df is not None else pd.DataFrame()

    mask = pd.Series(True, index=df.index)

    query = search_gene.strip()
    if query and "gene_symbol" in df.columns:
        mask &= df["gene_symbol"].astype(str).str.contains(query, case=False, na=False, regex=False)

    filter_specs = [
        ("gene_family", gene_families),
        ("drug_class", drug_classes),
        ("resistance_mechanism", mechanisms),
        ("detection_method", detection_methods),
    ]
    for col, selected in filter_specs:
        if selected:
            sel_list = list(selected)
            if col in df.columns:
                mask &= df[col].astype(str).isin(sel_list)

    filtered = df.loc[mask].copy()
    if sort_by in filtered.columns and not filtered.empty:
        filtered = filtered.sort_values(
            by=sort_by,
            ascending=ascending,
            na_position="last",
            kind="mergesort",
        )
    return filtered.reset_index(drop=True)


def assess_dataset_eligibility(df: pd.DataFrame | None) -> dict[str, dict[str, Any]]:
    """Determine which Stage 4 analytical modules are supported by the dataset.

    Returns a dictionary keyed by capability:
    ``species_comparison``, ``gene_cooccurrence``, ``temporal_surveillance``,
    and ``geographic_surveillance``.
    """
    if df is None or df.empty:
        msg = "Dataset is empty."
        return {
            "species_comparison": {"eligible": False, "reason": msg, "has_multi_sample": False},
            "gene_cooccurrence": {"eligible": False, "reason": msg},
            "temporal_surveillance": {"eligible": False, "reason": msg},
            "geographic_surveillance": {"eligible": False, "reason": msg},
        }

    n_samples = (
        int(df["sample_id"].dropna().nunique()) if "sample_id" in df.columns else 0
    )
    n_genes = (
        int(df["gene_symbol"].dropna().nunique()) if "gene_symbol" in df.columns else 0
    )
    n_species = (
        int(df["species"].dropna().nunique()) if "species" in df.columns else 0
    )
    n_years = (
        int(df["collection_year"].dropna().nunique())
        if "collection_year" in df.columns
        else 0
    )
    n_locations = (
        int(df["location"].dropna().nunique()) if "location" in df.columns else 0
    )

    if n_species == 0:
        sp_elig = {
            "eligible": False,
            "reason": "Species comparison requires usable species metadata.",
            "has_multi_sample": n_samples > 1,
        }
    elif n_species < 2:
        sp_elig = {
            "eligible": False,
            "reason": (
                "Species comparison requires at least 2 distinct species "
                f"(found {n_species})."
            ),
            "has_multi_sample": n_samples > 1,
        }
    else:
        sp_elig = {
            "eligible": True,
            "reason": f"{n_species} species available for comparison.",
            "has_multi_sample": n_samples > 1,
        }

    if n_samples < 2:
        co_elig = {
            "eligible": False,
            "reason": (
                "Gene co-occurrence requires sample-level identifiers across "
                f"multiple samples (found {n_samples} unique sample)."
            ),
        }
    elif n_genes < 2:
        co_elig = {
            "eligible": False,
            "reason": (
                "Gene co-occurrence requires at least 2 unique resistance genes "
                f"(found {n_genes})."
            ),
        }
    else:
        co_elig = {
            "eligible": True,
            "reason": f"{n_samples} samples and {n_genes} unique genes available.",
        }

    temp_elig = (
        {
            "eligible": True,
            "reason": f"{n_years} collection year(s) available.",
        }
        if n_years >= 1
        else {
            "eligible": False,
            "reason": "Temporal surveillance requires collection-year metadata.",
        }
    )

    geo_elig = (
        {
            "eligible": True,
            "reason": f"{n_locations} location(s) available.",
        }
        if n_locations >= 1
        else {
            "eligible": False,
            "reason": "Geographic surveillance requires location metadata.",
        }
    )

    return {
        "species_comparison": sp_elig,
        "gene_cooccurrence": co_elig,
        "temporal_surveillance": temp_elig,
        "geographic_surveillance": geo_elig,
    }
