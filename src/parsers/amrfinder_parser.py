"""Independent parser for NCBI AMRFinderPlus tabular (TSV) outputs."""

from __future__ import annotations

from pathlib import Path
from typing import IO

import pandas as pd

from src.schema import (
    ParserError,
    Provenance,
    normalize_dataframe,
    validate_required_columns,
)

# Supports both modern 23-column AMRFinderPlus output and legacy --mutation_all 22-column output.
_AMRFINDER_COLUMN_ALIASES: dict[str, str] = {
    "Protein id": "protein_id",
    "Protein identifier": "protein_id",
    "Contig id": "contig",
    "Start": "start",
    "Stop": "stop",
    "Strand": "strand",
    "Element symbol": "gene_symbol",
    "Gene symbol": "gene_symbol",
    "Element name": "gene_name",
    "Sequence name": "gene_name",
    "Scope": "confidence_tier",
    "Type": "element_type",
    "Element type": "element_type",
    "Subtype": "element_subtype",
    "Element subtype": "element_subtype",
    "Class": "drug_class",
    "Subclass": "drug_subclass",
    "Method": "detection_method",
    "% Coverage of reference": "coverage_pct",
    "% Coverage of reference sequence": "coverage_pct",
    "% Identity to reference": "identity_pct",
    "% Identity to reference sequence": "identity_pct",
    "Closest reference accession": "reference_accession",
    "Accession of closest sequence": "reference_accession",
    "Hierarchy node": "gene_family",
    "HMM description": "hmm_description",
}

AMRFINDER_REQUIRED_CANONICAL: tuple[str, ...] = (
    "contig",
    "gene_symbol",
    "element_type",
    "drug_class",
)


def parse_amrfinder_tsv(
    source: str | Path | IO[str] | IO[bytes],
    *,
    provenance: Provenance | str = Provenance.PUBLISHED,
    sample_id: str | None = None,
    species: str | None = None,
    source_name: str | None = None,
    include_wildtype: bool = True,
) -> pd.DataFrame:
    """Parse an AMRFinderPlus TSV file into the canonical ResistAI schema.

    Args:
        source: File path or readable stream containing tab-delimited AMRFinderPlus output.
        provenance: Data provenance category for all resulting rows.
        sample_id: Optional sample identifier override.
        species: Optional bacterial species annotation if known externally.
        source_name: Optional display filename when passing an in-memory buffer.
        include_wildtype: Whether to retain ``[WILDTYPE]`` rows from ``--mutation_all``.
    """
    filename = source_name or (str(source) if isinstance(source, (str, Path)) else None)

    try:
        raw = pd.read_csv(source, sep="\t", dtype=str, keep_default_na=False)
    except pd.errors.EmptyDataError as exc:
        raise ParserError("AMRFinderPlus TSV file is empty.") from exc
    except Exception as exc:
        raise ParserError(f"Failed to read AMRFinderPlus TSV: {exc}") from exc

    if raw.empty and len(raw.columns) <= 1:
        raise ParserError("AMRFinderPlus TSV contains no valid tabular columns.")

    raw.columns = [str(c).strip() for c in raw.columns]
    renamed = raw.rename(columns=_AMRFINDER_COLUMN_ALIASES)

    validate_required_columns(
        renamed.columns,
        AMRFINDER_REQUIRED_CANONICAL,
        "AMRFinderPlus TSV",
    )

    if not include_wildtype and "gene_name" in renamed.columns:
        is_wt = renamed["gene_name"].str.contains(r"\[WILDTYPE\]", case=False, na=False)
        renamed = renamed.loc[~is_wt].copy()

    # Extract point-mutation notation when Subtype is POINT/POINT_DISRUPT and symbol has '_<mut>'.
    if "element_subtype" in renamed.columns and "gene_symbol" in renamed.columns:
        is_point = renamed["element_subtype"].str.upper().str.startswith("POINT", na=False)
        mutations = renamed["gene_symbol"].where(is_point, pd.NA)
        renamed["mutations"] = mutations

    # Fallback gene_family to HMM description or gene_symbol if Hierarchy node is absent.
    if "gene_family" not in renamed.columns and "hmm_description" in renamed.columns:
        renamed["gene_family"] = renamed["hmm_description"]

    if species is not None:
        renamed["species"] = species

    return normalize_dataframe(
        renamed,
        source_tool="AMRFinderPlus",
        source_file=filename,
        provenance=provenance,
        default_sample_id=sample_id,
    )
