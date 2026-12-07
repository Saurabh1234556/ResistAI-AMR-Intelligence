# ResistAI — Phase 3.4.1 Inference Validation & Production Readiness Audit

## 1. Audit Scope

This audit verified the Phase 3.4 inference engine (`src/ml/inference/`), FastAPI service (`src/api/`), Streamlit inference page (`ui/ml_inference.py`), and packaged Phase 3.2.1 models (`data/processed/ml_experiments/phase3_4_models/`) against the validated Phase 3.2.1 training pipeline and Phase 3.3 XAI implementation.

---

## 2. Defects Discovered & Corrected

1. **Raw AMRFinderPlus Missing-Column & Null Validation**:
   - `validate_amrfinder_annotations` did not reject null/empty `sample_id` or `gene_symbol` values, nor reject `E4`/`E5` models when `fam__` / `cls__` columns were missing without `ReferenceGeneCatalog.txt` fallback.
   - **Fix**: Enforced non-null `sample_id`/`gene_symbol` checks, added `ReferenceGeneCatalog.txt` enrichment in `transform_amrfinder_annotations`, added uppercase normalization for `cls__*`, and enforced rejection when `fam__`/`cls__` cannot be reconstructed.
2. **Runtime Dependencies (`requirements.txt`)**:
   - `requirements.txt` omitted `scikit-learn`, `xgboost`, `shap`, `joblib`, `fastapi`, `uvicorn`, `pydantic`, and `httpx`.
   - **Fix**: Added all required runtime dependencies with verified minimum versions.
3. **FastAPI Uninitialized Engine Guard**:
   - `/models` and `/predict` routes lacked a `503 Service Unavailable` guard when `app.state.engine` is `None`.
   - **Fix**: Added `_require_engine()` returning HTTP `503`.

---

## 3. Verification Results

- **Model Integrity & Parity**: All `8/8` models (`7` primary + exploratory `meropenem`) passed SHA-256 verification, `[0, 1]` class ordering checks, deterministic inference (`diff = 0.0`), and numerical parity (`max_diff <= 5e-7`) against direct training pipelines.
- **Raw Annotation Reconstruction**: Verified exact vector parity and column ordering on duplicate-row, mixed-case, acquired, point-mutation, and intrinsic AMRFinderPlus fixtures.
- **Audit Tables**: Stored in `data/processed/ml_experiments/phase3_4_1_audit/`.

---

## 4. Clean Startup Commands

Start FastAPI service:
```bash
cd ~/Projects/ResistAI
conda activate analysis
uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Start Streamlit dashboard:
```bash
cd ~/Projects/ResistAI
conda activate analysis
streamlit run app.py
```
