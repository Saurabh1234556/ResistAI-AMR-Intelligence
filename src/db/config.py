"""Environment-based database, API, and security configuration for ResistAI."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DatabaseSettings:
    database_url: str
    jwt_secret: str
    jwt_algorithm: str
    jwt_expire_minutes: int
    upload_dir: Path
    max_upload_bytes: int
    app_env: str
    cors_origins: tuple[str, ...]
    model_dir: Path
    log_level: str


def _load_dotenv_if_present() -> None:
    env_file = Path(".env")
    if not env_file.is_file():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def get_database_settings() -> DatabaseSettings:
    """Load database, API, and auth settings from environment variables (and local .env if present)."""
    _load_dotenv_if_present()
    db_url = (
        os.getenv("RESISTAI_DATABASE_URL")
        or os.getenv("DATABASE_URL")
        or "postgresql+psycopg://resistai_user:changeme@127.0.0.1:5432/resistai"
    )
    jwt_secret = os.getenv("RESISTAI_JWT_SECRET") or "dev-only-insecure-secret-change-in-prod"
    jwt_alg = os.getenv("RESISTAI_JWT_ALGORITHM", "HS256")
    jwt_exp = int(os.getenv("RESISTAI_JWT_EXPIRE_MINUTES", "60"))
    upload_dir = Path(os.getenv("RESISTAI_UPLOAD_DIR", "data/uploads"))
    max_bytes = int(os.getenv("RESISTAI_MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
    app_env = os.getenv("RESISTAI_ENV", "development")
    cors_raw = os.getenv(
        "RESISTAI_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173,http://localhost:8080,http://127.0.0.1:8080",
    )
    cors_origins = tuple(o.strip() for o in cors_raw.split(",") if o.strip())
    model_dir = Path(os.getenv("RESISTAI_MODEL_DIR", "data/processed/ml_experiments/phase3_4_models"))
    log_level = os.getenv("RESISTAI_LOG_LEVEL", "INFO")

    return DatabaseSettings(
        database_url=db_url,
        jwt_secret=jwt_secret,
        jwt_algorithm=jwt_alg,
        jwt_expire_minutes=jwt_exp,
        upload_dir=upload_dir,
        max_upload_bytes=max_bytes,
        app_env=app_env,
        cors_origins=cors_origins,
        model_dir=model_dir,
        log_level=log_level,
    )
