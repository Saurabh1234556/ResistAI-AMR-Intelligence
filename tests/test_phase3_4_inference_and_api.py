"""Pytest suite for Phase 3.4: ML inference engine, registry, validation, XAI, and FastAPI."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src.api.main import create_app
from src.ml.inference.feature_transformer import (
    transform_amrfinder_annotations,
    transform_engineered_matrix,
)
from src.ml.inference.feature_validator import validate_engineered_feature_matrix
from src.ml.inference.model_loader import load_verified_model_bundle
from src.ml.inference.model_registry import DEFAULT_REGISTRY_PATH, ModelRegistry, compute_file_sha256
from src.ml.inference.prediction_engine import AMRPredictionEngine
from src.ml.inference.prediction_schema import ModelRegistryEntry
from src.ml.trainers import train_with_grouped_cv_and_calibration


def _build_synthetic_registry(tmp_path: Path) -> tuple[ModelRegistry, list[str]]:
    rng = np.random.default_rng(42)
    feats = ["acq__blaTEM-1", "mut__gyrA_S83L", "int__acrF", "fam__blaTEM", "cls__BETA-LACTAM"]
    X = pd.DataFrame(rng.integers(0, 2, size=(60, len(feats))), columns=feats, index=[f"S_{i}" for i in range(60)])
    y_amp = pd.Series(((X["acq__blaTEM-1"] == 1) | (X["fam__blaTEM"] == 1)).astype(int), index=X.index)
    groups = pd.Series([f"PRJ_{i // 10}" for i in range(60)], index=X.index)

    fit_amp = train_with_grouped_cv_and_calibration(
        X, y_amp, groups, X_test=None, model_name="LogisticRegression", inner_splits=3, seed=42
    )
    art_path = tmp_path / "ampicillin_E4_LogisticRegression.joblib"
    bg_path = tmp_path / "ampicillin_bg.csv.gz"
    X.iloc[:20].to_csv(bg_path, compression="gzip")

    meta = {
        "antibiotic": "ampicillin",
        "validation_tier": "primary",
        "model_algorithm": "LogisticRegression",
        "feature_block": "E4",
        "required_features": feats,
        "model_version": "3.2.1-v1",
        "use_calibrated_probabilities": True,
        "calibration_status": "sigmoid_calibrated (training-only CV)",
        "default_threshold": 0.5,
    }
    joblib.dump(
        {
            "uncalibrated_model": fit_amp["uncalibrated_model"],
            "calibrated_model": fit_amp["calibrated_model"],
            "metadata": meta,
        },
        art_path,
    )
    sha = compute_file_sha256(art_path)
    entry = ModelRegistryEntry(
        antibiotic="ampicillin",
        validation_tier="primary",
        model_algorithm="LogisticRegression",
        feature_block="E4",
        model_artifact_path=str(art_path),
        background_artifact_path=str(bg_path),
        required_features=feats,
        n_features=len(feats),
        preprocessing_config={"steps": ["imputer", "scaler"], "scaling_applied": True},
        training_dataset_version="synthetic-v1",
        training_evaluation_metadata={"inner_cv_pr_auc": 0.98},
        calibration_status="sigmoid_calibrated (training-only CV)",
        use_calibrated_probabilities=True,
        default_threshold=0.5,
        model_version="3.2.1-v1",
        artifact_sha256=sha,
        known_limitations=["Synthetic test model."],
    )
    reg = ModelRegistry(entries={"ampicillin": entry})
    return reg, feats


def test_registry_and_checksum_verification(tmp_path: Path) -> None:
    reg, _ = _build_synthetic_registry(tmp_path)
    assert reg.list_antibiotics() == ["ampicillin"]
    with pytest.raises(KeyError):
        reg.get_entry("vancomycin")

    entry = reg.get_entry("ampicillin")
    bundle = load_verified_model_bundle(entry, verify_checksum=True)
    assert bundle.entry.model_version == "3.2.1-v1"

    # Tampered checksum must be rejected
    bad_entry = entry.model_copy(update={"artifact_sha256": "0" * 64})
    with pytest.raises(ValueError, match="Checksum mismatch"):
        load_verified_model_bundle(bad_entry, verify_checksum=True)


def test_feature_validation_leakage_and_ordering(tmp_path: Path) -> None:
    reg, feats = _build_synthetic_registry(tmp_path)
    engine = AMRPredictionEngine(registry=reg)

    # 1. Missing features rejected by default
    incomplete = pd.DataFrame({"sample_id": ["ISO1"], "acq__blaTEM-1": [1]})
    rep = validate_engineered_feature_matrix(incomplete, feats, allow_missing_as_zero=False)
    assert not rep.is_valid
    assert len(rep.missing_features) == 4

    # 2. Phenotype & metadata leakage rejected
    leaky = pd.DataFrame(
        {"sample_id": ["ISO1"], **{f: [0] for f in feats}, "ast_phenotype": [1]}
    )
    with pytest.raises(ValueError, match="leakage"):
        transform_engineered_matrix(leaky, feats)

    meta_leaky = pd.DataFrame(
        {"sample_id": ["ISO1"], **{f: [0] for f in feats}, "meta__country": ["USA"]}
    )
    with pytest.raises(ValueError, match="Forbidden metadata"):
        transform_engineered_matrix(meta_leaky, feats)

    # 3. Duplicate sample_ids and non-binary values rejected
    dup_df = pd.DataFrame({"sample_id": ["ISO1", "ISO1"], **{f: [0, 1] for f in feats}})
    with pytest.raises(ValueError, match="Duplicate sample_id"):
        transform_engineered_matrix(dup_df, feats)

    non_bin = pd.DataFrame({"sample_id": ["ISO1"], **{f: [2] for f in feats}})
    with pytest.raises(ValueError, match="non-binary"):
        transform_engineered_matrix(non_bin, feats)

    # 4. Column order invariance: shuffled columns yield identical probability
    ordered = pd.DataFrame({"sample_id": ["ISO1"], "acq__blaTEM-1": [1], "mut__gyrA_S83L": [0], "int__acrF": [1], "fam__blaTEM": [1], "cls__BETA-LACTAM": [1]})
    shuffled = ordered[["sample_id"] + list(reversed(feats))]
    r1 = engine.predict_batch("ampicillin", ordered)
    r2 = engine.predict_batch("ampicillin", shuffled)
    assert r1.predictions[0].predicted_resistance_probability == r2.predictions[0].predicted_resistance_probability


def test_amrfinder_annotation_transformation_and_unsupported_types() -> None:
    feats = ["acq__blaTEM-1", "mut__gyrA_S83L", "fam__blaTEM", "cls__BETA-LACTAM"]
    amr_df = pd.DataFrame(
        {
            "sample_id": ["ISO_A", "ISO_A"],
            "Element symbol": ["blaTEM-1", "gyrA_S83L"],
            "Element type": ["AMR", "AMR"],
            "Element subtype": ["AMR", "POINT"],
            "Hierarchy node": ["blaTEM", "gyrA"],
            "Class": ["BETA-LACTAM", "QUINOLONE"],
        }
    )
    mat, report = transform_amrfinder_annotations(amr_df, feats)
    assert report.is_valid
    assert list(mat.columns) == feats
    assert mat.loc["ISO_A", "acq__blaTEM-1"] == 1
    assert mat.loc["ISO_A", "mut__gyrA_S83L"] == 1
    assert mat.loc["ISO_A", "fam__blaTEM"] == 1
    assert mat.loc["ISO_A", "cls__BETA-LACTAM"] == 1

    bad_type = amr_df.copy()
    bad_type["Element type"] = "VIRULENCE"
    with pytest.raises(ValueError, match="Unsupported AMRFinderPlus annotation categories"):
        transform_amrfinder_annotations(bad_type, feats)


def test_threshold_explanations_and_fastapi_endpoints(tmp_path: Path) -> None:
    reg, feats = _build_synthetic_registry(tmp_path)
    engine = AMRPredictionEngine(registry=reg)
    app = create_app(engine=engine)
    client = TestClient(app)

    # GET /health
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"
    assert h.json()["primary_models_count"] == 1

    # GET /models and GET /models/{antibiotic} — must NOT expose filesystem paths
    m_list = client.get("/models")
    assert m_list.status_code == 200
    assert "model_artifact_path" not in m_list.text

    m_detail = client.get("/models/ampicillin")
    assert m_detail.status_code == 200
    assert m_detail.json()["required_features"] == feats

    assert client.get("/models/nonexistent_drug").status_code == 404

    # POST /predict with SHAP explanations
    pred = client.post(
        "/predict",
        json={
            "sample_id": "TEST_01",
            "antibiotic": "ampicillin",
            "features": {"acq__blaTEM-1": 1, "fam__blaTEM": 1, "cls__BETA-LACTAM": 1},
            "include_explanations": True,
            "top_k_features": 3,
        },
    )
    assert pred.status_code == 200
    body = pred.json()
    assert 0.0 <= body["predicted_resistance_probability"] <= 1.0
    assert body["model_version"] == "3.2.1-v1"
    assert len(body["top_contributing_features"]) == 3

    # Threshold behavior
    low_t = client.post(
        "/predict",
        json={"sample_id": "TEST_01", "antibiotic": "ampicillin", "features": {"acq__blaTEM-1": 1}, "threshold": 0.01, "include_explanations": False},
    )
    high_t = client.post(
        "/predict",
        json={"sample_id": "TEST_01", "antibiotic": "ampicillin", "features": {"acq__blaTEM-1": 1}, "threshold": 0.9999, "include_explanations": False},
    )
    assert low_t.json()["binary_prediction"] == 1
    assert high_t.json()["binary_prediction"] == 0

    # POST /predict/batch without SHAP by default
    batch = client.post(
        "/predict/batch",
        json={
            "antibiotic": "ampicillin",
            "records": [
                {"sample_id": "B1", **{f: 1 for f in feats}},
                {"sample_id": "B2", **{f: 0 for f in feats}},
            ],
        },
    )
    assert batch.status_code == 200
    assert len(batch.json()["predictions"]) == 2
    assert batch.json()["predictions"][0]["top_contributing_features"] == []

    # Leakage rejected with 400
    bad = client.post(
        "/predict",
        json={"sample_id": "BAD", "antibiotic": "ampicillin", "features": {"ast_phenotype": 1}},
    )
    assert bad.status_code == 400


def test_packaged_phase3_4_registry_and_calibration_policy() -> None:
    if not DEFAULT_REGISTRY_PATH.is_file():
        pytest.skip("Packaged Phase 3.4 models not generated yet.")

    engine = AMRPredictionEngine(registry_path=DEFAULT_REGISTRY_PATH)
    primary = engine.registry.list_antibiotics(include_exploratory=False)
    all_abx = engine.registry.list_antibiotics(include_exploratory=True)
    assert len(primary) == 7
    assert "meropenem" in all_abx
    assert engine.registry.get_entry("meropenem").validation_tier == "exploratory_only"

    # Ciprofloxacin calibration degraded Brier in Phase 3.2.1 -> must use uncalibrated probabilities
    assert engine.registry.get_entry("ciprofloxacin").use_calibrated_probabilities is False
    assert engine.registry.get_entry("ampicillin").use_calibrated_probabilities is True

    app = create_app(engine=engine)
    client = TestClient(app)
    res = client.post(
        "/predict",
        json={
            "sample_id": "E2E_AMP",
            "antibiotic": "ampicillin",
            "features": {"acq__blaTEM-1": 1, "fam__blaTEM": 1, "cls__BETA-LACTAM": 1},
            "include_explanations": True,
        },
    )
    assert res.status_code == 200
    assert 0.0 <= res.json()["predicted_resistance_probability"] <= 1.0
