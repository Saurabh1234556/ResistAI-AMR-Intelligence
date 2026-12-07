# ResistAI — Phase 3.7.3 Repository Hygiene, Data Governance & Release Preparation Audit

## 1. Repository & Data Footprint

- **Tracked modified files**: `10` (`421` insertions, `62` deletions)
- **Untracked top-level entries**: `44` (`54` total `git status --short` entries)
- **Data directory sizes**:
  - `data/external/`: **`540.29 MB`** (dominated by `PDG000000004.6500.amr.metadata.full.tsv` at `559,978,414` bytes — exceeds GitHub's 100 MB limit)
  - `data/processed/`: **`82.63 MB`** total:
    - `ml_experiments/model_artifacts/` (Phase 3.2 legacy): `58.67 MB` (includes `55.3 MB` `tetracycline_E3_RandomForest.joblib`)
    - `ml_experiments/phase3_4_models/` (Phase 3.4 validated): `12.68 MB` (largest: `5.14 MB`)
    - `ml_experiments/phase3_3_xai/`: `4.15 MB`
    - `ecoli_500_v2/`: `2.51 MB`
    - `ml_datasets/`: `2.25 MB`
  - `data/demo/`: `0.03 MB` | `data/published/`: `0.03 MB` | `data/uploads/`: `0.0 MB` (empty)

---

## 2. Secret & Sensitive-File Audit

- `.env` and `frontend/.env` are confirmed gitignored (`git check-ignore`).
- `.env.example` contains `CHANGE_ME` placeholders only.
- Zero uploaded user files in `data/uploads/` and zero `.pem`/`.key`/`.sql` dumps in the repository.
- Zero real secrets committed in source/config files (`src/db/config.py` contains only explicit `dev-only-insecure-secret-change-in-prod` / `changeme` fallbacks when env vars are unset).

---

## 3. Requirements & Environment Audit

- `requirements.txt`: Preserved with Phase 3.6 DB/Auth/Upload dependencies (`sqlalchemy`, `alembic`, `psycopg[binary]`, `argon2-cffi`, `pyjwt`, `python-multipart`) for the Conda `analysis` + Streamlit environment.
- `requirements-api.txt`: Slim CPU-only FastAPI container dependencies (`xgboost-cpu==3.4.0`, `scikit-learn==1.9.0`), reducing `resistai-backend` image size from `2.01 GB` to `765 MB` while keeping Conda + Streamlit 100% functional.

---

## 4. Commit / Ignore / Decision Recommendations

### A. Recommended to Commit
- All application source: `src/`, `frontend/src/`, `frontend/public/`, `frontend/index.html`, `frontend/package*.json`, `frontend/tsconfig*.json`, `frontend/vite.config.ts`, `frontend/eslint.config.js`, `frontend/.env.example`, `frontend/README.md`
- Configuration & Docker: `.gitignore`, `.dockerignore`, `.env.example`, `requirements.txt`, `requirements-api.txt`, `Dockerfile.backend`, `docker-compose.postgres.yml`, `docker-compose.app.yml`, `frontend/Dockerfile`, `frontend/nginx.conf`, `frontend/.dockerignore`, `alembic.ini`, `alembic/`
- All tests (`tests/`) and documentation (`README.md`, `docs/*.md`)
- Provenance manifests & audit reports: `data/dataset_catalog.json`, `data/external/ncbi_pathogen_detection/manifests/source_manifest.json`, `data/processed/phase3_2_1/`, `data/processed/phase3_4_1_audit/`, `data/processed/frontend_audit/`, `data/processed/phase3_6_audit/`, `data/processed/phase3_6_1_audit/`, `data/processed/phase3_7_1_audit/`, `data/processed/phase3_7_2_audit/`, `data/processed/phase3_7_3_audit/`

### B. Recommended to Ignore (Do Not Commit)
- `data/external/ncbi_pathogen_detection/raw/` (`540 MB` raw NCBI snapshot; exceeds GitHub 100 MB limit)
- `data/processed/ml_experiments/model_artifacts/` (`58.67 MB` superseded Phase 3.2 `.joblib` artifacts)
- `.env`, `frontend/.env`, `data/uploads/*`, `*.sql`, `*.db`, `*.sqlite*`

### C. Applied Phase 3.7.3.1 Decisions & Release Verification

All maintainer decisions have been applied to `.gitignore` and verified against runtime, Docker, and GitHub limits:

1. **Applied `.gitignore` exclusions**:
   - `data/external/ncbi_pathogen_detection/raw/` (`540.29 MB` raw NCBI snapshot)
   - `data/processed/ml_experiments/model_artifacts/` (`58.67 MB` superseded Phase 3.2 artifacts)
   - `*.sqlite`, `*.sql`, `*.dump` (alongside existing `.env`, `frontend/.env`, `data/uploads/*`, `*.db`, `*.sqlite3`, `frontend/node_modules/`, `frontend/dist/`)
2. **Preserved scientific provenance & runtime assets**:
   - `data/dataset_catalog.json` and `data/external/ncbi_pathogen_detection/manifests/source_manifest.json` (contains `source_url`, `original_filename`, `file_size_bytes`, `sha256`, `ncbi_snapshot_id`, `amrfinderplus_version`, `refgene_db_version`, `retrieved_at_utc` for all 3 NCBI resources).
   - `data/processed/ml_experiments/phase3_4_models/`, `data/processed/ecoli_500_v2/`, `data/processed/ml_datasets/`, `data/processed/phase3_3_xai/`, and all phase audit reports remain trackable.
3. **GitHub File Size & Payload Audit** (`data/processed/phase3_7_3_audit/github_file_size_audit.json`, `git_release_inventory.tsv`):
   - Total candidate files for commit (`tracked` + `untracked_included`): **`427`** (`99` tracked + `328` untracked non-ignored)
   - Expected repository payload: **`25.05 MB`**
   - Files > `50 MB`: **`0`** | Files > `100 MB`: **`0`**
   - Largest file: `data/processed/ml_experiments/phase3_4_models/ciprofloxacin_E3_RandomForest.joblib` (`5,136,811` bytes / `4.90 MB`)
4. **Runtime & Docker Asset Integrity** (`data/processed/phase3_7_3_audit/runtime_asset_integrity_audit.json`):
   - All `Dockerfile.backend` `COPY` paths exist and are unignored by Git.
   - `AMRPredictionEngine` loads all `8` registered models (`7` primary + `1` exploratory) cleanly.
   - Live Nginx/FastAPI endpoint `http://127.0.0.1:8080/api/health` returns HTTP `200`.
