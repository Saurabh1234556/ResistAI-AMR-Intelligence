"""Data-loading layer and dataset catalog discovery for ResistAI."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from src.parsers.amrfinder_parser import parse_amrfinder_tsv
from src.parsers.detector import detect_format, load_amr_file
from src.parsers.generic_parser import parse_generic_table
from src.schema import CANONICAL_COLUMNS, ParserError, Provenance, normalize_dataframe
from src.validation import ValidationResult, validate_amr_dataframe

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CATALOG_PATH = PROJECT_ROOT / "data" / "dataset_catalog.json"
PUBLISHED_DIR = PROJECT_ROOT / "data" / "published"
DEMO_DIR = PROJECT_ROOT / "data" / "demo"


@dataclass
class DatasetLoadResult:
    """Result container returned by the data-loading layer without crashing on errors."""

    dataset_id: str
    metadata: dict[str, Any]
    dataframe: pd.DataFrame | None = None
    validation: ValidationResult | None = None
    import_status: str = "pending"
    error_message: str | None = None
    available_columns: list[str] = field(default_factory=list)
    missing_optional_columns: list[str] = field(default_factory=list)


def load_dataset_catalog(
    catalog_path: str | Path = DEFAULT_CATALOG_PATH,
) -> list[dict[str, Any]]:
    """Read dataset entries from ``data/dataset_catalog.json``."""
    path = Path(catalog_path)
    if not path.is_file():
        raise ParserError(f"Dataset catalog not found at: {path}")

    try:
        with open(path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
    except json.JSONDecodeError as exc:
        raise ParserError(f"Malformed dataset catalog JSON ({path}): {exc}") from exc

    datasets = payload.get("datasets")
    if not isinstance(datasets, list):
        raise ParserError("Dataset catalog JSON must contain a 'datasets' list.")
    return datasets


def discover_datasets(
    catalog_path: str | Path = DEFAULT_CATALOG_PATH,
    *,
    provenance_filter: Provenance | str | None = None,
) -> list[dict[str, Any]]:
    """Return catalog entries, optionally filtered by provenance."""
    entries = load_dataset_catalog(catalog_path)
    if provenance_filter is None:
        return entries

    target = (
        provenance_filter.value
        if isinstance(provenance_filter, Provenance)
        else str(provenance_filter)
    )
    return [entry for entry in entries if entry.get("provenance") == target]


def discover_published_files(published_dir: str | Path = PUBLISHED_DIR) -> list[Path]:
    """List all TSV/TXT reference files under ``data/published/``."""
    root = Path(published_dir)
    if not root.is_dir():
        return []
    return sorted(
        p for p in root.iterdir() if p.is_file() and p.suffix.lower() in {".tsv", ".txt"}
    )


def _compute_populated_columns(df: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Split canonical columns into populated vs all-NA optional columns."""
    populated = [col for col in CANONICAL_COLUMNS if col in df.columns and df[col].notna().any()]
    missing_opt = [col for col in CANONICAL_COLUMNS if col not in populated]
    return populated, missing_opt


def _build_runtime_metadata(
    entry: dict[str, Any],
    df: pd.DataFrame,
    raw_columns: list[str] | None = None,
) -> dict[str, Any]:
    """Build complete dataset metadata dictionary from catalog entry and loaded DataFrame."""
    populated, missing_opt = _compute_populated_columns(df)
    meta = dict(entry)
    meta.update(
        {
            "num_records": int(len(df)),
            "num_unique_genes": int(df["gene_symbol"].dropna().nunique())
            if "gene_symbol" in df.columns
            else 0,
            "num_unique_contigs": int(df["contig"].dropna().nunique())
            if "contig" in df.columns
            else 0,
            "num_unique_samples": int(df["sample_id"].dropna().nunique())
            if "sample_id" in df.columns
            else 0,
            "available_columns": raw_columns if raw_columns is not None else populated,
            "populated_canonical_columns": populated,
            "missing_optional_columns": missing_opt,
            "import_status": "loaded",
        }
    )
    return meta


