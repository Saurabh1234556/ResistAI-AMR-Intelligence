"""Antibiotic resistance profile aggregations for ResistAI."""

from __future__ import annotations

from typing import Iterable

import pandas as pd

from src.analytics.summary import filter_amr_records, top_counts


def build_gene_class_matrix(
    df: pd.DataFrame,
    *,
    top_genes: int = 20,
    top_classes: int = 15,
) -> pd.DataFrame:
    """Compute a gene-by-drug-class detection count matrix."""
    if (
        df is None
        or df.empty
        or "gene_symbol" not in df.columns
        or "drug_class" not in df.columns
    ):
        return pd.DataFrame()

    valid = df.loc[df["gene_symbol"].notna() & df["drug_class"].notna(), ["gene_symbol", "drug_class"]].copy()
    if valid.empty:
        return pd.DataFrame()

    valid["gene_symbol"] = valid["gene_symbol"].astype(str).str.strip()
    valid["drug_class"] = valid["drug_class"].astype(str).str.strip()
    valid = valid[(valid["gene_symbol"] != "") & (valid["drug_class"] != "")]
    if valid.empty:
        return pd.DataFrame()

    top_g = valid["gene_symbol"].value_counts().head(top_genes).index
    top_c = valid["drug_class"].value_counts().head(top_classes).index
    sub = valid[valid["gene_symbol"].isin(top_g) & valid["drug_class"].isin(top_c)]
    if sub.empty:
        return pd.DataFrame()

    return pd.crosstab(sub["gene_symbol"], sub["drug_class"])


def summarize_resistance_profiles(
    df: pd.DataFrame,
    *,
    drug_classes: Iterable[str] | None = None,
    mechanisms: Iterable[str] | None = None,
    gene_families: Iterable[str] | None = None,
    detection_methods: Iterable[str] | None = None,
    top_n: int = 20,
) -> dict[str, pd.DataFrame]:
    """Generate resistance profile summaries from canonical AMR records."""
    filtered = filter_amr_records(
        df,
        drug_classes=drug_classes,
        mechanisms=mechanisms,
        gene_families=gene_families,
        detection_methods=detection_methods,
    )

    return {
        "filtered": filtered,
        "by_drug_class": top_counts(filtered, "drug_class", top_n=top_n),
        "by_mechanism": top_counts(filtered, "resistance_mechanism", top_n=top_n),
        "by_gene_family": top_counts(filtered, "gene_family", top_n=top_n),
        "by_detection_method": top_counts(filtered, "detection_method", top_n=top_n),
        "gene_class_matrix": build_gene_class_matrix(filtered),
    }
