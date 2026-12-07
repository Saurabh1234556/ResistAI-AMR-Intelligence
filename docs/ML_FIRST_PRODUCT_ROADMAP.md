# ResistAI — ML-First Product Architecture & Development Roadmap

**Target Role Positioning**: AI/ML Engineer in Healthcare & Biotechnology (Secondary: Bioinformatics & Computational Biology)  
**Baseline Version**: ResistAI `v0.5.0` + NCBI *E. coli* Real-world Cohort (`ecoli_500_v2`)

---

## 1. Current Architecture Audit (Existing vs. Planned)

### Existing Implemented Capabilities
* **Data Ingestion & Parsers** (`src/parsers/`): Clean-room parsers for AMRFinderPlus TSV, CARD RGI TSV/JSON, and generic CSV/TSV; NCBI Pathogen Detection acquisition & 15-point validation (`src/acquisition/`).
* **Canonical Schema & Validation** (`src/schema.py`, `src/validation.py`): Unified schema with strict provenance (`Published Reference`, `NCBI Pathogen Detection — Published Surveillance Data`, `User Uploaded`, `Synthetic Demonstration`).
* **Curated Real-world Cohort** (`data/processed/ecoli_500_v2/`): `500` *E. coli* isolates (`seed=42` from `516,776` candidates), `4,437` AMR detections, `244` determinants classified into `130` acquired genes, `107` point mutations, `6` intrinsic `plus`-scope genes, and `1` unclassified HMM call.
* **Analytics & Stratified Networks** (`src/analytics/`): Diversity, core/accessory, complete-family BH co-occurrence networks, sensitivity analyses, and metadata bias audits.
* **Application & Reporting** (`app.py`, `ui/`, `src/reporting/`): 9-page dark-navy Streamlit dashboard with PDF, XLSX, and CSV exports, backed by 55 passing `pytest` tests.

### Current Gaps for ML-First Productization
* No matched experimental AST label ingestion pipeline yet (assessed in Phase 2.4; `10,779` non-overlapping NCBI *E. coli* candidates identified).
* No modular feature engineering pipeline (`src/ml/features.py`) separating acquired, mutation, intrinsic, and metadata blocks with leakage guards.
* No supervised benchmarking, calibration, SHAP explainability, unsupervised embedding/clustering UI, experiment tracking, or REST API/Docker deployment.

---

## 2. Target ML-First Architecture

```mermaid
flowchart LR
    RAW[NCBI AST / EMBL-EBI / User Uploads] --> ING[A. Ingestion & Harmonization]
    ING --> FE[B. Genomic Feature Engineering]
    FE --> DS[C. ML Dataset & Group/Stratified Splits]
    DS --> TR[D. Model Training & Calibration: LR, RF, XGBoost, SVM]
    DS --> UN[F2. Unsupervised: PCA, UMAP, K-Means, HClust, DBSCAN]
    TR --> XAI[E. Explainable AI: SHAP Global & Local]
    TR --> REG[G. Experiment Tracking & Model Registry]
    TR --> INF[F1. Prediction & Inference Service]
    XAI --> BIO[H. Biological Interpretation & Provenance Guardrails]
    INF --> UI[Streamlit ML Views & FastAPI + Docker]
```

---

## 3. Proposed Folder Structure (Additive to Existing `src/`)

```text
ResistAI/
├── configs/
│   └── ml_benchmark.yaml           # Reproducible seeds, CV folds, model grids, thresholds
├── src/
│   ├── ml/
│   │   ├── __init__.py
│   │   ├── dataset_manager.py      # Module C: Group/stratified splits, leakage checks
│   │   ├── features.py             # Module B: Separate feature blocks + provenance
│   │   ├── trainers.py             # Module D: LR, RF, XGBoost, SVM + calibration
│   │   ├── evaluation.py           # ROC-AUC, PR-AUC, F1, Brier score, calibration curves
│   │   ├── explainability.py       # Module E: SHAP global, local, and interaction values
│   │   ├── unsupervised.py         # PCA, UMAP, K-means, Hierarchical, DBSCAN
│   │   ├── predictor.py            # Module F: Inference + confidence + SHAP explanation
│   │   └── tracking.py             # Module G: Lightweight JSON/MLflow experiment logger
│   └── api/                        # Milestone 8: FastAPI schemas & prediction endpoints
├── ui/
│   ├── ml_benchmarking.py          # Interactive model comparison, ROC/PR, calibration
│   ├── ml_explainability.py        # SHAP summary & per-isolate waterfall explanations
│   └── unsupervised_explorer.py    # PCA/UMAP + clustering explorer
└── tests/
    └── test_ml_*.py                # Leakage, split integrity, calibration, SHAP tests
```

---

## 4. ML Module Interfaces (Planned)