def load_amrfinder_reference(
    file_path: str | Path,
    *,
    dataset_id: str | None = None,
    dataset_name: str | None = None,
    provenance: Provenance | str = Provenance.PUBLISHED,
    include_wildtype: bool = True,
) -> DatasetLoadResult:
    """Load, normalize, and validate an AMRFinderPlus TSV reference file."""
    path = Path(file_path)
    ds_id = dataset_id or path.stem
    base_meta: dict[str, Any] = {
        "dataset_id": ds_id,
        "dataset_name": dataset_name or path.stem,
        "source": "NCBI AMRFinderPlus",
        "source_repository": "https://github.com/ncbi/amr",
        "tool_version": "4.2.7",
        "original_filename": path.name,
        "file_path": str(path),
        "provenance": (
            provenance.value if isinstance(provenance, Provenance) else str(provenance)
        ),
    }

    if not path.is_file():
        msg = f"Reference file not found: {path}"
        base_meta["import_status"] = "error"
        return DatasetLoadResult(
            dataset_id=ds_id,
            metadata=base_meta,
            import_status="error",
            error_message=msg,
        )

    try:
        raw_header = list(pd.read_csv(path, sep="\t", nrows=0).columns)
        fmt = detect_format(path)
        if fmt != "amrfinder_tsv":
            raise ParserError(
                f"Expected AMRFinderPlus TSV format for '{path.name}', detected '{fmt}'."
            )
        df = parse_amrfinder_tsv(
            path,
            provenance=provenance,
            include_wildtype=include_wildtype,
        )
        validation = validate_amr_dataframe(df, expected_provenance=provenance)
        meta = _build_runtime_metadata(base_meta, df, raw_columns=raw_header)
        return DatasetLoadResult(
            dataset_id=ds_id,
            metadata=meta,
            dataframe=df,
            validation=validation,
            import_status="loaded",
            available_columns=raw_header,
            missing_optional_columns=meta["missing_optional_columns"],
        )
    except Exception as exc:
        base_meta["import_status"] = "error"
        return DatasetLoadResult(
            dataset_id=ds_id,
            metadata=base_meta,
            import_status="error",
            error_message=str(exc),
        )


def load_dataset_by_id(
    dataset_id: str,
    *,
    catalog_path: str | Path = DEFAULT_CATALOG_PATH,
    project_root: str | Path = PROJECT_ROOT,
    include_wildtype: bool = True,
) -> DatasetLoadResult:
    """Discover a dataset in the catalog by ID and load it safely."""
    try:
        entries = load_dataset_catalog(catalog_path)
    except ParserError as exc:
        return DatasetLoadResult(
            dataset_id=dataset_id,
            metadata={"dataset_id": dataset_id, "import_status": "error"},
            import_status="error",
            error_message=str(exc),
        )

    entry = next((e for e in entries if e.get("dataset_id") == dataset_id), None)
    if entry is None:
        return DatasetLoadResult(
            dataset_id=dataset_id,
            metadata={"dataset_id": dataset_id, "import_status": "error"},
            import_status="error",
            error_message=f"Dataset ID '{dataset_id}' not found in catalog.",
        )

    rel_path = entry.get("file_path", "")
    full_path = Path(project_root) / rel_path
    provenance = entry.get("provenance", Provenance.PUBLISHED.value)

    if not full_path.is_file():
        meta = dict(entry)
        meta["import_status"] = "error"
        return DatasetLoadResult(
            dataset_id=dataset_id,
            metadata=meta,
            import_status="error",
            error_message=f"Dataset file missing: {full_path}",
        )

    try:
        fmt = entry.get("format") or detect_format(full_path)
        if fmt == "amrfinder_tsv":
            raw_cols = list(pd.read_csv(full_path, sep="\t", nrows=0).columns)
            df = parse_amrfinder_tsv(
                full_path,
                provenance=provenance,
                include_wildtype=include_wildtype,
            )
        elif fmt == "generic_table":
            sep = "\t" if full_path.suffix.lower() in {".tsv", ".txt"} else ","
            raw_cols = list(pd.read_csv(full_path, sep=sep, nrows=0).columns)
            df = parse_generic_table(full_path, provenance=provenance)
        elif fmt == "ncbi_ecoli_cohort":
            iso_rel = entry.get("isolates_path", "")
            iso_path = Path(project_root) / iso_rel
            df, raw_cols = load_ncbi_ecoli_cohort(
                detections_path=full_path,
                isolates_path=iso_path,
                provenance=provenance,
            )
        else:
            raw_cols = []
            df = load_amr_file(full_path, provenance=provenance)

        validation = validate_amr_dataframe(df, expected_provenance=provenance)
        meta = _build_runtime_metadata(entry, df, raw_columns=raw_cols)
        return DatasetLoadResult(
            dataset_id=dataset_id,
            metadata=meta,
            dataframe=df,
            validation=validation,
            import_status="loaded",
            available_columns=raw_cols,
            missing_optional_columns=meta["missing_optional_columns"],
        )
    except Exception as exc:
        meta = dict(entry)
        meta["import_status"] = "error"
        return DatasetLoadResult(
            dataset_id=dataset_id,
            metadata=meta,
            import_status="error",
            error_message=str(exc),
        )


