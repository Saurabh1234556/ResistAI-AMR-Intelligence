"""Validated local-file importers for NCBI Pathogen Detection and MicroBIGG-E exports."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.schema import ParserError, validate_required_columns

NCBI_AMR_METADATA_REQUIRED = (
    "target_acc",
    "scientific_name",
    "AMR_genotypes",
)

MICROBIGGE_REQUIRED = (
    "Element symbol",
    "Type",
)


def _read_delimited(path: Path, sep: str | None = None) -> pd.DataFrame:
    if not path.is_file():
        raise ParserError(f"Source file not found: {path}")
    if path.stat().st_size == 0:
        raise ParserError(f"Source file is empty: {path}")

    delimiter = sep or ("\t" if path.suffix.lower() in {".tsv", ".txt"} else ",")
    try:
        df = pd.read_csv(path, sep=delimiter, dtype=str, keep_default_na=False)
    except Exception as exc:
        raise ParserError(f"Failed to read '{path.name}': {exc}") from exc

    if df.empty:
        raise ParserError(f"Source file '{path.name}' contains 0 rows.")
    df.columns = [str(c).strip() for c in df.columns]
    return df


def import_ncbi_amr_metadata(file_path: str | Path) -> pd.DataFrame:
    """Import an NCBI Pathogen Detection ``amr.metadata.tsv`` or Isolates Browser TSV/CSV."""
    path = Path(file_path)
    df = _read_delimited(path)
    validate_required_columns(
        df.columns,
        NCBI_AMR_METADATA_REQUIRED,
        f"NCBI Pathogen Detection metadata ({path.name})",
    )
    return df


def import_reference_gene_catalog(file_path: str | Path) -> pd.DataFrame:
    """Import AMRFinderPlus ``ReferenceGeneCatalog.txt`` for AMR element enrichment."""
    path = Path(file_path)
    df = _read_delimited(path, sep="\t")
    validate_required_columns(
        df.columns,
        ("gene_family", "type", "class"),
        f"ReferenceGeneCatalog ({path.name})",
    )
    return df


def import_microbigge_tsv(file_path: str | Path) -> pd.DataFrame:
    """Import a MicroBIGG-E tab-delimited AMR element export."""
    path = Path(file_path)
    df = _read_delimited(path, sep="\t")
    validate_required_columns(
        df.columns,
        MICROBIGGE_REQUIRED,
        f"MicroBIGG-E export ({path.name})",
    )
    return df


def import_separate_isolates_and_elements(
    isolates_path: str | Path,
    elements_path: str | Path,
    *,
    join_key: str = "biosample_acc",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Import separate Isolates Browser metadata and MicroBIGG-E element exports."""
    iso_df = _read_delimited(Path(isolates_path))
    elem_df = import_microbigge_tsv(elements_path)

    if join_key not in iso_df.columns:
        raise ParserError(
            f"Isolates file missing link column '{join_key}'."
        )
    return iso_df, elem_df
