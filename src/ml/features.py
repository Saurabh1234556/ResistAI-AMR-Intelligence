"""Modular genomic and metadata feature block engineering with leakage prevention."""

from __future__ import annotations

from typing import Any

import pandas as pd

_FORBIDDEN_PHENOTYPE_TOKENS = (
    "ast_phenotype",
    "binary_label",
    "number_drugs_",
    "mic_",
    "disk_diffusion",
    "resistance_phenotype",
)


def assert_no_phenotype_leakage(columns: list[str]) -> None:
    """Raise ValueError if any genomic feature column name resembles phenotype data."""
    for col in columns:
        low = str(col).lower()
        for tok in _FORBIDDEN_PHENOTYPE_TOKENS:
            if tok in low:
                raise ValueError(
                    f"Potential phenotype leakage detected in feature column '{col}'."
                )


def build_ml_feature_blocks(
    detections_df: pd.DataFrame,
    isolates_df: pd.DataFrame,
    det_class_df: pd.DataFrame,
) -> tuple[dict[str, pd.DataFrame], dict[str, Any]]:
    """Build separated binary genomic feature blocks and metadata features.

    Blocks:
    - ``acq__``: Acquired AMR genes
    - ``mut__``: Point mutations / resistance-associated alleles
    - ``int__``: Intrinsic plus-scope determinants
    - ``fam__``: Gene-family binary indicators
    - ``cls__``: Antimicrobial drug-class binary indicators
    - ``meta__``: Isolate metadata features (kept strictly separate)
    """
    if isolates_df is None or isolates_df.empty:
        return {}, {"total_isolates": 0, "blocks": {}}

    iso_ids = isolates_df["sample_id"].dropna().astype(str).drop_duplicates().tolist()
    if len(iso_ids) != len(isolates_df):
        raise ValueError("Duplicate sample_id values found in isolates_df.")

    cat_map = (
        dict(zip(det_class_df["gene_symbol"], det_class_df["determinant_category"]))
        if det_class_df is not None and not det_class_df.empty
        else {}
    )

    work = detections_df.loc[
        detections_df["sample_id"].astype(str).isin(iso_ids)
        & detections_df["gene_symbol"].notna()
    ].copy()

    def _pivot_binary(sub_df: pd.DataFrame, col: str, prefix: str) -> pd.DataFrame:
        if sub_df.empty or col not in sub_df.columns or sub_df[col].dropna().empty:
            return pd.DataFrame(index=iso_ids)
        dedup = sub_df.drop_duplicates(subset=["sample_id", col])
        mat = pd.crosstab(dedup["sample_id"], dedup[col])
        mat = (mat > 0).astype(int).reindex(iso_ids, fill_value=0)
        mat.columns = [f"{prefix}{c}" for c in mat.columns]
        mat.index.name = "sample_id"
        return mat

    acq_sub = work[work["gene_symbol"].map(cat_map) == "Acquired antimicrobial resistance gene"]
    mut_sub = work[work["gene_symbol"].map(cat_map) == "Point mutation or resistance-associated allele"]
    int_sub = work[work["gene_symbol"].map(cat_map) == "Intrinsic resistance-associated gene"]

    blocks: dict[str, pd.DataFrame] = {
        "acq": _pivot_binary(acq_sub, "gene_symbol", "acq__"),
        "mut": _pivot_binary(mut_sub, "gene_symbol", "mut__"),
        "int": _pivot_binary(int_sub, "gene_symbol", "int__"),
        "fam": _pivot_binary(work, "gene_family", "fam__"),
        "cls": _pivot_binary(work, "drug_class", "cls__"),
    }

    # Separate metadata block (never mixed into genomic blocks silently)
    meta_df = pd.DataFrame(index=iso_ids)
    meta_df.index.name = "sample_id"
    iso_indexed = isolates_df.set_index("sample_id").reindex(iso_ids)
    if "collection_year" in iso_indexed.columns:
        meta_df["meta__collection_year"] = pd.to_numeric(
            iso_indexed["collection_year"], errors="coerce"
        )
    if "country" in iso_indexed.columns:
        meta_df["meta__country"] = (
            iso_indexed["country"].replace({"NA": pd.NA, "NULL": pd.NA, "": pd.NA})
        )
    blocks["meta"] = meta_df

    for bname, bdf in blocks.items():
        if bname != "meta":
            assert_no_phenotype_leakage(list(bdf.columns))

    manifest = {
        "total_isolates": len(iso_ids),
        "blocks": {
            name: {
                "n_features": int(bdf.shape[1]),
                "prefix": f"{name}__",
                "missing_values": int(bdf.isna().sum().sum()),
                "provenance": (
                    "Isolate metadata (kept separate from genomic predictors)"
                    if name == "meta"
                    else "AMRFinderPlus + ReferenceGeneCatalog binary presence/absence"
                ),
            }
            for name, bdf in blocks.items()
        },
    }
    return blocks, manifest