def load_ncbi_ecoli_cohort(
    *,
    detections_path: str | Path,
    isolates_path: str | Path,
    provenance: Provenance | str = Provenance.NCBI_SURVEILLANCE,
    catalog_db_version: str = "2026-10-29.1",
) -> tuple[pd.DataFrame, list[str]]:
    """Load and join processed NCBI E. coli isolates and AMR detections.

    Preserves NCBI isolate accessions, software/database versions, and explicit
    annotation provenance without inventing unavailable coordinates or mechanisms.
    """
    det_path = Path(detections_path)
    iso_path = Path(isolates_path)
    if not det_path.is_file():
        raise ParserError(f"AMR detections file not found: {det_path}")
    if not iso_path.is_file():
        raise ParserError(f"Isolates file not found: {iso_path}")

    det_raw = pd.read_csv(det_path, sep="\t", dtype=str, keep_default_na=False)
    iso_raw = pd.read_csv(iso_path, sep="\t", dtype=str, keep_default_na=False)
    raw_cols = list(det_raw.columns)

    if det_raw.empty or iso_raw.empty:
        raise ParserError("NCBI E. coli cohort files cannot be empty.")
    if "sample_id" not in det_raw.columns or "sample_id" not in iso_raw.columns:
        raise ParserError("Both isolates and detections files must contain 'sample_id'.")

    # Deduplicate isolates table on sample_id before left-joining detections
    iso_dedup = iso_raw.drop_duplicates(subset=["sample_id"], keep="first").copy()
    joined = det_raw.merge(
        iso_dedup,
        on="sample_id",
        how="left",
        suffixes=("", "_iso"),
    )

    # Rename detection fields to canonical schema names where applicable
    canonical_input = joined.rename(
        columns={
            "element_name": "gene_name",
            "sequence_identity": "identity_pct",
            "coverage": "coverage_pct",
        }
    )

    norm = normalize_dataframe(
        canonical_input,
        source_tool="NCBI Pathogen Detection (AMRFinderPlus)",
        source_file=det_path.name,
        provenance=provenance,
    )

    # Preserve extra NCBI cohort metadata columns alongside canonical columns
    extra_cols = [
        "isolate_id",
        "assembly_accession",
        "biosample_accession",
        "country",
        "isolation_source",
        "amrfinderplus_version",
        "refgene_db_version",
    ]
    for col in extra_cols:
        if col in joined.columns:
            series = joined[col].replace({"": pd.NA, "NA": pd.NA, "NULL": pd.NA})
            norm[col] = series.values

    # Explicit annotation provenance per detection row
    def _annot_prov(row: pd.Series) -> str:
        if pd.isna(row.get("gene_family")) and pd.isna(row.get("drug_class")):
            return f"Unmapped in ReferenceGeneCatalog {catalog_db_version}"
        iso_ver = str(row.get("refgene_db_version") or "")
        if iso_ver == catalog_db_version:
            return f"Version-matched (ReferenceGeneCatalog {catalog_db_version})"
        return (
            f"Cross-version mapped via ReferenceGeneCatalog {catalog_db_version} "
            f"(isolate refgene_db_version={iso_ver or 'Unknown'})"
        )

    norm["catalog_db_version"] = catalog_db_version
    norm["annotation_provenance"] = norm.apply(_annot_prov, axis=1)
    return norm, raw_cols


def load_all_catalog_datasets(
    *,
    catalog_path: str | Path = DEFAULT_CATALOG_PATH,
    project_root: str | Path = PROJECT_ROOT,
) -> dict[str, DatasetLoadResult]:
    """Load every dataset listed in the catalog and return a map by dataset_id."""
    entries = load_dataset_catalog(catalog_path)
    results: dict[str, DatasetLoadResult] = {}
    for entry in entries:
        ds_id = str(entry.get("dataset_id", ""))
        results[ds_id] = load_dataset_by_id(
            ds_id,
            catalog_path=catalog_path,
            project_root=project_root,
        )
    return results
