"""Structured data validation for canonical ResistAI AMR DataFrames."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from src.schema import (
    CANONICAL_COLUMNS,
    FLOAT_COLUMNS,
    INT_COLUMNS,
    Provenance,
)


@dataclass(frozen=True)
class ValidationIssue:
    """Single validation warning or error with affected record count."""

    level: str  # "error" or "warning"
    code: str
    message: str
    affected_count: int = 0
    column: str | None = None


@dataclass
class ValidationResult:
    """Structured validation summary returned without discarding records."""

    is_valid: bool
    total_records: int
    errors: list[ValidationIssue] = field(default_factory=list)
    warnings: list[ValidationIssue] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)

    @property
    def has_warnings(self) -> bool:
        return len(self.warnings) > 0


def validate_amr_dataframe(
    df: pd.DataFrame,
    *,
    expected_provenance: Provenance | str | None = None,
) -> ValidationResult:
    """Validate a canonical AMR DataFrame and report errors and warnings.

    Records are never silently dropped; instead, each check reports how many
    records are affected and why.
    """
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []
    total_records = len(df)

    # 1. Required canonical columns
    missing_cols = [c for c in CANONICAL_COLUMNS if c not in df.columns]
    if missing_cols:
        errors.append(
            ValidationIssue(
                level="error",
                code="MISSING_CANONICAL_COLUMNS",
                message=f"Missing canonical column(s): {', '.join(missing_cols)}.",
                affected_count=total_records,
            )
        )

    # 2. Empty dataset
    if total_records == 0:
        errors.append(
            ValidationIssue(
                level="error",
                code="EMPTY_DATASET",
                message="Dataset contains 0 records.",
                affected_count=0,
            )
        )
        return ValidationResult(
            is_valid=False,
            total_records=0,
            errors=errors,
            warnings=warnings,
            summary={"missing_columns": missing_cols, "duplicate_records": 0},
        )

    # 3. Missing sample IDs
    if "sample_id" in df.columns:
        missing_samples = int(df["sample_id"].isna().sum())
        if missing_samples > 0:
            errors.append(
                ValidationIssue(
                    level="error",
                    code="MISSING_SAMPLE_ID",
                    message=f"{missing_samples} record(s) are missing 'sample_id'.",
                    affected_count=missing_samples,
                    column="sample_id",
                )
            )

    # 4. Missing gene symbols
    if "gene_symbol" in df.columns:
        missing_genes = int(df["gene_symbol"].isna().sum())
        if missing_genes > 0:
            errors.append(
                ValidationIssue(
                    level="error",
                    code="MISSING_GENE_SYMBOL",
                    message=f"{missing_genes} record(s) are missing 'gene_symbol'.",
                    affected_count=missing_genes,
                    column="gene_symbol",
                )
            )

    # 5. Unexpected data types for numeric columns
    for col in INT_COLUMNS:
        if col in df.columns and not (
            pd.api.types.is_integer_dtype(df[col]) or pd.api.types.is_float_dtype(df[col])
        ):
            errors.append(
                ValidationIssue(
                    level="error",
                    code="UNEXPECTED_DTYPE",
                    message=f"Column '{col}' has non-numeric dtype '{df[col].dtype}'.",
                    affected_count=total_records,
                    column=col,
                )
            )

    for col in FLOAT_COLUMNS:
        if col in df.columns and not pd.api.types.is_numeric_dtype(df[col]):
            errors.append(
                ValidationIssue(
                    level="error",
                    code="UNEXPECTED_DTYPE",
                    message=f"Column '{col}' has non-numeric dtype '{df[col].dtype}'.",
                    affected_count=total_records,
                    column=col,
                )
            )

    # 6. Invalid identity or coverage percentages (outside 0..100)
    for col in ("identity_pct", "coverage_pct"):
        if col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
            vals = df[col].dropna()
            invalid_pct = int(((vals < 0) | (vals > 100)).sum())
            if invalid_pct > 0:
                errors.append(
                    ValidationIssue(
                        level="error",
                        code="INVALID_PERCENTAGE",
                        message=f"{invalid_pct} record(s) have '{col}' outside [0, 100].",
                        affected_count=invalid_pct,
                        column=col,
                    )
                )

    # 7. Invalid genomic coordinates
    if {"start", "stop"}.issubset(df.columns) and (
        pd.api.types.is_numeric_dtype(df["start"])
        and pd.api.types.is_numeric_dtype(df["stop"])
    ):
        both_present = df["start"].notna() & df["stop"].notna()
        non_positive = both_present & ((df["start"] <= 0) | (df["stop"] <= 0))
        inverted = both_present & (df["start"] > df["stop"])
        invalid_coords = int((non_positive | inverted).sum())
        if invalid_coords > 0:
            errors.append(
                ValidationIssue(
                    level="error",
                    code="INVALID_COORDINATES",
                    message=(
                        f"{invalid_coords} record(s) have invalid genomic coordinates "
                        "(non-positive or start > stop)."
                    ),
                    affected_count=invalid_coords,
                    column="start",
                )
            )

    # 8. Provenance consistency
    valid_prov_values = {p.value for p in Provenance}
    if "data_source_type" in df.columns:
        prov_series = df["data_source_type"].dropna()
        invalid_prov = int((~prov_series.isin(valid_prov_values)).sum()) + int(
            df["data_source_type"].isna().sum()
        )
        if invalid_prov > 0:
            errors.append(
                ValidationIssue(
                    level="error",
                    code="INVALID_PROVENANCE",
                    message=(
                        f"{invalid_prov} record(s) have missing or unrecognized "
                        "'data_source_type'."
                    ),
                    affected_count=invalid_prov,
                    column="data_source_type",
                )
            )

        if expected_provenance is not None:
            exp_val = (
                expected_provenance.value
                if isinstance(expected_provenance, Provenance)
                else str(expected_provenance)
            )
            mismatched = int((df["data_source_type"].fillna("") != exp_val).sum())
            if mismatched > 0:
                errors.append(
                    ValidationIssue(
                        level="error",
                        code="PROVENANCE_MISMATCH",
                        message=(
                            f"{mismatched} record(s) do not match expected provenance "
                            f"'{exp_val}'."
                        ),
                        affected_count=mismatched,
                        column="data_source_type",
                    )
                )
        elif prov_series.nunique() > 1:
            warnings.append(
                ValidationIssue(
                    level="warning",
                    code="MIXED_PROVENANCE",
                    message=(
                        "Dataset mixes multiple provenance types: "
                        f"{', '.join(sorted(prov_series.unique()))}."
                    ),
                    affected_count=total_records,
                    column="data_source_type",
                )
            )

    # 9. Duplicate records (warning — do not drop)
    dup_subset = [
        c
        for c in ("sample_id", "contig", "start", "stop", "gene_symbol", "detection_method")
        if c in df.columns
    ]
    dup_count = int(df.duplicated(subset=dup_subset or None, keep="first").sum())
    if dup_count > 0:
        warnings.append(
            ValidationIssue(
                level="warning",
                code="DUPLICATE_RECORDS",
                message=(
                    f"{dup_count} potential duplicate record(s) detected on "
                    f"({', '.join(dup_subset)})."
                ),
                affected_count=dup_count,
            )
        )

    # 10. Optional metadata completeness (informational warnings)
    for opt_col in ("species", "collection_year", "location"):
        if opt_col in df.columns and df[opt_col].isna().all():
            warnings.append(
                ValidationIssue(
                    level="warning",
                    code="MISSING_OPTIONAL_METADATA",
                    message=f"Optional column '{opt_col}' is not populated in this dataset.",
                    affected_count=total_records,
                    column=opt_col,
                )
            )

    return ValidationResult(
        is_valid=len(errors) == 0,
        total_records=total_records,
        errors=errors,
        warnings=warnings,
        summary={
            "missing_columns": missing_cols,
            "duplicate_records": dup_count,
            "error_count": len(errors),
            "warning_count": len(warnings),
        },
    )
