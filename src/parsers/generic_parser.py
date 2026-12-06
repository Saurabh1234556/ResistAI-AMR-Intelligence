"""Generic CSV/TSV parser with column alias normalization and custom mapping."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import IO

import pandas as pd

from src.schema import (
    CANONICAL_COLUMNS,
    ParserError,
    Provenance,
    normalize_dataframe,
    validate_required_columns,
)

# Lowercase, underscore-normalized aliases for flexible community CSV/TSV ingestion.
_GENERIC_ALIASES: dict[str, str] = {
    "sample": "sample_id",
    "sample_id": "sample_id",
    "isolate": "sample_id",
    "isolate_id": "sample_id",
    "genome": "sample_id",
    "genome_id": "sample_id",
    "species": "species",
    "organism": "species",
    "taxon": "species",
    "contig": "contig",
    "contig_id": "contig",
    "sequence": "contig",
    "protein_id": "protein_id",
    "start": "start",
    "stop": "stop",
    "end": "stop",
    "strand": "strand",
    "gene": "gene_symbol",
    "arg": "gene_symbol",
    "amr_gene": "gene_symbol",
    "gene_symbol": "gene_symbol",
    "element_symbol": "gene_symbol",
    "gene_name": "gene_name",
    "element_name": "gene_name",
    "gene_family": "gene_family",
    "amr_gene_family": "gene_family",
    "type": "element_type",
    "element_type": "element_type",
    "subtype": "element_subtype",
    "element_subtype": "element_subtype",
    "class": "drug_class",
    "drug_class": "drug_class",
    "antibiotic_class": "drug_class",
    "subclass": "drug_subclass",
    "drug_subclass": "drug_subclass",
    "antibiotic": "antibiotic",
    "drug": "antibiotic",
    "resistance_mechanism": "resistance_mechanism",
    "mechanism": "resistance_mechanism",
    "method": "detection_method",
    "detection_method": "detection_method",
    "confidence_tier": "confidence_tier",
    "cutoff": "confidence_tier",
    "cut_off": "confidence_tier",
    "identity": "identity_pct",
    "identity_pct": "identity_pct",
    "percent_identity": "identity_pct",
    "%_identity": "identity_pct",
    "coverage": "coverage_pct",
    "coverage_pct": "coverage_pct",
    "percent_coverage": "coverage_pct",
    "%_coverage": "coverage_pct",
    "bit_score": "bit_score",
    "pass_bit_score": "pass_bit_score",
    "mutations": "mutations",
    "snp": "mutations",
    "snps": "mutations",
    "reference_accession": "reference_accession",
    "accession": "reference_accession",
    "year": "collection_year",
    "collection_year": "collection_year",
    "location": "location",
    "country": "location",
    "region": "location",
}


def _normalize_col_key(name: str) -> str:
    return (
        name.strip()
        .lower()
        .replace("-", "_")
        .replace(" ", "_")
        .replace("/", "_")
    )


def _sniff_separator(source: str | Path | IO[str] | IO[bytes], filename: str | None) -> str:
    if filename and filename.lower().endswith((".tsv", ".txt", ".tab")):
        return "\t"
    if filename and filename.lower().endswith(".csv"):
        return ","

    sample_text = ""
    if isinstance(source, (str, Path)):
        with open(source, "r", encoding="utf-8", errors="replace") as fh:
            sample_text = fh.read(2048)
    else:
        pos = source.tell() if hasattr(source, "tell") else None
        chunk = source.read(2048)
        if isinstance(chunk, bytes):
            sample_text = chunk.decode("utf-8", errors="replace")
        else:
            sample_text = str(chunk)
        if pos is not None and hasattr(source, "seek"):
            source.seek(pos)

    try:
        dialect = csv.Sniffer().sniff(sample_text, delimiters="\t,;")
        return dialect.delimiter
    except csv.Error:
        return "\t" if "\t" in sample_text else ","


def parse_generic_table(
    source: str | Path | IO[str] | IO[bytes],
    *,
    provenance: Provenance | str = Provenance.UPLOADED,
    column_mapping: dict[str, str] | None = None,
    sep: str | None = None,
    sample_id: str | None = None,
    source_name: str | None = None,
) -> pd.DataFrame:
    """Parse a generic CSV/TSV AMR table into the canonical ResistAI schema.

    Args:
        source: File path or readable stream.
        provenance: Data provenance category for all resulting rows.
        column_mapping: Optional explicit mapping ``{raw_col: canonical_col}``.
        sep: Optional delimiter override; auto-detected when omitted.
        sample_id: Optional fallback sample ID when no sample column is present.
        source_name: Optional filename for in-memory streams.
    """
    filename = source_name or (str(source) if isinstance(source, (str, Path)) else None)
    delimiter = sep or _sniff_separator(source, filename)

    try:
        raw = pd.read_csv(source, sep=delimiter, dtype=str, keep_default_na=False)
    except pd.errors.EmptyDataError as exc:
        raise ParserError("Generic CSV/TSV file is empty.") from exc
    except Exception as exc:
        raise ParserError(f"Failed to read generic table: {exc}") from exc

    if raw.empty and len(raw.columns) <= 1:
        raise ParserError("Generic CSV/TSV contains no valid columns.")

    raw.columns = [str(c).strip() for c in raw.columns]

    rename_map: dict[str, str] = {}
    canonical_set = set(CANONICAL_COLUMNS)
    for col in raw.columns:
        if column_mapping and col in column_mapping:
            target = column_mapping[col]
            if target in canonical_set:
                rename_map[col] = target
                continue
        norm_key = _normalize_col_key(col)
        if norm_key in _GENERIC_ALIASES:
            rename_map[col] = _GENERIC_ALIASES[norm_key]
        elif norm_key in canonical_set:
            rename_map[col] = norm_key

    renamed = raw.rename(columns=rename_map)
    # Deduplicate if multiple raw columns mapped to the same canonical name.
    renamed = renamed.loc[:, ~renamed.columns.duplicated()]

    validate_required_columns(renamed.columns, ("gene_symbol",), "Generic CSV/TSV")

    return normalize_dataframe(
        renamed,
        source_tool="Generic CSV/TSV",
        source_file=filename,
        provenance=provenance,
        default_sample_id=sample_id,
    )
