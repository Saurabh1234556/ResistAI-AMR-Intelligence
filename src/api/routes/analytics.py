"""Read-only FastAPI routes exposing ResistAI dataset catalog, analytics, and reports."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query

from src.analytics.cooccurrence import build_presence_absence_matrix, compute_cooccurrence_edges
from src.analytics.gene_diversity import compute_gene_prevalence
from src.analytics.resistance_profile import summarize_resistance_profiles
from src.analytics.species_compare import compare_species
from src.analytics.summary import assess_dataset_eligibility, compute_overview_metrics, top_counts
from src.analytics.surveillance import summarize_surveillance
from src.data_loader import discover_datasets, load_dataset_by_id

router = APIRouter(prefix="/analytics", tags=["analytics"])

ALLOWED_REPORT_DIRS = (
    Path("docs"),
    Path("data/processed/ml_experiments/phase3_3_xai/reports"),
)


@lru_cache(maxsize=8)
def _load_cached_df(dataset_id: str) -> pd.DataFrame:
    res = load_dataset_by_id(dataset_id)
    if res.import_status != "loaded" or res.dataframe is None:
        raise HTTPException(status_code=404, detail=f"Dataset '{dataset_id}' could not be loaded.")
    return res.dataframe


def _clean_records(df: pd.DataFrame, limit: int = 100) -> list[dict[str, Any]]:
    if df is None or df.empty:
        return []
    sub = df.head(limit).replace({np.nan: None})
    return sub.to_dict(orient="records")


@router.get("/datasets")
def list_datasets() -> list[dict[str, Any]]:
    return discover_datasets()


@router.get("/overview")
def get_overview(dataset_id: str = Query(default="ecoli_500_v2")) -> dict[str, Any]:
    df = _load_cached_df(dataset_id)
    metrics = compute_overview_metrics(df)
    eligibility = assess_dataset_eligibility(df)
    top_genes = _clean_records(top_counts(df, "gene_symbol", top_n=12), 12)
    top_classes = _clean_records(top_counts(df, "drug_class", top_n=12), 12)
    return {
        "dataset_id": dataset_id,
        "metrics": metrics,
        "eligibility": eligibility,
        "top_genes": top_genes,
        "top_classes": top_classes,
    }


@router.get("/genes")
def get_genes(dataset_id: str = Query(default="ecoli_500_v2"), limit: int = Query(default=50, ge=5, le=250)) -> dict[str, Any]:
    df = _load_cached_df(dataset_id)
    prev = compute_gene_prevalence(df)
    families = top_counts(df, "gene_family", top_n=20)
    return {
        "dataset_id": dataset_id,
        "gene_prevalence": _clean_records(prev, limit),
        "top_gene_families": _clean_records(families, 20),
    }


@router.get("/resistance-profiles")
def get_resistance_profiles(dataset_id: str = Query(default="ecoli_500_v2")) -> dict[str, Any]:
    df = _load_cached_df(dataset_id)
    res = summarize_resistance_profiles(df)
    by_class = res.get("by_drug_class", pd.DataFrame())
    by_fam = res.get("by_gene_family", pd.DataFrame())
    by_mech = res.get("by_mechanism", pd.DataFrame())
    return {
        "dataset_id": dataset_id,
        "class_summary": _clean_records(by_class, 50),
        "samples_per_class": _clean_records(by_class.rename(columns={"count": "sample_count"}) if not by_class.empty else by_class, 50),
        "multi_class_burden": _clean_records(by_fam.rename(columns={"gene_family": "drug_class_count", "count": "isolate_count"}) if not by_fam.empty else by_mech, 50),
    }


@router.get("/species")
def get_species_comparison(dataset_id: str = Query(default="ecoli_500_v2")) -> dict[str, Any]:
    df = _load_cached_df(dataset_id)
    res = compare_species(df)
    return {
        "dataset_id": dataset_id,
        "eligible": bool(res.get("eligible", False)),
        "reason": res.get("reason", ""),
        "species_summary": _clean_records(res.get("species_summary", pd.DataFrame()), 50),
    }


@router.get("/cooccurrence")
def get_cooccurrence(
    dataset_id: str = Query(default="ecoli_500_v2"),
    min_support: int = Query(default=3, ge=1, le=50),
    fdr_alpha: float = Query(default=0.05, gt=0.0, lt=1.0),
) -> dict[str, Any]:
    df = _load_cached_df(dataset_id)
    elig = assess_dataset_eligibility(df).get("gene_cooccurrence", {})
    if not elig.get("eligible", False):
        return {
            "dataset_id": dataset_id,
            "eligible": False,
            "reason": str(elig.get("reason", "Dataset not eligible for co-occurrence.")),
            "n_samples": 0,
            "n_genes": 0,
            "total_tested_pairs": 0,
            "significant_edges_count": 0,
            "top_edges": [],
        }

    matrix = build_presence_absence_matrix(df, max_genes=50)
    edges = compute_cooccurrence_edges(
        matrix,
        min_shared_samples=min_support,
        run_fisher=True,
        fdr_alpha=fdr_alpha,
    )
    sig_col = "significant_fdr" if "significant_fdr" in edges.columns else "significant"
    sig_edges = edges[edges[sig_col] == True] if not edges.empty and sig_col in edges.columns else edges  # noqa: E712
    return {
        "dataset_id": dataset_id,
        "eligible": True,
        "reason": str(elig.get("reason", "")),
        "n_samples": int(matrix.shape[0]),
        "n_genes": int(matrix.shape[1]),
        "total_tested_pairs": int(len(edges)),
        "significant_edges_count": int(len(sig_edges)),
        "top_edges": _clean_records(sig_edges.sort_values("jaccard", ascending=False) if not sig_edges.empty else sig_edges, 100),
    }


@router.get("/surveillance")
def get_surveillance(dataset_id: str = Query(default="ecoli_500_v2")) -> dict[str, Any]:
    df = _load_cached_df(dataset_id)
    res = summarize_surveillance(df)
    elig = res.get("eligibility", {})
    temp_info = elig.get("temporal_surveillance", {})
    spat_info = elig.get("geographic_surveillance", {})
    return {
        "dataset_id": dataset_id,
        "temporal_eligible": bool(temp_info.get("eligible", False)),
        "temporal_reason": str(temp_info.get("reason", "")),
        "spatial_eligible": bool(spat_info.get("eligible", False)),
        "spatial_reason": str(spat_info.get("reason", "")),
        "yearly_summary": _clean_records(res.get("by_year", pd.DataFrame()), 100),
        "location_summary": _clean_records(res.get("by_location", pd.DataFrame()), 100),
    }


@router.get("/reports")
def list_reports() -> list[dict[str, str]]:
    reports: list[dict[str, str]] = []
    for folder in ALLOWED_REPORT_DIRS:
        if not folder.is_dir():
            continue
        for p in sorted(folder.glob("*.md")):
            reports.append({"id": f"{folder.name}/{p.name}", "name": p.name, "category": folder.name})
    return reports


@router.get("/reports/content")
def get_report_content(report_id: str = Query(...)) -> dict[str, str]:
    for folder in ALLOWED_REPORT_DIRS:
        if not folder.is_dir():
            continue
        for p in folder.glob("*.md"):
            candidate_id = f"{folder.name}/{p.name}"
            if candidate_id == report_id:
                return {
                    "id": candidate_id,
                    "name": p.name,
                    "content": p.read_text(encoding="utf-8"),
                }
    raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")
