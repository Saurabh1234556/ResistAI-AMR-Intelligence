# ResistAI — Docker, PostgreSQL & Database Setup Guide

## 1. Docker & PostgreSQL Container Setup

ResistAI uses an isolated `postgres:16` container defined in `docker-compose.postgres.yml`, bound strictly to `127.0.0.1:5432` with a persistent named volume (`resistai_postgres_data`).

Start PostgreSQL:
```bash
cd <repo-root>
sudo docker compose -f docker-compose.postgres.yml up -d
sudo docker compose -f docker-compose.postgres.yml ps
```

Stop PostgreSQL safely (preserves data volume):
```bash
sudo docker compose -f docker-compose.postgres.yml down
```

> [!CAUTION]
> **Never** run `docker compose down -v`, `docker volume prune`, or `docker system prune --volumes` on an active environment — these commands permanently delete the `resistai_postgres_data` volume and all persisted user/project data.

---

## 2. Environment Variables (`.env`)

Copy `.env.example` to `.env` and configure strong secrets (never commit `.env`):
- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`
- `RESISTAI_DATABASE_URL`: `postgresql+psycopg://resistai_user:<PASSWORD>@127.0.0.1:5432/resistai`
- `RESISTAI_JWT_SECRET`: Long random secret for signing JWT access tokens
- `RESISTAI_JWT_ALGORITHM`: `HS256`
- `RESISTAI_JWT_EXPIRE_MINUTES`: `60`
- `RESISTAI_UPLOAD_DIR`: `data/uploads`
- `RESISTAI_MAX_UPLOAD_BYTES`: `10485760` (10 MB)

---

## 3. Alembic Migrations

```bash
cd <repo-root>
conda activate analysis
alembic upgrade head
alembic current
```

---

## 4. Backup & Restore

Backup:
```bash
sudo docker exec resistai-postgres pg_dump -U resistai_user -d resistai > resistai_backup_$(date +%F).sql
```

Restore:
```bash
sudo docker exec -i resistai-postgres psql -U resistai_user -d resistai < resistai_backup_YYYY-MM-DD.sql
```

---

## 5. Starting Services (Dockerized vs Local)

### Dockerized Application Stack (FastAPI + Nginx React Frontend)
```bash
cd <repo-root>
sudo docker compose -f docker-compose.postgres.yml up -d
sudo docker compose -f docker-compose.app.yml build
sudo docker compose -f docker-compose.app.yml up -d
```
Access the React UI at `http://127.0.0.1:8080` (with `/api/` proxied to FastAPI).

Stop application containers safely:
```bash
sudo docker compose -f docker-compose.app.yml down
```

View logs:
```bash
sudo docker compose -f docker-compose.app.yml logs -f
```

### Local Development / Streamlit (Conda `analysis`)
1. **FastAPI**: `uvicorn src.api.main:app --host 127.0.0.1 --port 8000`
2. **React Frontend**: `cd frontend && npm run dev`
3. **Streamlit** (preserved): `streamlit run app.py`
