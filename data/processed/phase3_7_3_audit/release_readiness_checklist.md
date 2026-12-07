# ResistAI — Release Readiness Checklist (`Phase 3.7.3`)

- [x] **README instructions**: `README.md` documents Overview, ML Inference Engine, Explainable AI, Dockerized Deployment, Testing, Provenance, and MIT License.
- [x] **Docker setup documentation**: `docs/DOCKER_ARCHITECTURE.md` and `docs/DOCKER_OPTIMIZATION_AUDIT.md` document multi-stage builds, Nginx reverse proxy, networking, volumes, and `docker compose` commands.
- [x] **PostgreSQL setup documentation**: `docs/DATABASE_SETUP.md` and `docs/DATABASE_ARCHITECTURE.md` document environment variables, startup/shutdown, backup/restore, and destructive volume warnings.
- [x] **API setup instructions**: `docs/ML_INFERENCE_ENGINE.md` and `docs/INFERENCE_VALIDATION_AUDIT.md` document FastAPI startup, endpoints, schemas, and calibration policy.
- [x] **Frontend setup instructions**: `frontend/README.md` and `frontend/.env.example` document `VITE_API_BASE_URL`, `npm install`, `npm run dev`, `tsc`, `eslint`, and `vite build`.
- [x] **Environment variable documentation**: `.env.example` documents all required DB, JWT, CORS, upload, and model environment variables with placeholders only.
- [x] **Migration instructions**: `alembic upgrade head` documented in `docs/DATABASE_SETUP.md` and `docs/DOCKER_ARCHITECTURE.md`.
- [x] **Test commands**: `python -m pytest -q` (91 passing tests) and frontend `npx tsc -b && npm run lint && npm run build` documented.
- [x] **Data provenance documentation**: `docs/DATA_PROVENANCE.md`, `THIRD_PARTY_NOTICES.md`, `data/external/ncbi_pathogen_detection/manifests/source_manifest.json`, and `data/processed/ecoli_500_v2/cohort_manifest.json` present and preserved.
- [ ] **Git hygiene before commit**: Apply approved `.gitignore` rules for `data/external/**/raw/` (`540.29 MB`) before staging files.
