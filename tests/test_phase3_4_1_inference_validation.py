"""Regression tests for Phase 3.4.1: end-to-end inference validation & production readiness."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src.api.main import create_app
from src.ml.inference.feature_transformer import transform_amrfinder_annotations
from src.ml.inference.model_registry import DEFAULT_REGISTRY_PATH
from src.ml.inference.prediction_engine import AMRPredictionEngine


def test_raw_amrfinder_null_and_missing_family_class_rejection() -> None:
    feats_e4 = ["acq__blaTEM-1", "mut__gyrA_S83L", "fam__blaTEM", "cls__BETA-LACTAM"]

    # Null sample_id must be rejected
    bad_null = pd.DataFrame({"sample_id": [None], "Element symbol": ["blaTEM-1"], "Class": ["BETA-LACTAM"], "Hierarchy node": ["blaTEM"]})
    with pytest.raises(ValueError, match="empty or null sample_id"):
        transform_amrfinder_annotations(bad_null, feats_e4)

    # Missing Hierarchy node / Class without catalog fallback must be rejected for E4
    no_fam = pd.DataFrame({"sample_id": ["S1"], "Element symbol": ["blaTEM-1"]})
    with pytest.raises(ValueError, match="fam__"):
        transform_amrfinder_annotations(no_fam, feats_e4, catalog_lookup=None)

    # Mixed-case Class + duplicate annotation rows must normalize cleanly
    dup_mixed = pd.DataFrame(
        {
            "sample_id": ["S1", "S1"],
            "Element symbol": ["blaTEM-1", "blaTEM-1"],
            "Element type": ["AMR", "AMR"],
            "Element subtype": ["AMR", "AMR"],
            "Hierarchy node": ["blaTEM", "blaTEM"],
            "Class": ["Beta-lactam", "BETA-LACTAM"],
        }
    )
    mat, _ = transform_amrfinder_annotations(dup_mixed, feats_e4)
    assert mat.loc["S1", "acq__blaTEM-1"] == 1
    assert mat.loc["S1", "fam__blaTEM"] == 1
    assert mat.loc["S1", "cls__BETA-LACTAM"] == 1
    assert mat.loc["S1", "mut__gyrA_S83L"] == 0


def test_api_returns_503_when_engine_uninitialized() -> None:
    app = create_app(engine=None, registry_path=Path("/nonexistent/registry.json"))
    client = TestClient(app)
    assert client.get("/health").json()["status"] == "degraded"
    assert client.get("/models").status_code == 503
    assert client.post("/predict", json={"sample_id": "S1", "antibiotic": "ampicillin", "features": {}}).status_code == 503


def test_clean_process_api_import_and_health() -> None:
    code = (
        "from fastapi.testclient import TestClient; "
        "from src.api.main import app; "
        "r = TestClient(app).get('/health'); "
        "assert r.status_code == 200, r.text; "
        "print(r.json()['status'])"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    assert proc.stdout.strip() == "ok"


def test_large_batch_no_shap_by_default_and_shap_per_model_family() -> None:
    if not DEFAULT_REGISTRY_PATH.is_file():
        pytest.skip("Packaged Phase 3.4 models not generated yet.")

    engine = AMRPredictionEngine(registry_path=DEFAULT_REGISTRY_PATH)

    # Large batch (200 rows) without SHAP runs cleanly
    amp_feats = engine.registry.get_entry("ampicillin").required_features
    rng = np.random.default_rng(7)
    big_df = pd.DataFrame(
        rng.integers(0, 2, size=(200, len(amp_feats))),
        columns=amp_feats,
        index=[f"BIG_{i}" for i in range(200)],
    )
    batch_res = engine.predict_batch("ampicillin", big_df, include_explanations=False)
    assert len(batch_res.predictions) == 200
    assert all(len(p.top_contributing_features) == 0 for p in batch_res.predictions)

    # SHAP explanation on 1 example per active model family (LogisticRegression, RandomForest, XGBoost)
    sample_inputs = {
        "ampicillin": {"acq__blaTEM-1": 1, "fam__blaTEM": 1, "cls__BETA-LACTAM": 1},
        "ciprofloxacin": {"mut__gyrA_S83L": 1, "mut__parC_S80I": 1},
        "gentamicin": {"acq__aac(3)-IId": 1},
    }
    for abx, feat_dict in sample_inputs.items():
        rec = engine.predict_single(abx, f"EX_{abx}", feat_dict, include_explanations=True, top_k_features=5)
        assert len(rec.top_contributing_features) == 5
        assert all(np.isfinite(c.shap_value) for c in rec.top_contributing_features)


def test_phase3_4_1_audit_deliverables_exist_and_pass() -> None:
    audit_dir = Path("data/processed/ml_experiments/phase3_4_1_audit")
    if not (audit_dir / "inference_audit.json").is_file():
        pytest.skip("Phase 3.4.1 audit outputs not generated yet.")

    for fname in (
        "inference_audit.json",
        "feature_reconstruction_audit.tsv",
        "prediction_parity_audit.tsv",
        "model_integrity_audit.tsv",
        "api_validation_audit.tsv",
        "limitations.md",
    ):
        assert (audit_dir / fname).is_file(), f"Missing Phase 3.4.1 audit file: {fname}"

    summary = json.loads((audit_dir / "inference_audit.json").read_text(encoding="utf-8"))
    assert summary["all_sha256_verified"] is True
    assert summary["all_parity_passed"] is True
    assert summary["all_feature_reconstruction_passed"] is True
    assert summary["all_api_checks_passed"] is True
