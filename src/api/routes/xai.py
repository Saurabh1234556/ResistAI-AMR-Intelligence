"""Read-only FastAPI routes exposing Phase 3.3 Explainable AI (XAI) artifacts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/xai", tags=["explainability"])

DEFAULT_XAI_DIR = Path("data/processed/ml_experiments/phase3_3_xai")


def _load_tsv(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise HTTPException(status_code=503, detail="Phase 3.3 XAI artifacts are not available.")
    return pd.read_csv(path, sep="\t").fillna("")


@router.get("/overview")
def get_xai_overview() -> dict[str, Any]:
    manifest_path = DEFAULT_XAI_DIR / "xai_manifest.json"
    val_path = DEFAULT_XAI_DIR / "xai_validation_report.json"
    if not manifest_path.is_file() or not val_path.is_file():
        raise HTTPException(status_code=503, detail="Phase 3.3 XAI artifacts are not available.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    validation = json.loads(val_path.read_text(encoding="utf-8"))
    stability = _load_tsv(DEFAULT_XAI_DIR / "fold_stability.tsv").to_dict(orient="records")
    return {
        "phase": manifest.get("phase", "3.3"),
        "timestamp_utc": manifest.get("timestamp_utc"),
        "random_seed": manifest.get("random_seed"),
        "antibiotics_analyzed": manifest.get("antibiotics_analyzed", []),
        "validation_summary": validation,
        "fold_stability": stability,
        "attribution_disclaimer": "SHAP values quantify predictive feature attribution, not causal biological mechanism.",
    }


@router.get("/{antibiotic}")
def get_antibiotic_xai(antibiotic: str) -> dict[str, Any]:
    summary_df = _load_tsv(DEFAULT_XAI_DIR / "shap_values_summary.tsv")
    local_df = _load_tsv(DEFAULT_XAI_DIR / "local_explanations.tsv")
    stab_df = _load_tsv(DEFAULT_XAI_DIR / "fold_stability.tsv")
    bio_df = _load_tsv(DEFAULT_XAI_DIR / "biological_feature_annotations.tsv")

    key = antibiotic.strip().lower()
    sub_sum = summary_df[summary_df["antibiotic"].str.lower() == key]
    if sub_sum.empty:
        raise HTTPException(status_code=404, detail=f"No XAI summary found for antibiotic '{antibiotic}'.")

    sub_local = local_df[local_df["antibiotic"].str.lower() == key]
    sub_stab = stab_df[stab_df["antibiotic"].str.lower() == key]

    top_feats = sub_sum["feature_name"].tolist()
    sub_bio = bio_df[bio_df["feature_name"].isin(top_feats)]

    return {
        "antibiotic": str(sub_sum["antibiotic"].iloc[0]),
        "validation_tier": str(sub_sum["validation_tier"].iloc[0]),
        "feature_block": str(sub_sum["feature_block"].iloc[0]),
        "model_name": str(sub_sum["model_name"].iloc[0]),
        "explainer_method": str(sub_sum["explainer_method"].iloc[0]),
        "top_features": sub_sum.to_dict(orient="records"),
        "local_explanations": sub_local.to_dict(orient="records"),
        "stability": sub_stab.to_dict(orient="records")[0] if not sub_stab.empty else None,
        "biological_annotations": sub_bio.to_dict(orient="records"),
        "attribution_disclaimer": "SHAP values represent predictive model attribution, not biological causation.",
    }