* **Module A (Data Ingestion & Harmonization)**: `harmonize_ast_phenotypes(raw_ast_df, *, drop_nd=True, intermediate_policy="exclude") -> pd.DataFrame` — preserves raw antibiotic, MIC, operator, disk diffusion, standard (`CLSI`/`EUCAST`), and lab metadata.
* **Module B (Feature Engineering)**: `build_feature_blocks(detections_df, isolates_df, det_class_df) -> FeatureBundle` — returns separate DataFrames (`acquired`, `mutations`, `intrinsic`, `gene_families`, `drug_classes`, `metadata`) indexed by `sample_id` with block provenance.
* **Module C (ML Dataset Management)**: `create_leakage_safe_splits(X, y, groups, *, test_size=0.2, n_splits=5, seed=42) -> SplitBundle` — uses `StratifiedGroupKFold` (grouped by `bioproject_acc` / `biosample_accession` / SNP cluster when available) and asserts zero isolate overlap between train and test.
* **Module D (Training & Evaluation)**: `train_and_calibrate_models(split_bundle, model_configs) -> BenchmarkResult` — supports `LogisticRegression`, `RandomForestClassifier`, `XGBClassifier`, `SVC(probability=True)` with `CalibratedClassifierCV` and `class_weight="balanced"` / `scale_pos_weight`.
* **Module E (Explainable AI)**: `compute_shap_explanations(fitted_pipeline, X_test) -> ShapBundle` — `LinearExplainer` / `TreeExplainer` / `KernelExplainer` outputting global mean `|SHAP|`, per-sample explanations, and top interactions.
* **Module F (Prediction & Inference)**: `predict_isolate_resistance(model_artifact, feature_row) -> PredictionResult` — returns calibrated probability, binary call, top SHAP contributors, and explicit genotypic-prediction disclaimer.
* **Module G (Experiment Tracking)**: `log_experiment_run(config, metrics, artifacts)` — writes structured local JSON/YAML runs initially, with optional `mlflow` backend when enabled.
* **Module H (Biological Interpretation)**: Annotates top SHAP features with `determinant_category`, `gene_family`, `drug_class`, and `annotation_provenance` while prohibiting causal claims.

---

## 5. Feature Engineering Plan & Leakage Safeguards

1. **Separated Feature Blocks** (never silently concatenated without block prefixes `acq__`, `mut__`, `int__`, `fam__`, `cls__`, `meta__`):
   * Binary acquired-gene matrix (`acq__*`)
   * Binary mutation-allele matrix (`mut__*`)
   * Binary intrinsic `plus`-scope matrix (`int__*`)
   * Gene-family & drug-class count/binary rollups (`fam__*`, `cls__*`)
   * Optional isolate metadata (`meta__collection_year`, `meta__country` — excluded in genotype-only benchmarks to prevent geographic label leakage).
2. **Leakage & Duplicate Safeguards**:
   * Deduplicate on `biosample_accession` and `asm_acc` before splitting.
   * Fit all encoders, variance-threshold selectors, and scalers strictly inside `sklearn.pipeline.Pipeline` per training fold.
   * Assert `set(train_ids).isdisjoint(set(test_ids))` and zero overlap with `ecoli_500_v2` when using external validation.

---

## 6. Dataset & Label Requirements

* **No Supervised Training Without AST Labels**: Supervised phenotype models will **not** be trained until matched experimental AST labels (`R`/`S`, with explicit `I` handling) are acquired from NCBI Pathogen Detection AST (`10,779` non-overlapping *E. coli* isolates) or EMBL-EBI CABBAGE `2026-07` (`phenotype_genotype_merged.csv.gz`).
* **Per-Antibiotic Binary Targets**: Train antibiotic-specific models (e.g., `ciprofloxacin`, `ampicillin`, `ceftriaxone`, `gentamicin`, `trimethoprim-sulfamethoxazole`) rather than collapsing across drugs with incompatible breakpoints.

---

## 7. Model Evaluation & Unsupervised Learning Strategy

* **Supervised Evaluation**: Nested or group-stratified CV for hyperparameter tuning + untouched held-out test set reporting **ROC-AUC**, **PR-AUC**, **F1**, **Balanced Accuracy**, **Sensitivity/Specificity**, **Brier Score**, and **Reliability/Calibration Curves**.
* **Unsupervised Learning (`src/ml/unsupervised.py`)**: Exploratory `PCA`, `UMAP`, `KMeans`, `AgglomerativeClustering`, and `DBSCAN` on binary resistance profiles. Outputs are explicitly labeled as exploratory similarity patterns, **not** bacterial phylogenetic lineages or transmission clusters.

---

## 8. Development Dependencies (Verified Against `analysis` Env)

* **Already Installed in `analysis`**: `scikit-learn` (`1.9.0`), `xgboost` (`3.4.0`), `shap` (`0.52.0`), `umap-learn` (`0.5.12`), `uvicorn` (`0.52.0`), `pydantic` (`2.13.4`), `pandas`, `numpy`, `scipy`, `plotly`, `networkx`, `streamlit`.
* **Optional Future Additions (Not Yet Installed)**: `mlflow` (when moving beyond local JSON/YAML tracking) and `fastapi` (Milestone 8 REST API).

---

## 9. Prioritized Implementation Order

1. **ML Data Engineering**: AST phenotype harmonization & zero-leakage dataset builder (`src/ml/dataset_manager.py`).
2. **Feature Engineering**: Modular block builders & provenance tracking (`src/ml/features.py`).
3. **ML Benchmarking Framework**: LR, RF, XGBoost, SVM + calibration (`src/ml/trainers.py`, `evaluation.py`).
4. **Explainable AI & Unsupervised**: SHAP + PCA/UMAP/clustering (`src/ml/explainability.py`, `unsupervised.py`).
5. **External Genotype–Phenotype Integration**: Acquire & harmonize NCBI AST + EMBL-EBI `2026-07` labels.
6. **Supervised AMR Prediction**: Train per-antibiotic calibrated models and log benchmark runs.
7. **Interactive ML Dashboard**: Add Benchmarking, SHAP Explainability, and Unsupervised Explorer pages to `app.py`.
8. **REST API & Frontend Modernization**: FastAPI prediction service (`src/api/`).
9. **Docker Deployment & CI/CD**: `Dockerfile`, GitHub Actions (`pytest` + lint + container build).

---

## 10. Testing & Deployment Plan

* **Automated Tests**: Unit tests for zero train/test leakage, group-split integrity, pipeline-only scaling, calibration output bounds `[0, 1]`, SHAP shape alignment, and deterministic seeds.
* **CI/CD**: GitHub Actions running `python -m pytest -q` on every push/PR, followed by containerized Streamlit + FastAPI builds.
