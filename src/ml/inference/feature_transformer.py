"""Deterministic genomic feature transformation and column-order alignment."""

from __future__ import annotations

import pandas as pd

from src.ml.inference.feature_validator import (
    validate_amrfinder_annotations,
    validate_engineered_feature_matrix,
)
from src.ml.inference.prediction_schema import InputValidationReport


def transform_engineered_matrix(
    df: pd.DataFrame,
    required_features: list[str],
    *,
    allow_missing_as_zero: bool = False,
    reject_unexpected: bool = False,
) -> tuple[pd.DataFrame, InputValidationReport]:
    """Validate and align an engineered feature matrix to the exact training column order."""
    report = validate_engineered_feature_matrix(
        df,
        required_features,
        allow_missing_as_zero=allow_missing_as_zero,
        reject_unexpected=reject_unexpected,
    )
    if not report.is_valid:
        raise ValueError("Input validation failed: " + "; ".join(report.errors))

    work = df.copy()
    if "sample_id" in work.columns:
        work["sample_id"] = work["sample_id"].astype(str)
        work = work.set_index("sample_id")
    else:
        work.index = work.index.astype(str)
        work.index.name = "sample_id"

    aligned = work.reindex(columns=required_features, fill_value=0).astype(int)
    return aligned, report


def transform_amrfinder_annotations(
    df: pd.DataFrame,
    required_features: list[str],
    *,
    catalog_lookup: dict[str, dict[str, str]] | None = None,
) -> tuple[pd.DataFrame, InputValidationReport]:
    """Map raw AMRFinderPlus-style annotation rows into the exact training feature schema.

    Only features present in ``required_features`` are populated; unmapped symbols are
    logged as warnings in the validation report.
    """
    has_cat = bool(catalog_lookup)
    report = validate_amrfinder_annotations(df, required_features, has_catalog_fallback=has_cat)
    if not report.is_valid:
        raise ValueError("AMRFinderPlus validation failed: " + "; ".join(report.errors))

    col_map = {str(c).strip().lower(): c for c in df.columns}
    s_col = col_map.get("sample_id") or col_map.get("name") or col_map.get("isolate_id")
    g_col = col_map.get("gene_symbol") or col_map.get("element symbol") or col_map.get("element_symbol")
    sub_col = col_map.get("element subtype") or col_map.get("subtype") or col_map.get("element_subtype")
    fam_col = col_map.get("hierarchy node") or col_map.get("gene_family")
    cls_col = col_map.get("class") or col_map.get("drug_class")

    sample_ids = df[s_col].astype(str).drop_duplicates().tolist()
    mat = pd.DataFrame(0, index=sample_ids, columns=required_features, dtype=int)
    mat.index.name = "sample_id"
    req_set = set(required_features)
    req_ci = {f.lower(): f for f in required_features}

    unmapped: set[str] = set()
    matched_cols: set[str] = set()

    for _, row in df.iterrows():
        sid = str(row[s_col]).strip()
        sym = str(row[g_col]).strip()
        subtype = str(row[sub_col]).strip().upper() if sub_col and pd.notna(row[sub_col]) else ""

        candidates: list[str] = []
        if subtype == "POINT":
            candidates.append(f"mut__{sym}")
        else:
            candidates.extend([f"acq__{sym}", f"int__{sym}"])

        fam_val = str(row[fam_col]).strip() if fam_col and pd.notna(row[fam_col]) else ""
        cls_val = str(row[cls_col]).strip().upper() if cls_col and pd.notna(row[cls_col]) else ""

        if catalog_lookup and (not fam_val or not cls_val):
            hit = catalog_lookup.get(sym) or catalog_lookup.get(sym.lower())
            if hit is None and subtype == "POINT" and "_" in sym:
                gp = sym.split("_", 1)[0]
                hit = catalog_lookup.get(gp) or catalog_lookup.get(gp.lower())
            if hit:
                if not fam_val and hit.get("gene_family"):
                    fam_val = hit["gene_family"]
                if not cls_val and hit.get("amr_class"):
                    cls_val = hit["amr_class"].strip().upper()

        if fam_val:
            candidates.append(f"fam__{fam_val}")
        if cls_val:
            candidates.append(f"cls__{cls_val}")

        hit_any = False
        for cand in candidates:
            target_col = cand if cand in req_set else req_ci.get(cand.lower())
            if target_col is not None:
                mat.loc[sid, target_col] = 1
                matched_cols.add(target_col)
                hit_any = True
        if not hit_any and sym:
            unmapped.add(sym)

    warnings = list(report.warnings)
    if unmapped:
        warnings.append(
            f"{len(unmapped)} AMRFinderPlus symbols were not in the model vocabulary (first 5: {sorted(unmapped)[:5]})."
        )

    updated_report = report.model_copy(
        update={
            "n_samples": len(sample_ids),
            "n_matched_features": len(matched_cols),
            "warnings": warnings,
        }
    )
    return mat, updated_report
