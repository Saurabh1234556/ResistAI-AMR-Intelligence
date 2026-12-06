"""Exploratory genomic surveillance metadata aggregations for ResistAI."""

from __future__ import annotations

from typing import Any, Iterable

import pandas as pd

from src.analytics.summary import assess_dataset_eligibility, filter_amr_records


def summarize_surveillance(
    df: pd.DataFrame | None,
    *,
    species_list: Iterable[str] | None = None,
    years: Iterable[int] | None = None,
    locations: Iterable[str] | None = None,
    drug_classes: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Compute sample-level and detection-level surveillance breakdowns."""
    elig = assess_dataset_eligibility(df)
    if df is None or df.empty:
        return {
            "eligibility": elig,
            "filtered": pd.DataFrame(),
            "by_species": pd.DataFrame(),
            "by_year": pd.DataFrame(),
            "by_location": pd.DataFrame(),
            "class_by_year": pd.DataFrame(),
            "species_by_location": pd.DataFrame(),
            "gene_by_location": pd.DataFrame(),
        }

    work = filter_amr_records(df, drug_classes=drug_classes)
    if species_list and "species" in work.columns:
        sel_sp = list(species_list)
        work = work[work["species"].astype(str).isin(sel_sp)]
    if years and "collection_year" in work.columns:
        sel_yr = [int(y) for y in years]
        work = work[work["collection_year"].isin(sel_yr)]
    if locations and "location" in work.columns:
        sel_loc = list(locations)
        work = work[work["location"].astype(str).isin(sel_loc)]

    def _group_counts(col: str, sort_by_col: bool = False) -> pd.DataFrame:
        if col not in work.columns or work[col].dropna().empty:
            return pd.DataFrame()
        grouped = (
            work.loc[work[col].notna()]
            .groupby(col)
            .agg(
                sample_count=("sample_id", "nunique"),
                detection_count=("gene_symbol", "count"),
            )
            .reset_index()
        )
        if sort_by_col:
            return grouped.sort_values(col).reset_index(drop=True)
        return grouped.sort_values("sample_count", ascending=False).reset_index(drop=True)

    by_species = _group_counts("species")
    by_year = _group_counts("collection_year", sort_by_col=True)
    by_location = _group_counts("location")

    class_by_year = pd.DataFrame()
    if (
        "collection_year" in work.columns
        and work["collection_year"].notna().any()
        and "drug_class" in work.columns
        and work["drug_class"].notna().any()
    ):
        sub = work.loc[work["collection_year"].notna() & work["drug_class"].notna()]
        class_by_year = (
            sub.groupby(["collection_year", "drug_class"])
            .size()
            .reset_index(name="detection_count")
            .sort_values("collection_year")
        )

    species_by_location = pd.DataFrame()
    if (
        "location" in work.columns
        and work["location"].notna().any()
        and "species" in work.columns
        and work["species"].notna().any()
    ):
        sub = work.loc[work["location"].notna() & work["species"].notna()]
        species_by_location = (
            sub.groupby(["location", "species"])
            .agg(sample_count=("sample_id", "nunique"))
            .reset_index()
        )

    gene_by_location = pd.DataFrame()
    if (
        "location" in work.columns
        and work["location"].notna().any()
        and "gene_symbol" in work.columns
        and work["gene_symbol"].notna().any()
    ):
        top_g = work["gene_symbol"].dropna().astype(str).value_counts().head(12).index
        sub = work.loc[
            work["location"].notna() & work["gene_symbol"].astype(str).isin(top_g)
        ]
        gene_by_location = (
            sub.groupby(["location", "gene_symbol"])
            .size()
            .reset_index(name="detection_count")
        )

    return {
        "eligibility": elig,
        "filtered": work,
        "by_species": by_species,
        "by_year": by_year,
        "by_location": by_location,
        "class_by_year": class_by_year,
        "species_by_location": species_by_location,
        "gene_by_location": gene_by_location,
    }
