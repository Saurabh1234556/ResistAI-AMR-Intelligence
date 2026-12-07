# ResistAI — Database Architecture (`Phase 3.6`)

## 1. Overview

Phase 3.6 introduces PostgreSQL-backed persistence using **SQLAlchemy 2.x** (`src/db/models.py`) and **Alembic** migrations (`alembic/versions/0001_initial_schema.py`) without altering existing scientific datasets, ML model logic, or historical experiment artifacts.

---

## 2. Normalized Schema (7 Tables)

1. **`users`**: `id` (UUID PK), `email` (unique, indexed), `password_hash` (Argon2id), `is_active`, `created_at`, `updated_at`.
2. **`projects`**: `id` (UUID PK), `owner_id` (`FK -> users.id`, `ON DELETE CASCADE`, indexed), `name`, `description`, `status`, `created_at`, `updated_at`, `UniqueConstraint(owner_id, name)`.
3. **`datasets`**: `id` (UUID PK), `project_id` (`FK -> projects.id`, `ON DELETE CASCADE`, indexed), `name`, `source`, `file_format`, `file_size`, `sha256` (indexed), `storage_path` (nullable; populated only when `retain_raw_file=True`), `validation_status`, `metadata_json` (`JSONB` on PostgreSQL), `created_at`.
4. **`prediction_records`**: `id` (UUID PK), `project_id` (`FK -> projects.id`, `ON DELETE CASCADE`), `user_id` (`FK -> users.id`, `ON DELETE CASCADE`), `antibiotic` (indexed), `model_name`, `model_version`, `feature_block`, `probability`, `classification`, `threshold`, `input_type`, `input_sha256`, `feature_schema_version`, `created_at`. Raw input vectors are **not** stored by default.
5. **`analysis_records`**: `id` (UUID PK), `project_id` (`FK -> projects.id`, `ON DELETE CASCADE`), `user_id` (`FK -> users.id`, `ON DELETE CASCADE`), `analysis_type`, `dataset_id` (`FK -> datasets.id`, `ON DELETE SET NULL`), `status` (`pending`/`running`/`completed`/`failed`), `parameters_json`, `result_summary_json`, `error_message` (sanitized), `created_at`, `completed_at`.
6. **`reports`**: `id` (UUID PK), `project_id` (`FK -> projects.id`, `ON DELETE CASCADE`), `analysis_id` (`FK -> analysis_records.id`, `ON DELETE SET NULL`), `report_type`, `storage_path`, `sha256`, `created_at`.
7. **`audit_events`**: `id` (UUID PK), `user_id` (`FK -> users.id`, `ON DELETE SET NULL`), `project_id` (`FK -> projects.id`, `ON DELETE CASCADE`), `event_type`, `resource_type`, `resource_id`, `created_at`.

---

## 3. Ownership Isolation & Security

- Passwords are hashed with **Argon2id** (`argon2-cffi`).
- Authentication uses signed **JWT** bearer tokens (`PyJWT`, `HS256`) with configurable expiration (`RESISTAI_JWT_EXPIRE_MINUTES`).
- Every project-scoped route verifies `project.owner_id == current_user.id`, returning HTTP `403` on cross-user access attempts and HTTP `401` on missing/expired/invalid tokens.
