"""Strict input schema and leakage validation for ResistAI ML inference."""

from __future__ import annotations

import pandas as pd

from src.ml.features import assert_no_phenotype_leakage
from src.ml.inference.prediction_schema import InputValidationReport

_EXTRA_FORBIDDEN_TOKENS: tuple[str, ...] = (
    "meta__",
    "ast_interpretation",
    "ast_phenotype",
    "phenotype",
    "susceptib",
    "bioproject",
    "mic_value",
    "outcome",
    "target_label",
)

SUPPORTED_AMRFINDER_TYPES: set[str] = {"AMR", "POINT", ""}


def check_no_leakage_or_metadata(columns: list[str]) -> list[str]:
    """Return error messages if any column resembles phenotype, outcome, or metadata."""
    errors: list[str] = []
    try:
        assert_no_phenotype_leakage(columns)
    except ValueError as exc:
        errors.append(str(exc))

    for col in columns:
        low = str(col).strip().lower()
        for tok in _EXTRA_FORBIDDEN_TOKENS:
            if tok in low:
                errors.append(
                    f"Forbidden metadata or phenotype-like column '{col}' is not permitted in predictors."
                )
                break
    return errors


def validate_engineered_feature_matrix(
    df: pd.DataFrame,
    required_features: list[str],
    *,
    allow_missing_as_zero: bool = False,
    reject_unexpected: bool = False,
) -> InputValidationReport:
    """Validate an engineered binary genomic feature matrix against a model schema."""
    errors: list[str] = []
    warnings: list[str] = []

    if df is None or df.empty:
        return InputValidationReport(
            is_valid=False,
            input_format="engineered_matrix",
            n_samples=0,
            n_matched_features=0,
            n_required_features=len(required_features),
            errors=["Input feature matrix is empty."],
        )

    # Check sample_id uniqueness (index or sample_id column)
    if "sample_id" in df.columns:
        sample_ids = df["sample_id"].astype(str)
        feat_cols = [c for c in df.columns if c != "sample_id"]
    else:
        sample_ids = df.index.astype(str)
        feat_cols = list(df.columns)

    if sample_ids.isna().any() or (sample_ids.str.strip() == "").any():
        errors.append("Empty or null sample_id values detected.")
    dup_count = int(sample_ids.duplicated().sum())
    if dup_count > 0:
        errors.append(f"Duplicate sample_id values detected ({dup_count} duplicate rows).")

    errors.extend(check_no_leakage_or_metadata(feat_cols))

    req_set = set(required_features)
    got_set = set(feat_cols)
    missing = sorted(req_set - got_set)
    unexpected = sorted(got_set - req_set)
    matched = sorted(req_set & got_set)

    if missing:
        msg = f"Missing {len(missing)} required features (first 5: {missing[:5]})."
        if allow_missing_as_zero:
            warnings.append(msg + " Missing features will be zero-filled (0 = absent).")
        else:
            errors.append(msg)

    if unexpected:
        msg = f"Found {len(unexpected)} unexpected features not in model schema (first 5: {unexpected[:5]})."
        if reject_unexpected:
            errors.append(msg)
        else:
            warnings.append(msg + " Unexpected features will be ignored.")

    # Validate values in matched columns: no NaNs, strictly binary {0, 1}
    if matched:
        sub = df[matched]
        na_count = int(sub.isna().sum().sum())
        if na_count > 0:
            errors.append(f"Input contains {na_count} missing/NaN values across matched genomic features.")
        else:
            num = sub.apply(pd.to_numeric, errors="coerce")
            non_num = int(num.isna().sum().sum())
            if non_num > 0:
                errors.append(f"Input contains {non_num} non-numeric values in genomic features.")
            else:
                invalid_mask = ~num.isin([0, 1])
                invalid_count = int(invalid_mask.sum().sum())
                if invalid_count > 0:
                    errors.append(
                        f"Input contains {invalid_count} non-binary values; genomic features must be 0 or 1."
                    )

    return InputValidationReport(
        is_valid=len(errors) == 0,
        input_format="engineered_matrix",
        n_samples=int(len(df)),
        n_matched_features=len(matched),
        n_required_features=len(required_features),
        missing_features=missing,
        unexpected_features=unexpected,
        errors=errors,
        warnings=warnings,
    )


def validate_amrfinder_annotations(
    df: pd.DataFrame,
    required_features: list[str],
    *,
    has_catalog_fallback: bool = False,
) -> InputValidationReport:
    """Validate raw AMRFinderPlus-style annotation rows before feature mapping."""
    errors: list[str] = []
    warnings: list[str] = []

    if df is None or df.empty:
        return InputValidationReport(
            is_valid=False,
            input_format="amrfinder_annotations",
            n_samples=0,
            n_matched_features=0,
            n_required_features=len(required_features),
            errors=["AMRFinderPlus annotation table is empty."],
        )

    errors.extend(check_no_leakage_or_metadata(list(df.columns)))

    col_map = {str(c).strip().lower(): c for c in df.columns}
    s_col = col_map.get("sample_id") or col_map.get("name") or col_map.get("isolate_id")
    g_col = col_map.get("gene_symbol") or col_map.get("element symbol") or col_map.get("element_symbol")
    fam_col = col_map.get("hierarchy node") or col_map.get("gene_family")
    cls_col = col_map.get("class") or col_map.get("drug_class")

    if s_col is None:
        errors.append("Missing sample identifier column ('sample_id' or 'Name').")
    elif df[s_col].isna().any() or (df[s_col].astype(str).str.strip() == "").any():
        errors.append("AMRFinderPlus annotation table contains empty or null sample_id values.")

    if g_col is None:
        errors.append("Missing gene/allele column ('gene_symbol' or 'Element symbol').")
    elif df[g_col].isna().any() or (df[g_col].astype(str).str.strip() == "").any():
        errors.append("AMRFinderPlus annotation table contains empty or null gene_symbol values.")

    # Reject if model requires fam__ or cls__ features that cannot be reconstructed
    needs_fam = any(f.startswith("fam__") for f in required_features)
    needs_cls = any(f.startswith("cls__") for f in required_features)
    if needs_fam and fam_col is None and not has_catalog_fallback:
        errors.append(
            "Model requires gene-family (fam__*) features, but 'Hierarchy node'/'gene_family' column is missing and no ReferenceGeneCatalog fallback is available."
        )
    if needs_cls and cls_col is None and not has_catalog_fallback:
        errors.append(
            "Model requires drug-class (cls__*) features, but 'Class'/'drug_class' column is missing and no ReferenceGeneCatalog fallback is available."
        )

    type_col = col_map.get("element type") or col_map.get("type") or col_map.get("element_type")
    if type_col is not None:
        observed_types = {str(v).strip().upper() for v in df[type_col].dropna().unique()}
        unsupported = sorted(observed_types - SUPPORTED_AMRFINDER_TYPES)
        if unsupported:
            errors.append(
                f"Unsupported AMRFinderPlus annotation categories: {unsupported}. "
                f"Only {sorted(t for t in SUPPORTED_AMRFINDER_TYPES if t)} are supported."
            )

    n_samples = int(df[s_col].astype(str).nunique()) if s_col is not None and not df[s_col].isna().any() else 0

    return InputValidationReport(
        is_valid=len(errors) == 0,
        input_format="amrfinder_annotations",
        n_samples=n_samples,
        n_matched_features=0,
        n_required_features=len(required_features),
        errors=errors,
        warnings=warnings,
    )
