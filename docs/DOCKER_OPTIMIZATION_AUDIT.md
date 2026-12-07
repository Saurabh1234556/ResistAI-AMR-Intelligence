# ResistAI — Phase 3.7.2 Docker Backend Image Optimization Audit

## 1. Optimization Summary

| Metric | Before (Phase 3.7.1) | After (Phase 3.7.2) | Change |
| --- | ---: | ---: | ---: |
| `resistai-backend` image size | `2.01 GB` | **`765 MB`** | **-1,245 MB (-61.9%)** |
| `resistai-frontend` image size | `74.7 MB` | `74.7 MB` | Unchanged |
| `resistai-backend` build time | — | `54.8 s` | Measured |

---

## 2. Changes Applied

1. **Separated API dependencies (`requirements-api.txt`)** while preserving `requirements.txt` untouched for Conda + Streamlit:
   - Replaced `xgboost>=3.4.0` (which pulled `242 MB` of `nvidia-nccl-cu13` CUDA libraries) with **`xgboost-cpu==3.4.0`**.
   - Pinned **`scikit-learn==1.9.0`** to match the serialized Phase 3.4.1 models without unpickle version warnings.
   - Excluded Streamlit/UI/offline-only packages (`streamlit`, `pyarrow`, `plotly`, `pydeck`, `altair`, `tornado`, `biopython`, `openpyxl`) from the API image.
2. **Optional version inspection in `src/reporting/report_generator.py`**:
   - Loaded `streamlit`, `plotly`, `openpyxl`, and `Bio` lazily inside `get_environment_versions()`, preserving full version reporting in Conda/Streamlit while allowing the slim API container to import analytics cleanly.
3. **Updated `Dockerfile.backend`**:
   - Installs from `requirements-api.txt` and strips `__pycache__` inside `/opt/venv`.

---

## 3. Prediction & SHAP Parity Verification

All **8/8** models (`7` primary + exploratory `meropenem`) were tested through `http://127.0.0.1:8080/api/predict` against the Phase 3.4.1 `AMRPredictionEngine` baseline (`data/processed/phase3_7_2_audit/prediction_parity_audit.tsv`):
- Probability `abs_diff`: **`0.0`** (`<= 1e-6`) for all 8 antibiotics.
- Classification match: **`True`** for all 8 antibiotics.
- SHAP top-feature `abs_diff`: **`0.0`** (`<= 1e-5`) for all 8 antibiotics.
