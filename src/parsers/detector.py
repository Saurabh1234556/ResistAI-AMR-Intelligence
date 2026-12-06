"""Automatic format detection and unified loading for AMR outputs."""

from __future__ import annotations

from pathlib import Path
from typing import IO

import pandas as pd

from src.parsers.amrfinder_parser import parse_amrfinder_tsv
from src.parsers.generic_parser import parse_generic_table
from src.parsers.rgi_parser import parse_rgi_json, parse_rgi_tsv
from src.schema import ParserError, Provenance


def _peek_text(source: str | Path | IO[str] | IO[bytes], limit: int = 4096) -> str:
    if isinstance(source, (str, Path)):
        with open(source, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(limit)
    pos = source.tell() if hasattr(source, "tell") else None
    chunk = source.read(limit)
    text = chunk.decode("utf-8", errors="replace") if isinstance(chunk, bytes) else str(chunk)
    if pos is not None and hasattr(source, "seek"):
        source.seek(pos)
    return text


def detect_format(
    source: str | Path | IO[str] | IO[bytes],
    *,
    filename: str | None = None,
) -> str:
    """Detect whether an AMR input is AMRFinderPlus TSV, RGI TSV, RGI JSON, or generic.

    Returns one of: ``'amrfinder_tsv'``, ``'rgi_tsv'``, ``'rgi_json'``, ``'generic_table'``.
    """
    name = (filename or (str(source) if isinstance(source, (str, Path)) else "")).lower()
    snippet = _peek_text(source).lstrip()

    if not snippet:
        raise ParserError("Input file is empty.")

    if name.endswith(".json") or snippet.startswith("{"):
        return "rgi_json"

    first_line = snippet.splitlines()[0]
    headers = {col.strip() for col in first_line.split("\t")}

    if {"Contig id", "Element symbol"}.issubset(headers) or {
        "Contig id",
        "Gene symbol",
    }.issubset(headers):
        return "amrfinder_tsv"

    if {"Best_Hit_ARO", "Cut_Off"}.issubset(headers) or {
        "ORF_ID",
        "ARO",
    }.issubset(headers):
        return "rgi_tsv"

    return "generic_table"


def load_amr_file(
    source: str | Path | IO[str] | IO[bytes],
    *,
    provenance: Provenance | str = Provenance.UPLOADED,
    filename: str | None = None,
    sample_id: str | None = None,
    species: str | None = None,
) -> pd.DataFrame:
    """Auto-detect format and parse an AMR file into the canonical ResistAI schema."""
    fmt = detect_format(source, filename=filename)

    if fmt == "amrfinder_tsv":
        return parse_amrfinder_tsv(
            source,
            provenance=provenance,
            sample_id=sample_id,
            species=species,
            source_name=filename,
        )
    if fmt == "rgi_tsv":
        return parse_rgi_tsv(
            source,
            provenance=provenance,
            sample_id=sample_id,
            species=species,
            source_name=filename,
        )
    if fmt == "rgi_json":
        return parse_rgi_json(
            source,
            provenance=provenance,
            sample_id=sample_id,
            species=species,
            source_name=filename,
        )
    return parse_generic_table(
        source,
        provenance=provenance,
        sample_id=sample_id,
        source_name=filename,
    )
