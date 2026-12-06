"""Cross-species antimicrobial resistance comparison analytics for ResistAI."""

from __future__ import annotations

from typing import Any, Iterable

import pandas as pd

from src.analytics.summary import assess_dataset_eligibility, filter_amr_records


def compare_species(
    df: pd.DataFrame | None,
    *,
    species_list: Iterable[str] | None = None,
    drug_classes: Iterable[str] | None = None,
    top_n_genes: int = 20,
) -> dict[str, Any]:
    """Compare AMR gene detections, families, and drug classes across species.

    Uses sample-aware prevalence (%) only when multiple unique sample IDs exist;
    otherwise reports raw detection counts without computing sample prevalence.
    """
    elig = assess_dataset_eligibility(df)["species_comparison"]
    if not elig["eligible"] or df is None or df.empty:
        return {
            "eligible": False,
            "reason": elig["reason"],
            "has_multi_sample": elig.get("has_multi_sample", False),
            "filtered": pd.DataFrame(),
            "species_summary": pd.DataFrame(),
            "gene_matrix": pd.DataFrame(),
            "family_by_species": pd.DataFrame(),
            "class_by_species": pd.DataFrame(),
            "mechanism_by_species": pd.DataFrame(),
            "top_genes_by_species": pd.DataFrame(),
        }

    work = df.loc[df["species"].notna()].copy()
    if species_list:
        sel_sp = list(species_list)
        work = work[work["species"].astype(str).isin(sel_sp)]

    work = filter_amr_records(work, drug_classes=drug_classes)
    if work.empty:
        return {
            "eligible": True,
            "reason": "No records match the selected species/class filters.",
            "has_multi_sample": False,
            "filtered": work,
            "species_summary": pd.DataFrame(),
            "gene_matrix": pd.DataFrame(),
            "family_by_species": pd.DataFrame(),
            "class_by_species": pd.DataFrame(),
            "mechanism_by_species": pd.DataFrame(),
            "top_genes_by_species": pd.DataFrame(),
        }

    total_samples = int(work["sample_id"].dropna().nunique()) if "sample_id" in work.columns else 0
    has_multi_sample = total_samples > 1

    # Per-species summary
    agg_spec: dict[str, tuple[str, str]] = {
        "record_count": ("gene_symbol", "count"),
        "unique_genes": ("gene_symbol", "nunique"),
        "unique_drug_classes": ("drug_class", "nunique"),
        "unique_gene_families": ("gene_family", "nunique"),
    }
    if has_multi_sample:
        agg_spec["unique_samples"] = ("sample_id", "nunique")

    species_summary = (
        work.groupby("species", dropna=True)
        .agg(**agg_spec)
        .reset_index()
        .sort_values("record_count", ascending=False)
        .reset_index(drop=True)
    )

    # Top genes matrix across species
    top_genes = work["gene_symbol"].dropna().astype(str).value_counts().head(top_n_genes).index
    gene_sub = work[work["gene_symbol"].astype(str).isin(top_genes)].copy()

    if has_multi_sample:
        # Sample-aware presence count per (gene, species)
        sample_gene = gene_sub.drop_duplicates(subset=["species", "sample_id", "gene_symbol"])
        gene_counts = pd.crosstab(sample_gene["gene_symbol"], sample_gene["species"])
        sp_totals = work.groupby("species")["sample_id"].nunique()
        gene_prevalence = gene_counts.div(sp_totals, axis=1).mul(100.0).round(1)
        gene_matrix = gene_prevalence
    else:
        gene_counts = pd.crosstab(gene_sub["gene_symbol"], gene_sub["species"])
        gene_matrix = gene_counts

    def _category_crosstab(col: str, limit: int = 12) -> pd.DataFrame:
        if col not in work.columns or work[col].dropna().empty:
            return pd.DataFrame()
        top_cats = work[col].dropna().astype(str).value_counts().head(limit).index
        sub = work[work[col].astype(str).isin(top_cats)]
        if sub.empty:
            return pd.DataFrame()
        return (
            sub.groupby(["species", col])
            .size()
            .reset_index(name="count")
            .sort_values(["species", "count"], ascending=[True, False])
        )

    top_genes_by_species = (
        work.groupby(["species", "gene_symbol"])
        .agg(
            detections=("gene_symbol", "count"),
            samples=("sample_id", "nunique"),
        )
        .reset_index()
        .sort_values(["species", "detections"], ascending=[True, False])
        .reset_index(drop=True)
    )

    return {
        "eligible": True,
        "reason": elig["reason"],
        "has_multi_sample": has_multi_sample,
        "filtered": work,
        "species_summary": species_summary,
        "gene_matrix": gene_matrix,
        "gene_sample_counts": gene_counts,
        "family_by_species": _category_crosstab("gene_family"),
        "class_by_species": _category_crosstab("drug_class"),
        "mechanism_by_species": _category_crosstab("resistance_mechanism"),
        "top_genes_by_species": top_genes_by_species,
    }
