# ResistAI — ML Inference Engine & FastAPI Service (`Phase 3.4`)

## 1. Architecture Overview

The Phase 3.4 inference stack packages the validated **Phase 3.2.1** models and **Phase 3.3** SHAP explainability modules into a modular, reproducible prediction engine (`src/ml/inference/`), a REST API (`src/api/`), and a Streamlit UI module (`ui/ml_inference.py`).

- **Authoritative Model Selection**: Phase 3.2.1 (`data/processed/ml_experiments/phase3_2_1/revised_benchmark_results.tsv`), selected strictly via training-only BioProject-grouped inner CV (`inner_cv_pr_auc`).
- **Packaged Artifacts**: `data/processed/ml_experiments/phase3_4_models/` (`registry.json`, `.joblib` bundles, and 200-row training `backgrounds/` for on-demand SHAP).

---

## 2. Supported Antibiotics & Calibration Policy

- **7 Primary Antibiotics**: `ampicillin` (`E4` / `LogisticRegression`), `ciprofloxacin` (`E3` / `RandomForest`), `gentamicin` (`E1` / `XGBoost`), `trimethoprim-sulfamethoxazole` (`E4` / `XGBoost`), `tetracycline` (`E4` / `XGBoost`), `ceftriaxone` (`E4` / `XGBoost`), `amoxicillin-clavulanic acid` (`E4` / `XGBoost`).
- **1 Exploratory Antibiotic**: `meropenem` (`E4` / `XGBoost`, clearly flagged `validation_tier = "exploratory_only"` due to 1.62% resistant prevalence).
- **Calibration Policy**: Probability calibration (`CalibratedClassifierCV(method="sigmoid")`) is used **only** when validated in Phase 3.2.1 (`calibration_improved_or_neutral = True`). For `ciprofloxacin` (`E3 / RandomForest`), sigmoid calibration degraded Brier score (`0.0503 -> 0.0662`), so the engine serves **uncalibrated** RandomForest probabilities.
- **Thresholds**: Default `0.5`, configurable per request (`0 < threshold < 1`), never tuned on inference data.

---

## 3. Supported Input Formats & Validation

1. **Engineered Genomic Feature Matrix (`engineered_matrix`)**:
   - Tabular rows with `sample_id` and binary (`0`/`1`) features matching `acq__*`, `mut__*`, `int__*`, `fam__*`, `cls__*`.
   - Enforces exact training feature order, rejects missing/NaN values, rejects non-binary values, rejects duplicate `sample_id`s, and rejects phenotype/AST/MIC/metadata columns (`meta__*`, `ast_phenotype`, `binary_label`, etc.).
2. **AMRFinderPlus Annotation Table (`amrfinder_annotations`)**:
   - Maps standard AMRFinderPlus rows (`sample_id` / `Name`, `Element symbol`, `Element type`, `Element subtype`, `Hierarchy node`, `Class`) into the exact training binary schema.
   - Rejects unsupported annotation categories (e.g., `VIRULENCE`, `STRESS`) and logs unmapped symbols as warnings.

---

## 4. Explainability Integration

- When `include_explanations=True` (default `True` for single-isolate `/predict`, `False` for `/predict/batch`), Phase 3.3 `compute_shap_explanations` explains the uncalibrated base pipeline against the saved 200-row training background sample and links features to `ReferenceGeneCatalog.txt`.
- Explanations are explicitly labeled as **model feature attribution (SHAP), not causal biological evidence**.

---

## 5. FastAPI Endpoints & Local Execution

Start the API locally:

```bash
cd ~/Projects/ResistAI
conda activate analysis
uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Endpoints:
- `GET /health`: Service health and supported primary/exploratory antibiotics.
- `GET /models`: Public-safe metadata for all registered models (omits internal filesystem paths).
- `GET /models/{antibiotic}`: Detailed metadata, required feature list, calibration status, and limitations.
- `POST /predict`: Single-isolate prediction (`SinglePredictRequest` -> `PredictionRecord`).
- `POST /predict/batch`: Batch prediction (`BatchPredictRequest` -> `BatchPredictionResponse`).

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

---

## 6. Known Limitations

- Predictions are **research and surveillance outputs only** and are **not** clinical antimicrobial susceptibility testing (AST) results.
- Training data is dominated by three NCBI BioProjects (`PRJNA292663`, `PRJNA809394`, `PRJNA966974`).
- `meropenem` is strictly exploratory (`104` resistant vs `6,325` susceptible isolates).
