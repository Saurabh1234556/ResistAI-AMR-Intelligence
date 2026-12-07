"""Tests for Phase 3.5 read-only XAI and analytics FastAPI endpoints."""

from fastapi.testclient import TestClient

from src.api.main import app


def test_xai_and_analytics_endpoints_for_frontend() -> None:
    client = TestClient(app)

    assert client.get("/health").status_code == 200

    xai_ov = client.get("/xai/overview")
    assert xai_ov.status_code == 200
    assert len(xai_ov.json()["fold_stability"]) == 8

    xai_amp = client.get("/xai/ampicillin")
    assert xai_amp.status_code == 200
    assert len(xai_amp.json()["top_features"]) == 20

    ds = client.get("/analytics/datasets")
    assert ds.status_code == 200
    assert len(ds.json()) >= 1

    ov = client.get("/analytics/overview?dataset_id=ecoli_500_v2")
    assert ov.status_code == 200
    assert ov.json()["metrics"]["unique_samples"] == 500

    genes = client.get("/analytics/genes?dataset_id=ecoli_500_v2&limit=10")
    assert genes.status_code == 200
    assert len(genes.json()["gene_prevalence"]) == 10

    prof = client.get("/analytics/resistance-profiles?dataset_id=ecoli_500_v2")
    assert prof.status_code == 200
    assert len(prof.json()["class_summary"]) > 0

    sp = client.get("/analytics/species?dataset_id=ecoli_500_v2")
    assert sp.status_code == 200
    assert sp.json()["eligible"] is False

    co = client.get("/analytics/cooccurrence?dataset_id=ecoli_500_v2")
    assert co.status_code == 200
    assert co.json()["eligible"] is True

    surv = client.get("/analytics/surveillance?dataset_id=ecoli_500_v2")
    assert surv.status_code == 200
    assert surv.json()["temporal_eligible"] is True

    reps = client.get("/analytics/reports")
    assert reps.status_code == 200
    assert len(reps.json()) >= 1

    rep_content = client.get("/analytics/reports/content?report_id=docs/EXPLAINABLE_AI.md")
    assert rep_content.status_code == 200
    assert "Explainable AI" in rep_content.json()["content"]
