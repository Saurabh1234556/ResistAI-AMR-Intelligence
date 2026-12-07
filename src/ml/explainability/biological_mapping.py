"""Biological category and ReferenceGeneCatalog annotation mapping for ML features."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

FEATURE_CATEGORY_LABELS: dict[str, str] = {
    "acq__": "Acquired AMR gene",
    "mut__": "Point mutation",
    "int__": "Intrinsic determinant",
    "fam__": "Gene family",
    "cls__": "Drug class",
}

DEFAULT_CATALOG_PATH = Path("data/external/ncbi_pathogen_detection/raw/ReferenceGeneCatalog.txt")


def classify_feature_category(feature_name: str) -> tuple[str, str, str]:
    """Return (prefix, human_category, raw_symbol) for a genomic ML feature name."""
    name = str(feature_name)
    for prefix, label in FEATURE_CATEGORY_LABELS.items():
        if name.startswith(prefix):
            return prefix, label, name[len(prefix) :]
    return "other", "Other", name


def load_reference_gene_catalog(
    catalog_path: str | Path = DEFAULT_CATALOG_PATH,
) -> dict[str, dict[str, str]]:
    """Load ReferenceGeneCatalog.txt into a lookup dictionary keyed by symbol/family.

    Returns an empty dictionary gracefully if the catalog file is unavailable.
    """
    path = Path(catalog_path)
    if not path.is_file():
        return {}

    usecols = ["allele", "gene_family", "product_name", "type", "subtype", "class", "subclass"]
    df = pd.read_csv(path, sep="\t", usecols=usecols, dtype=str, keep_default_na=False)

    lookup: dict[str, dict[str, str]] = {}
    for _, row in df.iterrows():
        rec = {
            "product_name": row["product_name"],
            "gene_family": row["gene_family"],
            "element_type": row["type"],
            "element_subtype": row["subtype"],
            "amr_class": row["class"],
            "amr_subclass": row["subclass"],
        }
        allele = row["allele"].strip()
        fam = row["gene_family"].strip()
        if allele and allele not in lookup:
            lookup[allele] = {**rec, "match_key": "allele"}
        if fam and fam not in lookup:
            lookup[fam] = {**rec, "match_key": "gene_family"}
        if allele and allele.lower() not in lookup:
            lookup[allele.lower()] = {**rec, "match_key": "allele_ci"}
        if fam and fam.lower() not in lookup:
            lookup[fam.lower()] = {**rec, "match_key": "gene_family_ci"}
    return lookup


def _interpretation_note(prefix: str) -> str:
    if prefix in {"acq__", "mut__"}:
        return (
            "Predictive statistical association from AMRFinderPlus determinant; "
            "requires microbiological/mechanistic verification rather than causal inference from SHAP alone."
        )
    if prefix == "int__":
        return (
            "Intrinsic determinant; predictive contribution may reflect baseline chromosomal background "
            "or BioProject lineage correlation."
        )
    if prefix == "fam__":
        return (
            "Aggregated AMRFinderPlus gene-family count; reduces allelic sparsity but merges distinct "
            "phenotypic variants."
        )
    if prefix == "cls__":
        return (
            "AMRFinderPlus curated determinant-to-drug-class aggregation (genotype-derived annotation); "
            "reflects ontology-level grouping rather than direct causal mechanism."
        )
    return "Unclassified feature."


def annotate_features_with_catalog(
    feature_names: list[str],
    catalog_lookup: dict[str, dict[str, str]] | None = None,
) -> pd.DataFrame:
    """Map ML feature names to biological categories and ReferenceGeneCatalog metadata."""
    lookup = catalog_lookup if catalog_lookup is not None else {}
    rows: list[dict[str, Any]] = []

    for feat in feature_names:
        prefix, category, raw_sym = classify_feature_category(feat)
        hit = lookup.get(raw_sym) or lookup.get(raw_sym.lower())
        if hit is None and prefix == "mut__" and "_" in raw_sym:
            # Mutation features are often formatted as <gene>_<AAchange>, e.g. gyrA_S83L
            gene_part = raw_sym.split("_", 1)[0]
            hit = lookup.get(gene_part) or lookup.get(gene_part.lower())

        rows.append(
            {
                "feature_name": feat,
                "feature_prefix": prefix,
                "feature_category": category,
                "raw_symbol": raw_sym,
                "catalog_matched": hit is not None,
                "match_key": hit["match_key"] if hit else "unmatched",
                "product_name": hit["product_name"] if hit else "",
                "gene_family": hit["gene_family"] if hit else "",
                "element_type": hit["element_type"] if hit else "",
                "element_subtype": hit["element_subtype"] if hit else "",
                "amr_class": hit["amr_class"] if hit else (raw_sym if prefix == "cls__" else ""),
                "amr_subclass": hit["amr_subclass"] if hit else "",
                "interpretation_caveat": _interpretation_note(prefix),
            }
        )
    return pd.DataFrame(rows)
