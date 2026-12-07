"""Deterministic E. coli cohort selection, normalization, and matrix generation."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.schema import Provenance

DEFAULT_SEED = 42
DEFAULT_TARGET_COUNT = 500
_NULL_VALUES = {"", "null", "na", "n/a", "nan", "none"}

ISOLATE_COLUMNS: tuple[str, ...] = (
    "sample_id",
    "isolate_id",
    "assembly_accession",
    "biosample_accession",
    "species",
    "collection_year",
    "country",
    "location",
    "isolation_source",
    "amrfinderplus_version",
    "refgene_db_version",
)

DETECTION_COLUMNS: tuple[str, ...] = (
    "sample_id",
    "isolate_id",
    "gene_symbol",
    "gene_family",
    "element_name",
    "element_type",
    "element_subtype",
    "drug_class",
    "drug_subclass",
    "resistance_mechanism",
    "detection_method",
    "sequence_identity",
    "coverage",
    "contig",
    "start",
    "stop",
    "strand",
    "source",
    "provenance",
)


def _clean_val(val: Any) -> Any:
    if val is None or pd.isna(val):
        return pd.NA
    s = str(val).strip().strip('"')
    if s.lower() in _NULL_VALUES:
        return pd.NA
    return s


def _extract_year(date_val: Any) -> Any:
    cleaned = _clean_val(date_val)
    if pd.isna(cleaned):
        return pd.NA
    match = re.match(r"^(\d{4})", str(cleaned))
    if not match:
        return pd.NA
    yr = int(match.group(1))
    return yr if 1900 <= yr <= 2030 else pd.NA


def _extract_country(geo_val: Any) -> Any:
    cleaned = _clean_val(geo_val)
    if pd.isna(cleaned):
        return pd.NA
    return str(cleaned).split(":", 1)[0].strip() or pd.NA


def _build_catalog_lookup(catalog_df: pd.DataFrame | None) -> dict[str, dict[str, Any]]:
    """Build a lookup from allele/gene_family to AMR catalog metadata."""
    if catalog_df is None or catalog_df.empty:
        return {}

    lookup: dict[str, dict[str, Any]] = {}
    amr_only = catalog_df[catalog_df["type"].astype(str).str.upper() == "AMR"]
    for _, row in amr_only.iterrows():
        info = {
            "gene_family": _clean_val(row.get("gene_family")),
            "element_name": _clean_val(row.get("product_name")),
            "element_type": _clean_val(row.get("type")) or "AMR",
            "element_subtype": _clean_val(row.get("subtype")) or "AMR",
            "drug_class": _clean_val(row.get("class")),
            "drug_subclass": _clean_val(row.get("subclass")),
        }
        for key_col in ("allele", "gene_family", "hierarchy_node"):
            key = _clean_val(row.get(key_col))
            if not pd.isna(key) and str(key) not in lookup:
                lookup[str(key)] = info
    return lookup


def _parse_amr_genotype_tokens(raw_genotypes: Any) -> list[tuple[str, str]]:
    """Split an NCBI ``AMR_genotypes`` field into (gene_symbol, detection_method) pairs."""
    cleaned = _clean_val(raw_genotypes)
    if pd.isna(cleaned):
        return []
    tokens: list[tuple[str, str]] = []
    for item in str(cleaned).split(","):
        tok = item.strip().strip('"')
        if not tok or tok.lower() in _NULL_VALUES:
            continue
        if "=" in tok:
            gene, method = tok.split("=", 1)
            tokens.append((gene.strip(), method.strip().upper() or "COMPLETE"))
        else:
            tokens.append((tok, "COMPLETE"))
    return tokens


def select_ecoli_cohort(
    raw_df: pd.DataFrame,
    catalog_df: pd.DataFrame | None = None,
    *,
    target_count: int = DEFAULT_TARGET_COUNT,
    seed: int = DEFAULT_SEED,
    cohort_id: str = "ecoli_500",
) -> dict[str, Any]:
    """Filter eligible E. coli isolates, deterministically select up to target_count,
    and produce normalized isolates, AMR detections, binary matrix, and manifests.
    """
    exclusions: dict[str, int] = {
        "non_ecoli_species": 0,
        "shigella_species": 0,
        "missing_isolate_identifier": 0,
        "duplicate_isolate_id": 0,
        "missing_amr_genotypes": 0,
    }

    work = raw_df.copy()
    total_raw = len(work)

    # 1. Confirmed Escherichia coli species only (explicitly track Shigella vs other non-E. coli)
    sci = work["scientific_name"].astype(str).str.strip()
    is_ecoli = sci == "Escherichia coli"
    is_shigella = sci.str.startswith("Shigella", na=False)
    exclusions["shigella_species"] = int(is_shigella.sum())
    exclusions["non_ecoli_species"] = int((~is_ecoli).sum())
    work = work.loc[is_ecoli].copy()

    # 2. Usable isolate identifier (target_acc, falling back to asm_acc / biosample_acc)
    def _pick_id(row: pd.Series) -> Any:
        for col in ("target_acc", "asm_acc", "biosample_acc"):
            v = _clean_val(row.get(col))
            if not pd.isna(v):
                return v
        return pd.NA

    work["_resolved_id"] = work.apply(_pick_id, axis=1)
    has_id = work["_resolved_id"].notna()
    exclusions["missing_isolate_identifier"] = int((~has_id).sum())
    work = work.loc[has_id].copy()

    # 3. Deduplicate isolate entries
    before_dedup = len(work)
    work = work.drop_duplicates(subset=["_resolved_id"], keep="first").copy()
    exclusions["duplicate_isolate_id"] = int(before_dedup - len(work))

    # 4. Require AMR-associated AMRFinderPlus detections
    has_amr = work["AMR_genotypes"].apply(lambda v: len(_parse_amr_genotype_tokens(v)) > 0)
    exclusions["missing_amr_genotypes"] = int((~has_amr).sum())
    eligible_df = work.loc[has_amr].copy().reset_index(drop=True)

    candidate_count = int(len(eligible_df))
    actual_count = min(int(target_count), candidate_count)

    # 5. Deterministic selection (never fabricate additional isolates if < target_count)
    if actual_count < candidate_count:
        selected_df = (
            eligible_df.sample(n=actual_count, random_state=seed)
            .sort_values("_resolved_id")
            .reset_index(drop=True)
        )
    else:
        selected_df = eligible_df.sort_values("_resolved_id").reset_index(drop=True)

    # 6. Build isolates.tsv
    isolate_rows: list[dict[str, Any]] = []
    for _, row in selected_df.iterrows():
        iso_id = _clean_val(row.get("_resolved_id"))
        geo_full = _clean_val(row.get("geo_loc_name"))
        isolate_rows.append(
            {
                "sample_id": iso_id,
                "isolate_id": iso_id,
                "assembly_accession": _clean_val(row.get("asm_acc")),
                "biosample_accession": _clean_val(row.get("biosample_acc")),
                "species": "Escherichia coli",
                "collection_year": _extract_year(row.get("collection_date")),
                "country": _extract_country(geo_full),
                "location": geo_full,
                "isolation_source": _clean_val(row.get("isolation_source")),
                "amrfinderplus_version": _clean_val(row.get("amrfinder_version")),
                "refgene_db_version": _clean_val(row.get("refgene_db_version")),
            }
        )
    isolates_df = pd.DataFrame(isolate_rows, columns=list(ISOLATE_COLUMNS))
    isolates_df["collection_year"] = pd.to_numeric(
        isolates_df["collection_year"], errors="coerce"
    ).astype("Int64")

    # 7. Build amr_detections.tsv (AMR genotypes only; stress & virulence excluded)
    cat_lookup = _build_catalog_lookup(catalog_df)
    det_rows: list[dict[str, Any]] = []
    for _, row in selected_df.iterrows():
        iso_id = _clean_val(row.get("_resolved_id"))
        for gene_sym, method in _parse_amr_genotype_tokens(row.get("AMR_genotypes")):
            meta = cat_lookup.get(gene_sym)
            if meta is None and "_" in gene_sym:
                meta = cat_lookup.get(gene_sym.split("_", 1)[0])
            meta = meta or {}

            det_rows.append(
                {
                    "sample_id": iso_id,
                    "isolate_id": iso_id,
                    "gene_symbol": gene_sym,
                    "gene_family": meta.get("gene_family", pd.NA),
                    "element_name": meta.get("element_name", pd.NA),
                    "element_type": meta.get("element_type", "AMR"),
                    "element_subtype": meta.get("element_subtype", "AMR"),
                    "drug_class": meta.get("drug_class", pd.NA),
                    "drug_subclass": meta.get("drug_subclass", pd.NA),
                    "resistance_mechanism": pd.NA,
                    "detection_method": method,
                    "sequence_identity": pd.NA,
                    "coverage": pd.NA,
                    "contig": pd.NA,
                    "start": pd.NA,
                    "stop": pd.NA,
                    "strand": pd.NA,
                    "source": "NCBI Pathogen Detection",
                    "provenance": Provenance.PUBLISHED.value,
                }
            )
    detections_df = pd.DataFrame(det_rows, columns=list(DETECTION_COLUMNS))

    # 8. Build binary isolate_gene_matrix.csv (deduplicated per isolate)
    if detections_df.empty:
        matrix_df = pd.DataFrame(index=isolates_df["sample_id"])
    else:
        dedup_det = detections_df.drop_duplicates(subset=["sample_id", "gene_symbol"])
        matrix_df = pd.crosstab(dedup_det["sample_id"], dedup_det["gene_symbol"])
        matrix_df = (matrix_df > 0).astype(int)
        matrix_df = matrix_df.reindex(isolates_df["sample_id"], fill_value=0)
    matrix_df.index.name = "sample_id"

    return {
        "cohort_id": cohort_id,
        "target_sample_count": int(target_count),
        "actual_sample_count": int(len(isolates_df)),
        "raw_record_count": int(total_raw),
        "candidate_isolate_count": candidate_count,
        "excluded_isolate_count": int(total_raw - candidate_count),
        "exclusion_counts": exclusions,
        "seed": int(seed),
        "isolates_df": isolates_df,
        "detections_df": detections_df,
        "matrix_df": matrix_df,
    }


def write_cohort_outputs(
    cohort_result: dict[str, Any],
    output_dir: str | Path,
    *,
    source_snapshot: str,
    retrieved_at_utc: str,
    source_checksums: dict[str, str],
    validation_report: dict[str, Any],
) -> dict[str, Path]:
    """Write normalized cohort TSV/CSV tables and JSON manifests/summaries."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    isolates_df: pd.DataFrame = cohort_result["isolates_df"]
    detections_df: pd.DataFrame = cohort_result["detections_df"]
    matrix_df: pd.DataFrame = cohort_result["matrix_df"]

    isolates_path = out / "isolates.tsv"
    detections_path = out / "amr_detections.tsv"
    matrix_path = out / "isolate_gene_matrix.csv"
    manifest_path = out / "cohort_manifest.json"
    summary_path = out / "cohort_summary.json"

    isolates_df.to_csv(isolates_path, sep="\t", index=False, na_rep="NA")
    detections_df.to_csv(detections_path, sep="\t", index=False, na_rep="NA")
    matrix_df.to_csv(matrix_path, index=True)

    cohort_manifest = {
        "cohort_id": cohort_result["cohort_id"],
        "target_sample_count": cohort_result["target_sample_count"],
        "actual_sample_count": cohort_result["actual_sample_count"],
        "selection_method": "Deterministic uniform random sampling without replacement",
        "random_seed": cohort_result["seed"],
        "inclusion_criteria": [
            "scientific_name == 'Escherichia coli'",
            "Usable isolate identifier (target_acc / asm_acc / biosample_acc)",
            "Unique isolate after deduplication",
            "Non-empty AMR_genotypes (AMRFinderPlus AMR detections)",
        ],
        "exclusion_counts": cohort_result["exclusion_counts"],
        "source_snapshot": source_snapshot,
        "retrieval_timestamp_utc": retrieved_at_utc,
        "source_file_checksums": source_checksums,
    }
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(cohort_manifest, fh, indent=2)

    n_iso = len(isolates_df)
    missing_stats = {
        col: int(isolates_df[col].isna().sum())
        for col in (
            "assembly_accession",
            "biosample_accession",
            "collection_year",
            "country",
            "location",
            "isolation_source",
            "amrfinderplus_version",
            "refgene_db_version",
        )
    }

    summary = {
        "cohort_id": cohort_result["cohort_id"],
        "provenance": Provenance.PUBLISHED.value,
        "candidate_isolate_count": cohort_result["candidate_isolate_count"],
        "selected_isolate_count": n_iso,
        "excluded_isolate_count": cohort_result["excluded_isolate_count"],
        "amr_detection_count": int(len(detections_df)),
        "unique_amr_gene_count": int(detections_df["gene_symbol"].dropna().nunique())
        if not detections_df.empty
        else 0,
        "unique_gene_family_count": int(detections_df["gene_family"].dropna().nunique())
        if not detections_df.empty
        else 0,
        "drug_class_count": int(detections_df["drug_class"].dropna().nunique())
        if not detections_df.empty
        else 0,
        "resistance_mechanism_count": int(
            detections_df["resistance_mechanism"].dropna().nunique()
        )
        if not detections_df.empty
        else 0,
        "collection_year_coverage": {
            "populated_isolates": int(isolates_df["collection_year"].notna().sum()),
            "min_year": int(isolates_df["collection_year"].dropna().min())
            if isolates_df["collection_year"].notna().any()
            else None,
            "max_year": int(isolates_df["collection_year"].dropna().max())
            if isolates_df["collection_year"].notna().any()
            else None,
        },
        "geographic_coverage": {
            "populated_isolates": int(isolates_df["country"].notna().sum()),
            "unique_countries": int(isolates_df["country"].dropna().nunique()),
        },
        "missing_metadata_counts": missing_stats,
        "software_version_distribution": {
            "amrfinderplus_version": {
                str(k): int(v)
                for k, v in isolates_df["amrfinderplus_version"]
                .fillna("Missing")
                .value_counts()
                .items()
            },
            "refgene_db_version": {
                str(k): int(v)
                for k, v in isolates_df["refgene_db_version"]
                .fillna("Missing")
                .value_counts()
                .items()
            },
        },
        "validation_status": validation_report,
    }
    with open(summary_path, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    return {
        "isolates": isolates_path,
        "amr_detections": detections_path,
        "isolate_gene_matrix": matrix_path,
        "cohort_manifest": manifest_path,
        "cohort_summary": summary_path,
    }
