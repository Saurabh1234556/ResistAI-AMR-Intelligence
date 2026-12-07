# Phase 3.7.1 Full-Stack Integration & Reliability Audit Limitations

1. **Docker container rebuild note**: `MlPredictionPage.tsx` was updated during the audit to invalidate the `project-predictions` TanStack Query cache after prediction submission; rebuild `resistai-frontend` (`sudo docker compose -f docker-compose.app.yml build frontend && sudo docker compose -f docker-compose.app.yml up -d frontend`) when deploying the updated container image.
2. **Backend image size (~2.01 GB)**: Caused by installing the full shared `requirements.txt` (which includes Streamlit, Plotly, Biopython, Numba/SHAP, XGBoost, scikit-learn) plus copying `data/processed/` assets into the image.
3. **Frontend JWT storage**: Stored in `localStorage` (`resistai_token`) for SPA convenience; future hardening can migrate to `HttpOnly` cookies.
4. **Docker container stats & restart**: `sudo docker` requires interactive password in this environment, so `docker stats` / container restart persistence was not re-executed programmatically by the non-interactive agent; container health and `http://127.0.0.1:8080` live endpoints were verified directly.
5. **Non-clinical status**: All ML predictions and SHAP attributions remain research/surveillance outputs only; `meropenem` remains `exploratory_only`.
