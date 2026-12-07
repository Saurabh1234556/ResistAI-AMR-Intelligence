"""ML dataset validation checks for labels, features, alignment, and leakage."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.ml.ast_harmonization import parse_mic_value
from src.ml.features import assert_no_phenotype_leakage

_ALLOWED_INTERP = {
    "Resistant",
    "Susceptible",
    "Intermediate",
    "Susceptible-Dose Dependent",
    "Non-Susceptible",
    "Not Determined",
    "Missing",
    "Conflicting",
    "Unresolved",
}


def validate_ml_dataset(
    features_df: pd.DataFrame,
    ast_df: pd.DataFrame,
    *,
    provenance: str | None = None,
    min_class_count: int = 20,
) -> dict[str, Any]:
    """Run all Phase 3.1 ML dataset validation checks without silently dropping records."""
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    def _err(code: str, msg: str, count: int = 0) -> None:
        errors.append({"code": code, "message": msg, "affected_count": count})

    def _warn(code: str, msg: str, count: int = 0) -> None:
        warnings.append({"code": code, "message": msg, "affected_count": count})

    # 1. Provenance
    if not provenance or not str(provenance).strip():
        _err("MISSING_PROVENANCE", "Dataset provenance label is missing.")

    # 2. Duplicate samples in features
    if features_df is None or features_df.empty:
        _err("EMPTY_FEATURES", "Feature matrix is empty.")
    else:
        dup_samples = int(features_df.index.duplicated().sum())
        if dup_samples > 0:
            _err("DUPLICATE_FEATURE_SAMPLES", f"{dup_samples} duplicate sample IDs in features.", dup_samples)

        # Empty / all-zero or all-NA feature columns
        empty_cols = [
            c
            for c in features_df.columns
            if features_df[c].isna().all()
            or (pd.api.types.is_numeric_dtype(features_df[c]) and (features_df[c].fillna(0) == 0).all())
        ]
        if empty_cols:
            _warn(
                "EMPTY_FEATURE_COLUMNS",
                f"{len(empty_cols)} feature column(s) have zero variance / all zeros.",
                len(empty_cols),
            )
        try:
            assert_no_phenotype_leakage(list(features_df.columns))
        except ValueError as exc:
            _err("PHENOTYPE_LEAKAGE", str(exc))

    # 3. AST label checks
    if ast_df is None or ast_df.empty:
        _err("EMPTY_AST_LABELS", "Harmonized AST table is empty.")
    else:
        # Missing labels
        missing_lbl = int(ast_df["binary_label"].isna().sum())
        if missing_lbl > 0:
            _warn(
                "NON_BINARY_OR_MISSING_LABELS",
                f"{missing_lbl} AST record(s) have missing/excluded binary_label (ND, Intermediate, Conflicting, or Unresolved).",
                missing_lbl,
            )

        # Invalid phenotype categories
        bad_interp = int((~ast_df["ast_interpretation"].isin(_ALLOWED_INTERP)).sum())
        if bad_interp > 0:
            _err("INVALID_PHENOTYPE_CATEGORY", f"{bad_interp} unrecognized AST interpretation(s).", bad_interp)

        # Invalid MIC values
        if "original_mic_value" in ast_df.columns:
            bad_mics = sum(
                1 for v in ast_df["original_mic_value"] if not parse_mic_value(v)[2]
            )
            if bad_mics > 0:
                _err("INVALID_MIC_VALUE", f"{bad_mics} malformed or non-positive MIC value(s).", bad_mics)

        # Inconsistent antibiotic names (un-normalized uppercase/whitespace)
        abx = ast_df["normalized_antibiotic"].dropna().astype(str)
        inconsistent_abx = int((abx != abx.str.strip().str.lower()).sum())
        if inconsistent_abx > 0:
            _err("INCONSISTENT_ANTIBIOTIC_NAMES", f"{inconsistent_abx} un-normalized antibiotic name(s).", inconsistent_abx)

        # Feature / label alignment
        if features_df is not None and not features_df.empty:
            feat_ids = set(features_df.index.astype(str))
            ast_ids = set(ast_df["isolate_id"].dropna().astype(str))
            unaligned = ast_ids - feat_ids
            if unaligned:
                _err(
                    "FEATURE_LABEL_MISALIGNMENT",
                    f"{len(unaligned)} AST isolate ID(s) do not appear in feature matrix.",
                    len(unaligned),
                )

        # Class imbalance check per antibiotic on usable binary labels
        usable = ast_df[ast_df["binary_label"].notna()]
        for drug, grp in usable.groupby("normalized_antibiotic"):
            vc = grp["binary_label"].value_counts()
            pos = int(vc.get(1, 0))
            neg = int(vc.get(0, 0))
            if pos < min_class_count or neg < min_class_count:
                _warn(
                    "CLASS_IMBALANCE",
                    f"Antibiotic '{drug}' has low minority class count (R={pos}, S={neg}).",
                    len(grp),
                )

    return {
        "is_valid": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
    }
