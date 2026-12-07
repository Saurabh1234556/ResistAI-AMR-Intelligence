"""15-point validation suite for the processed NCBI E. coli AMR cohort."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

from src.schema import Provenance

_ASM_PATTERN = re.compile(r"^GC[AF]_\d+\.\d+$")
_BIOSAMPLE_PATTERN = re.compile(r"^SAM[END][A-Z]?\d+$")


def validate_ecoli_cohort(
    isolates_df: pd.DataFrame,
    detections_df: pd.DataFrame,
    matrix_df: pd.DataFrame,
    *,
    target_count: int = 500,
    expected_provenance: str = Provenance.PUBLISHED.value,
    raw_record_count: int | None = None,
    candidate_count: int | None = None,
    excluded_count: int | None = None,
) -> dict[str, Any]:
    """Run all 15 Phase F validation checks and return a structured report."""
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    def _err(code: str, msg: str, count: int = 0) -> None:
        errors.append({"code": code, "message": msg, "affected_count": count})

    def _warn(code: str, msg: str, count: int = 0) -> None:
        warnings.append({"code": code, "message": msg, "affected_count": count})

    # 1. All selected isolates are Escherichia coli
    if isolates_df.empty:
        _err("EMPTY_ISOLATES", "Selected isolates table is empty.")
    else:
        non_ecoli = int((isolates_df["species"].astype(str) != "Escherichia coli").sum())
        if non_ecoli > 0:
            _err("NON_ECOLI_ISOLATES", f"{non_ecoli} isolate(s) are not Escherichia coli.", non_ecoli)

    # 2. Target cohort size is not exceeded
    if len(isolates_df) > target_count:
        _err("TARGET_EXCEEDED", f"Selected {len(isolates_df)} isolates > target {target_count}.", len(isolates_df))

    # 3. No duplicate selected isolate IDs
    dup_iso = int(isolates_df["sample_id"].duplicated().sum()) if not isolates_df.empty else 0
    if dup_iso > 0:
        _err("DUPLICATE_ISOLATE_IDS", f"{dup_iso} duplicate isolate ID(s) in isolates table.", dup_iso)

    # 4 & 5. AMR detections map to selected isolates & no orphan detections
    iso_ids = set(isolates_df["sample_id"].dropna().astype(str))
    det_ids = set(detections_df["sample_id"].dropna().astype(str)) if not detections_df.empty else set()
    orphans = det_ids - iso_ids
    if orphans:
        orphan_rows = int(detections_df["sample_id"].astype(str).isin(orphans).sum())
        _err("ORPHAN_DETECTIONS", f"{orphan_rows} detection(s) reference unselected isolates.", orphan_rows)

    # 6. Every detection has a usable gene symbol
    if detections_df.empty:
        _err("EMPTY_DETECTIONS", "AMR detections table is empty.")
    else:
        missing_gene = int(detections_df["gene_symbol"].isna().sum())
        if missing_gene > 0:
            _err("MISSING_GENE_SYMBOL", f"{missing_gene} detection(s) lack gene_symbol.", missing_gene)

    # 7. Duplicate isolate-gene detections identified (warning, not silently dropped)
    dup_iso_gene = (
        int(detections_df.duplicated(subset=["sample_id", "gene_symbol"]).sum())
        if not detections_df.empty
        else 0
    )
    if dup_iso_gene > 0:
        _warn(
            "DUPLICATE_ISOLATE_GENE",
            f"{dup_iso_gene} intra-isolate duplicate gene detection(s) collapsed in binary matrix.",
            dup_iso_gene,
        )

    # 8. Collection-year values valid when populated
    if "collection_year" in isolates_df.columns:
        yrs = pd.to_numeric(isolates_df["collection_year"], errors="coerce").dropna()
        bad_yrs = int(((yrs < 1900) | (yrs > 2030)).sum())
        if bad_yrs > 0:
            _err("INVALID_COLLECTION_YEAR", f"{bad_yrs} collection_year value(s) out of [1900, 2030].", bad_yrs)

    # 9. Identity and coverage percentages in [0, 100] when populated
    for pct_col in ("sequence_identity", "coverage"):
        if pct_col in detections_df.columns:
            vals = pd.to_numeric(detections_df[pct_col], errors="coerce").dropna()
            bad_pct = int(((vals < 0) | (vals > 100)).sum())
            if bad_pct > 0:
                _err("INVALID_PERCENTAGE", f"{bad_pct} '{pct_col}' value(s) outside [0, 100].", bad_pct)

    # 10. Assembly and BioSample accessions preserved accurately when populated
    if "assembly_accession" in isolates_df.columns:
        asms = isolates_df["assembly_accession"].dropna().astype(str)
        bad_asm = int((~asms.str.match(_ASM_PATTERN)).sum())
        if bad_asm > 0:
            _err("INVALID_ASSEMBLY_ACCESSION", f"{bad_asm} malformed assembly accession(s).", bad_asm)
    if "biosample_accession" in isolates_df.columns:
        bios = isolates_df["biosample_accession"].dropna().astype(str)
        bad_bio = int((~bios.str.match(_BIOSAMPLE_PATTERN)).sum())
        if bad_bio > 0:
            _err("INVALID_BIOSAMPLE_ACCESSION", f"{bad_bio} malformed BioSample accession(s).", bad_bio)

    # 11. AMRFinderPlus and reference database version fields preserved
    for ver_col in ("amrfinderplus_version", "refgene_db_version"):
        if ver_col not in isolates_df.columns or isolates_df[ver_col].isna().all():
            _warn("MISSING_PIPELINE_VERSION", f"Column '{ver_col}' is completely unpopulated.")

    # 12. Raw and processed record counts reconcile
    if (
        raw_record_count is not None
        and candidate_count is not None
        and excluded_count is not None
        and (candidate_count + excluded_count != raw_record_count)
    ):
        _err(
            "COUNT_RECONCILIATION_MISMATCH",
            f"candidate ({candidate_count}) + excluded ({excluded_count}) != raw ({raw_record_count}).",
        )

    # 13 & 14. Matrix dimensions match selected isolates & unique genes, strictly binary
    unique_genes = int(detections_df["gene_symbol"].dropna().nunique()) if not detections_df.empty else 0
    if matrix_df.shape != (len(isolates_df), unique_genes):
        _err(
            "MATRIX_DIMENSION_MISMATCH",
            f"Matrix shape {matrix_df.shape} != ({len(isolates_df)}, {unique_genes}).",
        )
    if not matrix_df.empty:
        unique_vals = set(np.unique(matrix_df.to_numpy()))
        if not unique_vals.issubset({0, 1}):
            _err("NON_BINARY_MATRIX", f"Matrix contains non-binary values: {sorted(unique_vals)}.")

    # 15. Provenance is consistent
    if not detections_df.empty:
        bad_prov = int((detections_df["provenance"].astype(str) != expected_provenance).sum())
        if bad_prov > 0:
            _err("PROVENANCE_INCONSISTENCY", f"{bad_prov} row(s) do not match '{expected_provenance}'.", bad_prov)

    return {
        "is_valid": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "metrics": {
            "selected_isolates": int(len(isolates_df)),
            "amr_detections": int(len(detections_df)),
            "unique_genes": unique_genes,
            "matrix_shape": list(matrix_df.shape),
            "duplicate_isolate_gene_detections": dup_iso_gene,
        },
    }
