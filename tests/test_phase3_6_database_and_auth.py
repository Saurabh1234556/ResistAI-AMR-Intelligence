"""Comprehensive tests for Phase 3.6: PostgreSQL schema, Alembic migrations, auth, ownership, and persistence."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from src.api.main import create_app
from src.auth.security import create_access_token, hash_password, verify_password
from src.db.models import Base
from src.db.session import create_db_engine, make_session_factory
from src.ml.inference.model_registry import DEFAULT_REGISTRY_PATH
from src.ml.inference.prediction_engine import AMRPredictionEngine


def _run_alembic_upgrade(db_url: str) -> None:
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")


def test_alembic_migrations_and_postgresql_ddl(tmp_path: Path) -> None:
    db_file = tmp_path / "mig_test.sqlite"
    db_url = f"sqlite:///{db_file}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "head")
    engine = create_db_engine(db_url)
    from sqlalchemy import inspect

    tables = set(inspect(engine).get_table_names())
    expected = {
        "users",
        "projects",
        "datasets",
        "prediction_records",
        "analysis_records",
        "reports",
        "audit_events",
    }
    assert expected.issubset(tables)

    # Verify PostgreSQL dialect DDL compiles cleanly for all 7 tables
    pg_dialect = postgresql.dialect()
    for table in Base.metadata.tables.values():
        ddl = str(CreateTable(table).compile(dialect=pg_dialect))
        assert "CREATE TABLE" in ddl

    command.downgrade(cfg, "base")
    assert not expected.intersection(set(inspect(engine).get_table_names()))


def test_password_hashing_and_jwt_expiration() -> None:
    pw_hash = hash_password("StrongPass123!")
    assert pw_hash.startswith("$argon2")
    assert verify_password("StrongPass123!", pw_hash) is True
    assert verify_password("WrongPass!", pw_hash) is False

    with pytest.raises(ValueError):
        hash_password("short")


def test_auth_projects_datasets_predictions_and_analyses_e2e(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "app_test.sqlite"
    db_url = f"sqlite:///{db_file}"
    upload_dir = tmp_path / "uploads"
    monkeypatch.setenv("RESISTAI_UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("RESISTAI_MAX_UPLOAD_BYTES", "2048")
    monkeypatch.setenv("RESISTAI_JWT_SECRET", "test-secret-key-for-pytest-only-32bytes")

    _run_alembic_upgrade(db_url)

    ml_engine = (
        AMRPredictionEngine(registry_path=DEFAULT_REGISTRY_PATH)
        if DEFAULT_REGISTRY_PATH.is_file()
        else None
    )
    app = create_app(engine=ml_engine, database_url=db_url)
    client = TestClient(app)

    # 1. Registration & Login
    r1 = client.post("/auth/register", json={"email": "alice@example.org", "password": "Password123!"})
    assert r1.status_code == 201
    assert "password_hash" not in r1.json()
    assert client.post("/auth/register", json={"email": "alice@example.org", "password": "Password123!"}).status_code == 409

    r2 = client.post("/auth/register", json={"email": "bob@example.org", "password": "Password123!"})
    assert r2.status_code == 201

    login_a = client.post("/auth/login", json={"email": "alice@example.org", "password": "Password123!"})
    assert login_a.status_code == 200
    token_a = login_a.json()["access_token"]

    login_b = client.post("/auth/login", json={"email": "bob@example.org", "password": "Password123!"})
    token_b = login_b.json()["access_token"]

    assert client.post("/auth/login", json={"email": "alice@example.org", "password": "wrongpassword"}).status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401

    # Expired token test
    expired_tok = create_access_token(r1.json()["id"], "alice@example.org", expires_minutes=-5)
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {expired_tok}"}).status_code == 401

    hdr_a = {"Authorization": f"Bearer {token_a}"}
    hdr_b = {"Authorization": f"Bearer {token_b}"}

    # 2. Project Ownership Isolation
    assert client.get("/projects").status_code == 401
    proj = client.post("/projects", headers=hdr_a, json={"name": "Alice Study", "description": "E. coli"}).json()
    pid = proj["id"]

    assert client.get(f"/projects/{pid}", headers=hdr_b).status_code == 403
    assert client.patch(f"/projects/{pid}", headers=hdr_b, json={"name": "Hijack"}).status_code == 403
    assert client.delete(f"/projects/{pid}", headers=hdr_b).status_code == 403

    upd = client.patch(f"/projects/{pid}", headers=hdr_a, json={"status": "archived"})
    assert upd.status_code == 200
    assert upd.json()["status"] == "archived"

    # 3. Dataset Registry, Upload Limits & Ownership
    csv_bytes = b"sample_id,acq__blaTEM-1\nS1,1\nS2,0\n"
    ds_res = client.post(
        f"/projects/{pid}/datasets",
        headers=hdr_a,
        files={"file": ("cohort.csv", csv_bytes, "text/csv")},
        data={"retain_raw_file": "true"},
    )
    assert ds_res.status_code == 201
    ds_id = ds_res.json()["id"]
    assert ds_res.json()["raw_file_retained"] is True
    assert client.get(f"/datasets/{ds_id}", headers=hdr_b).status_code == 403

    # Size limit exceeded (413)
    big_bytes = b"sample_id,col\n" + (b"S1,1\n" * 600)
    assert (
        client.post(
            f"/projects/{pid}/datasets",
            headers=hdr_a,
            files={"file": ("big.csv", big_bytes, "text/csv")},
        ).status_code
        == 413
    )

    # Bad extension (400)
    assert (
        client.post(
            f"/projects/{pid}/datasets",
            headers=hdr_a,
            files={"file": ("bad.exe", b"mz", "application/octet-stream")},
        ).status_code
        == 400
    )

    # 4. Prediction Persistence & History (if packaged ML models exist)
    if ml_engine is not None:
        # Unauthenticated with project_id must fail (401)
        assert (
            client.post(
                f"/predict?project_id={pid}",
                json={"sample_id": "S1", "antibiotic": "ampicillin", "features": {"acq__blaTEM-1": 1}},
            ).status_code
            == 401
        )
        # Other user cannot persist into Alice's project (403)
        assert (
            client.post(
                f"/predict?project_id={pid}",
                headers=hdr_b,
                json={"sample_id": "S1", "antibiotic": "ampicillin", "features": {"acq__blaTEM-1": 1}},
            ).status_code
            == 403
        )
        # Alice persists prediction
        p_ok = client.post(
            f"/predict?project_id={pid}",
            headers=hdr_a,
            json={"sample_id": "S1", "antibiotic": "ampicillin", "features": {"acq__blaTEM-1": 1}},
        )
        assert p_ok.status_code == 200

        hist = client.get(f"/projects/{pid}/predictions", headers=hdr_a)
        assert hist.status_code == 200
        assert len(hist.json()) == 1
        pred_id = hist.json()[0]["id"]
        assert client.get(f"/predictions/{pred_id}", headers=hdr_b).status_code == 403
        assert client.delete(f"/predictions/{pred_id}", headers=hdr_a).status_code == 204

    # 5. Analysis & Report Persistence + Safe Failure Recording
    an_ok = client.post(
        f"/projects/{pid}/analyses",
        headers=hdr_a,
        json={"analysis_type": "cohort_overview", "catalog_dataset_id": "ecoli_500_v2", "generate_report": True},
    )
    assert an_ok.status_code == 201
    assert an_ok.json()["status"] == "completed"
    assert len(client.get(f"/projects/{pid}/reports", headers=hdr_a).json()) == 1

    an_fail = client.post(
        f"/projects/{pid}/analyses",
        headers=hdr_a,
        json={"analysis_type": "cohort_overview", "catalog_dataset_id": "nonexistent_ds"},
    )
    assert an_fail.status_code == 201
    assert an_fail.json()["status"] == "failed"

    # 6. Database Rollback Check
    sess_factory = make_session_factory(create_db_engine(db_url))
    with sess_factory() as s:
        from src.db.models import Project

        s.add(Project(owner_id=r1.json()["id"], name="RollbackTest", description=""))
        s.rollback()
        assert s.query(Project).filter_by(name="RollbackTest").first() is None

    # Cleanup dataset & project
    assert client.delete(f"/datasets/{ds_id}", headers=hdr_a).status_code == 204
    assert client.delete(f"/projects/{pid}", headers=hdr_a).status_code == 204
