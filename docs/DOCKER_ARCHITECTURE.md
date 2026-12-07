# ResistAI — Docker Container Architecture (`Phase 3.7.1`)

## 1. Overview

ResistAI's containerized deployment consists of three services across two Compose files:
- **`docker-compose.postgres.yml`**: Isolated `postgres:16` (`resistai-postgres`) bound to `127.0.0.1:5432` with persistent named volume `resistai_postgres_data`.
- **`docker-compose.app.yml`**:
  - **`backend`** (`Dockerfile.backend`): Multi-stage `python:3.12-slim` image installing CPU-only API dependencies from `requirements-api.txt` (using `xgboost-cpu==3.4.0` and `scikit-learn==1.9.0`, excluding Streamlit/UI-only packages while keeping `requirements.txt` intact for Conda + Streamlit), running `uvicorn src.api.main:app` as non-root user `resistai` (`UID 10001`).
  - **`frontend`** (`frontend/Dockerfile`): Multi-stage `node:22-alpine` build → `nginx:1.27-alpine` runtime serving the React SPA on `127.0.0.1:8080:80` and reverse-proxying `/api/` → `http://backend:8000/`.

---

## 2. Networking & Security

- **`resistai_app_net`**: Internal bridge network connecting `frontend` and `backend`. `backend` is exposed only on `expose: ["8000"]` (not published to host).
- **`resistai_pg_net`** (`resistai_default` external network): Connects `backend` to `resistai-postgres:5432` using Docker DNS (never `127.0.0.1` inside the backend container).
- **Secrets**: Credentials (`POSTGRES_PASSWORD`, `RESISTAI_JWT_SECRET`) are injected at runtime via `.env` and never baked into images or `.dockerignore`-excluded layers.
- **Read-only ML & Cohort Mounts**: `phase3_4_models`, `phase3_3_xai`, and `ecoli_500_v2` are mounted `:ro`, while user uploads & reports persist in the `resistai_uploads` volume.
- **Nginx Hardening (`frontend/nginx.conf`)**: `server_tokens off`, `client_max_body_size 12m`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and 30-day immutable caching on `/assets/`.

---

## 3. Commands

### Start PostgreSQL
```bash
sudo docker compose -f docker-compose.postgres.yml up -d
```

### Run Alembic Migrations
```bash
conda activate analysis
alembic upgrade head
```

### Build & Start Application Containers
```bash
sudo docker compose -f docker-compose.app.yml build
sudo docker compose -f docker-compose.app.yml up -d
sudo docker compose -f docker-compose.app.yml ps
sudo docker compose -f docker-compose.app.yml logs -f
```

### Stop Application Containers (preserves volumes)
```bash
sudo docker compose -f docker-compose.app.yml down
```

### Run Streamlit Separately (Conda)
```bash
conda activate analysis
streamlit run app.py
```
