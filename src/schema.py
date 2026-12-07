"""Canonical AMR data schema, provenance tracking, and normalization utilities."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Iterable

import pandas as pd


class Provenance(str, Enum):
    """Data provenance categories required across all ResistAI records."""

    PUBLISHED = "Published Reference"
    NCBI_SURVEILLANCE = "NCBI Pathogen Detection — Published Surveillance Data"
    UPLOADED = "User Uploaded"
    SYNTHETIC = "Synthetic Demonstration"


class ParserError(ValueError):
    """Raised when an input file cannot be parsed or fails schema validation."""


CANONICAL_COLUMNS: tuple[str, ...] = (
    "sample_id",
    "species",
    "contig",
    "protein_id",
    "start",
    "stop",
    "strand",
    "gene_symbol",
    "gene_name",
    "gene_family",
    "element_type",
    "element_subtype",
    "drug_class",
    "drug_subclass",
    "antibiotic",
    "resistance_mechanism",
    "detection_method",
    "confidence_tier",
    "identity_pct",
    "coverage_pct",
    "bit_score",
    "pass_bit_score",
    "mutations",
    "reference_accession",
    "collection_year",
    "location",
    "source_tool",
    "source_file",
    "data_source_type",
)

INT_COLUMNS: tuple[str, ...] = ("start", "stop", "collection_year")
FLOAT_COLUMNS: tuple[str, ...] = (
    "identity_pct",
    "coverage_pct",
    "bit_score",
    "pass_bit_score",
)
_NA_STRINGS = {"", "na", "n/a", "nan", "none", "null", "n.a."}


def coerce_provenance(value: Provenance | str) -> Provenance:
    """Validate and convert a string or Provenance enum into a Provenance value."""
    if isinstance(value, Provenance):
        return value
    for member in Provenance:
        if value == member.value or value == member.name:
            return member
    valid = ", ".join(m.value for m in Provenance)
    raise ParserError(f"Invalid provenance '{value}'. Expected one of: {valid}.")


def clean_string_series(series: pd.Series) -> pd.Series:
    """Normalize string values, converting empty/NA-like placeholders to pd.NA."""
    cleaned = series.astype("string").str.strip()
    mask = cleaned.isna() | cleaned.str.lower().isin(_NA_STRINGS)
    return cleaned.mask(mask, pd.NA)


def infer_sample_id(source_file: str | Path | None, fallback: str = "sample_1") -> str:
    """Derive a clean sample identifier from a file path or fallback label."""
    if not source_file:
        return fallback
    name = Path(str(source_file)).name
    for suffix in (".tsv", ".csv", ".txt", ".json", ".expected"):
        if name.lower().endswith(suffix):
            name = name[: -len(suffix)]
            break
    return name or fallback


def validate_required_columns(
    columns: Iterable[str],
    required: Iterable[str],
    context: str,
) -> None:
    """Raise ParserError if any required column is missing."""
    col_set = set(columns)
    missing = [col for col in required if col not in col_set]
    if missing:
        raise ParserError(
            f"{context}: missing required column(s): {', '.join(missing)}. "
            f"Found columns: {', '.join(columns)}"
        )


def normalize_dataframe(
    df: pd.DataFrame,
    *,
    source_tool: str,
    source_file: str | Path | None = None,
    provenance: Provenance | str = Provenance.UPLOADED,
    default_sample_id: str | None = None,
) -> pd.DataFrame:
    """Normalize a parsed AMR DataFrame into the canonical ResistAI schema.

    Ensures all canonical columns exist, coerces numeric types safely,
    normalizes NA placeholders, and attaches provenance metadata to every row.
    """
    prov = coerce_provenance(provenance)
    out = df.copy()

    for col in CANONICAL_COLUMNS:
        if col not in out.columns:
            out[col] = pd.NA

    for col in INT_COLUMNS:
        out[col] = pd.to_numeric(out[col], errors="coerce").astype("Int64")

    for col in FLOAT_COLUMNS:
        out[col] = pd.to_numeric(out[col], errors="coerce").astype("float64")

    string_cols = [
        c for c in CANONICAL_COLUMNS if c not in INT_COLUMNS and c not in FLOAT_COLUMNS
    ]
    for col in string_cols:
        out[col] = clean_string_series(out[col])

    sample_fallback = default_sample_id or infer_sample_id(source_file)
    out["sample_id"] = out["sample_id"].fillna(sample_fallback)
    out["source_tool"] = source_tool
    out["source_file"] = Path(str(source_file)).name if source_file else "in_memory"
    out["data_source_type"] = prov.value

    return out.loc[:, list(CANONICAL_COLUMNS)].reset_index(drop=True)
