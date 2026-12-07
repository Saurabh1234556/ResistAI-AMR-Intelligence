"""Live PostgreSQL integration, security, and concurrency tests for Phase 3.6.1."""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, text
from sqlalchemy.exc import IntegrityError

from src.api.main import create_app
from src.auth.security import create_access_token
from src.db.config import get_database_settings
from src.db.models import AuditEvent, Project, User
from src.db.session import create_db_engine, make_session_factory
from src.ml.inference.model_registry import DEFAULT_REGISTRY_PATH
from src.ml.inference.prediction_engine import AMRPredictionEngine


def _postgres_url_or_skip() -> str:
    settings = get_database_settings()
    if not settings.database_url.startswith("postgresql"):
        pytest.skip("RESISTAI_DATABASE_URL is not configured for PostgreSQL.")
    eng = create_db_engine(settings.database_url)
    try:
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        pytest.skip(f"PostgreSQL server unreachable: {exc}")
    finally:
        eng.dispose()
    return settings.database_url


def test_live_postgresql_integration_security_and_concurrency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_url = _postgres_url_or_skip()
    monkeypatch.setenv("RESISTAI_UPLOAD_DIR", str(tmp_path / "pg_uploads"))
    monkeypatch.setenv("RESISTAI_MAX_UPLOAD_BYTES", "4096")

    ml_engine = (
        AMRPredictionEngine(registry_path=DEFAULT_REGISTRY_PATH)
        if DEFAULT_REGISTRY_PATH.is_file()
        else None
    )
    app = create_app(engine=ml_engine, database_url=db_url)
    client = TestClient(app)

    tag = uuid.uuid4().hex[:8]
    email_a = f"pg_alice_{tag}@example.org"
    email_b = f"pg_bob_{tag}@example.org"
    pw = "PgStrongPass123!"

    db_engine = create_db_engine(db_url)
    sess_factory = make_session_factory(db_engine)

    try:
        # 1. Registration, duplicate email rejection, login, JWT expiration & invalid token
        ra = client.post("/auth/register", json={"email": email_a, "password": pw})
        assert ra.status_code == 201
        uid_a = ra.json()["id"]
        assert client.post("/auth/register", json={"email": email_a, "password": pw}).status_code == 409

        rb = client.post("/auth/register", json={"email": email_b, "password": pw})
        assert rb.status_code == 201
        uid_b = rb.json()["id"]

        tok_a = client.post("/auth/login", json={"email": email_a, "password": pw}).json()["access_token"]
        tok_b = client.post("/auth/login", json={"email": email_b, "password": pw}).json()["access_token"]
        hdr_a = {"Authorization": f"Bearer {tok_a}"}
        hdr_b = {"Authorization": f"Bearer {tok_b}"}

        assert client.get("/auth/me", headers=hdr_a).json()["email"] == email_a
        assert client.get("/auth/me", headers={"Authorization": "Bearer bad.tok"}).status_code == 401
        exp_tok = create_access_token(uid_a, email_a, expires_minutes=-1)
        assert client.get("/auth/me", headers={"Authorization": f"Bearer {exp_tok}"}).status_code == 401

        # 2. Project CRUD & owner isolation
        p_res = client.post("/projects", headers=hdr_a, json={"name": f"PG_Proj_{tag}", "description": "Live PG"})
        assert p_res.status_code == 201
        pid = p_res.json()["id"]
        assert client.post("/projects", headers=hdr_a, json={"name": f"PG_Proj_{tag}"}).status_code == 409
        assert client.get(f"/projects/{pid}", headers=hdr_b).status_code == 403
        assert client.patch(f"/projects/{pid}", headers=hdr_b, json={"name": "Nope"}).status_code == 403
        assert client.delete(f"/projects/{pid}", headers=hdr_b).status_code == 403

        # 3. Dataset CSV + TSV + path traversal sanitization + size limit
        ds_csv = client.post(
            f"/projects/{pid}/datasets",
            headers=hdr_a,
            files={"file": ("../../etc/passwd.csv", b"sample_id,acq__blaTEM-1\nS1,1\n", "text/csv")},
            data={"retain_raw_file": "true"},
        )
        assert ds_csv.status_code == 201
        ds_id = ds_csv.json()["id"]
        assert ds_csv.json()["metadata_json"]["n_rows"] == 1

        ds_tsv = client.post(
            f"/projects/{pid}/datasets",
            headers=hdr_a,
            files={"file": ("cohort.tsv", b"sample_id\tacq__blaTEM-1\nS1\t1\n", "text/tab-separated-values")},
            data={"retain_raw_file": "false"},
        )
        assert ds_tsv.status_code == 201
        assert ds_tsv.json()["raw_file_retained"] is False
        assert client.get(f"/datasets/{ds_id}", headers=hdr_b).status_code == 403

        # Oversized & bad extension
        assert (
            client.post(
                f"/projects/{pid}/datasets",
                headers=hdr_a,
                files={"file": ("huge.csv", b"a,b\n" + b"1,2\n" * 1200, "text/csv")},
            ).status_code
            == 413
        )
        assert (
            client.post(
                f"/projects/{pid}/datasets",
                headers=hdr_a,
                files={"file": ("evil.sh", b"#!/bin/sh", "text/plain")},
            ).status_code
            == 400
        )

        # 4. Prediction persistence & parity against ML engine
        if ml_engine is not None:
            direct = ml_engine.predict_single("ampicillin", "PG_S1", {"acq__blaTEM-1": 1, "fam__blaTEM": 1})
            persisted = client.post(
                f"/predict?project_id={pid}",
                headers=hdr_a,
                json={"sample_id": "PG_S1", "antibiotic": "ampicillin", "features": {"acq__blaTEM-1": 1, "fam__blaTEM": 1}},
            )
            assert persisted.status_code == 200
            assert persisted.json()["predicted_resistance_probability"] == direct.predicted_resistance_probability

            batch_res = client.post(
                f"/predict/batch?project_id={pid}",
                headers=hdr_a,
                json={
                    "antibiotic": "ampicillin",
                    "allow_missing_as_zero": True,
                    "records": [{"sample_id": "PG_B1", "acq__blaTEM-1": 1}, {"sample_id": "PG_B2", "acq__blaTEM-1": 0}],
                },
            )
            assert batch_res.status_code == 200

            hist = client.get(f"/projects/{pid}/predictions", headers=hdr_a).json()
            assert len(hist) == 3
            assert all(h["model_version"] == "3.2.1-v1" for h in hist)

        # 5. Analysis, report & audit events
        an_res = client.post(
            f"/projects/{pid}/analyses",
            headers=hdr_a,
            json={"analysis_type": "cohort_overview", "catalog_dataset_id": "ecoli_500_v2", "generate_report": True},
        )
        assert an_res.status_code == 201
        assert an_res.json()["status"] == "completed"
        assert len(client.get(f"/projects/{pid}/reports", headers=hdr_a).json()) == 1

        # 6. PostgreSQL integrity: FK constraint, rollback, and concurrent sessions
        with sess_factory() as s:
            s.add(Project(owner_id="00000000-0000-0000-0000-000000000000", name="BadFK", description=""))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()

            audit_count = len(s.scalars(select(AuditEvent).where(AuditEvent.project_id == pid)).all())
            assert audit_count >= 3

        def _concurrent_read(idx: int) -> int:
            with sess_factory() as s:
                res = s.scalar(select(Project).where(Project.id == pid))
                return 1 if res is not None else 0

        with ThreadPoolExecutor(max_workers=4) as ex:
            counts = list(ex.map(_concurrent_read, range(8)))
        assert sum(counts) == 8

    finally:
        # Clean up only the synthetic test rows created in this test
        with sess_factory() as s:
            s.execute(delete(User).where(User.id.in_([uid_a, uid_b])))
            s.commit()
        db_engine.dispose()
