# ResistAI

### AI-Powered Antimicrobial Resistance Intelligence Platform

**Machine Learning | Explainable AI | Computational Biology | Genomics**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-TypeScript-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-Vite-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Machine Learning](https://img.shields.io/badge/ML-XGBoost%20%7C%20SHAP-FF6F00)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

ResistAI is a full-stack computational biology and machine learning platform for **research and genomic surveillance of antimicrobial resistance (AMR)**. It integrates curated NCBI Pathogen Detection *Escherichia coli* genomic data, deterministic feature engineering, calibrated multi-antibiotic ML inference, SHAP-based model explainability, statistical co-occurrence network analysis, and PostgreSQL-backed project and dataset persistence.

> **Research & Surveillance Notice:** ResistAI outputs are statistical ML and genomic associations trained on public NCBI isolates. They are **not** clinical antimicrobial susceptibility testing (AST) or MIC results and must **not** be used to guide patient treatment or clinical diagnosis.

---

## Application Preview

### Overview Dashboard
![ResistAI Overview Dashboard](docs/screenshots/03-dashboard.png)

### ML Resistance Prediction & Batch Inference
<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/06-ml-prediction.png" alt="ML Prediction Input" />
      <p align="center"><em>Multi-antibiotic selector, threshold control, and single/batch inference</em></p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/07-prediction-results.png" alt="ML Prediction Results" />
      <p align="center"><em>Validated prediction outputs, schema diagnostics, and CSV export</em></p>
    </td>
  </tr>
</table>

### Explainable AI (SHAP) & AMR Analytics
<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/08-explainable-ai.png" alt="Explainable AI SHAP" />
      <p align="center"><em>Model-specific SHAP feature attributions and biological determinants</em></p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/09-amr-analytics.png" alt="AMR Resistance Profiles" />
      <p align="center"><em>Antimicrobial drug-class and resistance profile distributions</em></p>
    </td>
  </tr>
</table>

### Genomics, Co-occurrence & Surveillance
<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/10-genomics-analytics.png" alt="Gene Explorer" />
      <p align="center"><em>Gene Explorer: prevalence, alleles, and determinant classification</em></p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/13-cooccurrence-network.png" alt="Co-occurrence Network" />
      <p align="center"><em>Statistical AMR gene co-occurrence network (Jaccard, phi, Fisher/FDR)</em></p>
    </td>
  </tr>
</table>

### Project, Dataset Management & Responsive UI
<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/04-projects.png" alt="Research Projects" />
      <p align="center"><em>User-scoped research projects backed by PostgreSQL</em></p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/05-dataset-management.png" alt="Dataset Registry" />
      <p align="center"><em>Controlled CSV/TSV dataset upload, SHA256 tracking, and validation</em></p>
    </td>
  </tr>
</table>

See [`docs/screenshots/README.md`](docs/screenshots/README.md) for the complete 14-screenshot gallery, including authentication (`01-login.png`, `02-registration.png`), genomic surveillance (`14-genomic-surveillance.png`), reports (`11-report-generation.png`), and mobile responsiveness (`12-mobile-responsive.png`).

---

## Key Capabilities

### Implemented
- **AMR Data Ingestion & Validation**: Deterministic parsing and schema validation for AMRFinderPlus, CARD RGI, and generic tabular CSV/TSV files (`src/data_loader.py`, `src/schema.py`).
- **Genomic Feature Engineering**: Reproducible separation of acquired resistance genes (`acq__`), intrinsic determinants (`int__`), point mutations (`mut__`), gene families (`fam__`), and antimicrobial classes (`cls__`).
- **ML Benchmarking & Inference Engine**: Versioned `AMRPredictionEngine` (`src/ml/inference/`) serving `8` packaged antibiotic models for single-isolate and batch inference.
- **SHAP Explainability**: Model-appropriate SHAP global feature importance and per-prediction local attributions enriched with NCBI ReferenceGeneCatalog metadata (`src/ml/explainability/`).
- **Gene Prevalence & Co-occurrence Analysis**: Sample-aware prevalence, Jaccard similarity, phi correlation, Fisher's exact test, and Benjamini–Hochberg FDR correction (`src/analytics/cooccurrence.py`).
- **Genomic Surveillance & Comparative Analytics**: Temporal, geographic, gene-diversity, and population-structure analytics (`src/analytics/`).
- **Authentication, Projects & PostgreSQL Persistence**: Argon2 password hashing, JWT authentication (`src/auth/`), SQLAlchemy + Alembic migrations (`alembic/`), user-scoped projects, dataset registry, prediction history, and analysis history (`src/db/`).
- **React + TypeScript Dashboard & Nginx Proxy**: 16-page interactive frontend (`frontend/`) served behind Nginx (`frontend/nginx.conf`) with `/api/` reverse proxying.
- **Legacy / Standalone Streamlit App**: Preserved 9-page Streamlit research dashboard (`app.py`, `ui/`) with PDF/XLSX/CSV reporting (`src/reporting/`).
- **Dockerized Deployment**: Isolated PostgreSQL (`docker-compose.postgres.yml`) and full-stack app containers (`docker-compose.app.yml`).

### Planned (Not Yet Implemented)
- URL-based deep-linking router in the React shell (currently uses component state navigation).
- Automated CI/CD GitHub Actions workflow for container builds and regression runs.
- Multi-species ML model training beyond the current *E. coli* cohort.

---

## Machine Learning & Scientific Methodology

Models are registered in [`data/processed/ml_experiments/phase3_4_models/registry.json`](data/processed/ml_experiments/phase3_4_models/registry.json) with SHA256 integrity metadata and SHAP background cohorts (`backgrounds/`).

| Antibiotic | Algorithm | Feature Block | Validation Tier | Notes |
| :--- | :--- | :---: | :---: | :--- |
| `ciprofloxacin` | RandomForest | `E3` | `primary` | Validated research/surveillance model |
| `ampicillin` | LogisticRegression | `E4` | `primary` | Validated research/surveillance model |
| `gentamicin` | XGBoost | `E1` | `primary` | Validated research/surveillance model |
| `trimethoprim-sulfamethoxazole` | XGBoost | `E4` | `primary` | Validated research/surveillance model |
| `tetracycline` | XGBoost | `E4` | `primary` | Validated research/surveillance model |
| `ceftriaxone` | XGBoost | `E4` | `primary` | Validated research/surveillance model |
| `amoxicillin-clavulanic acid` | XGBoost | `E4` | `primary` | Validated research/surveillance model |
| `meropenem` | XGBoost | `E4` | `exploratory_only` | **Exploratory only** (`1.62%` resistant prevalence in training cohort) |

**Scientific Caveats:**
- Genotype-based predictions reflect statistical associations in the training cohort and are **not** equivalent to clinical AST or MIC determination.
- Model behavior depends on cohort composition, BioProject-grouped splitting, and feature schema alignment (`missing` features are zero-filled only when permitted).
- SHAP values indicate **model feature attribution**, not biological causation or genetic linkage.

### Reproducibility & External NCBI Data
The raw `559,978,414`-byte NCBI Pathogen Detection snapshot is excluded from Git due to GitHub file-size limits. Full provenance (`source_url`, `original_filename`, `ncbi_snapshot_id`, `amrfinderplus_version`, `refgene_db_version`, `file_size_bytes`, and `sha256`) is recorded in [`data/external/ncbi_pathogen_detection/manifests/source_manifest.json`](data/external/ncbi_pathogen_detection/manifests/source_manifest.json).

To download and verify the snapshot (`PDG000000004.6500`) against the recorded SHA256:

```bash
mkdir -p data/external/ncbi_pathogen_detection/raw
curl -fL -o data/external/ncbi_pathogen_detection/raw/PDG000000004.6500.amr.metadata.full.tsv \
  "https://ftp.ncbi.nlm.nih.gov/pathogen/Results/Escherichia_coli_Shigella/latest_snps/AMR/PDG000000004.6500.amr.metadata.tsv"
echo "dec1e9284fe2fac587fe86f53d062792f0c342007b38e70d1f484804a730395d  data/external/ncbi_pathogen_detection/raw/PDG000000004.6500.amr.metadata.full.tsv" | sha256sum -c -
```

---

## Architecture

```mermaid
flowchart TD
    User["Researcher / Browser"] --> Nginx["Nginx Reverse Proxy (:8080)"]
    Nginx --> React["React + TypeScript Frontend (Vite)"]
    Nginx --> FastAPI["FastAPI Backend (/api/*)"]
    FastAPI --> Auth["JWT + Argon2 Auth & Project RBAC"]
    FastAPI --> Inference["AMRPredictionEngine & SHAP Explainer"]
    Inference --> Models["Phase 3.4 Models & Registry (.joblib / .json)"]
    Inference --> CohortData["Curated E. coli v2 & XAI Datasets"]
    FastAPI --> Postgres["PostgreSQL 16 (Alembic + SQLAlchemy)"]

    Streamlit["Standalone Streamlit App (app.py)"] --> Inference
    Streamlit --> CohortData
```

---

## Technology Stack

- **Frontend**: React, TypeScript, Vite, Tailwind CSS, Recharts, Lucide Icons, TanStack React Query
- **Backend**: Python 3.12, FastAPI, Uvicorn, Pydantic v2, Argon2 (`argon2-cffi`), PyJWT
- **Machine Learning**: scikit-learn, XGBoost (`xgboost-cpu` in Docker), joblib, NumPy, pandas, SciPy
- **Explainable AI**: SHAP (`TreeExplainer` / `LinearExplainer` / model-appropriate explainers)
- **Bioinformatics**: NCBI Pathogen Detection / AMRFinderPlus & CARD RGI schema support, NetworkX co-occurrence graphs, ReportLab / OpenPyXL
- **Database**: PostgreSQL 16, SQLAlchemy 2, Alembic, `psycopg`
- **Infrastructure**: Docker Engine, Docker Compose, Nginx
- **Testing**: pytest, Playwright (Chromium browser QA), ESLint, `tsc -b`

---

## Installation & Execution

### Prerequisites
- Docker Engine & Docker Compose
- *(Optional for local dev / Streamlit)* Conda environment `analysis` (Python 3.12) & Node.js 20+

### 1. Clone & Configure Environment
```bash
git clone https://github.com/Saurabh1234556/ResistAI-AMR-Intelligence.git
cd ResistAI-AMR-Intelligence
cp .env.example .env
# Edit .env locally to set strong POSTGRES_PASSWORD and RESISTAI_JWT_SECRET
```

### 2. Start PostgreSQL & Application Containers
```bash
sudo docker compose -f docker-compose.postgres.yml up -d
sudo docker compose -f docker-compose.app.yml build
sudo docker compose -f docker-compose.app.yml up -d
```

### 3. Run Database Migrations (First-Time Setup)
```bash
alembic upgrade head
```

### 4. Access & Health Checks
- **Frontend UI**: `http://localhost:8080`
- **API Health**: `curl http://localhost:8080/api/health`
- **Interactive API Docs**: `http://localhost:8080/api/docs`

### 5. Optional Local Development & Streamlit
```bash
conda activate analysis
uvicorn src.api.main:app --host 127.0.0.1 --port 8000
cd frontend && npm install && npm run dev

# Standalone Streamlit dashboard:
streamlit run app.py
```

See [`docs/DOCKER_ARCHITECTURE.md`](docs/DOCKER_ARCHITECTURE.md) and [`docs/DATABASE_SETUP.md`](docs/DATABASE_SETUP.md) for detailed operations and backup/restore instructions.

---

## Repository Structure

```text
ResistAI/
├── alembic/                    # PostgreSQL Alembic migrations
├── data/
│   ├── dataset_catalog.json    # Registered cohort & fixture metadata
│   ├── demo/                   # Synthetic demonstration dataset
│   ├── external/               # NCBI source_manifest.json & validation assessment (raw/ gitignored)
│   ├── processed/              # Curated ecoli_500_v2, ml_datasets, phase3_4_models, XAI & audits
│   └── published/              # Public-domain AMRFinderPlus reference fixtures
├── docs/                       # Architecture, database, scientific methods, QA reports & screenshots
├── frontend/                   # React + TypeScript + Vite + Nginx frontend
├── src/
│   ├── acquisition/            # NCBI data acquisition & manifest tooling
│   ├── analytics/              # Prevalence, co-occurrence, diversity & surveillance analytics
│   ├── api/                    # FastAPI routes (auth, projects, datasets, predictions, xai, analytics)
│   ├── auth/                   # JWT & Argon2 authentication
│   ├── db/                     # SQLAlchemy models & session management
│   ├── ml/                     # Feature engineering, training, evaluation, XAI & inference engine
│   └── reporting/              # Report generation utilities
├── tests/                      # Automated pytest suite
├── ui/                         # Streamlit UI pages
├── app.py                      # Standalone Streamlit entrypoint
├── Dockerfile.backend          # Slim CPU-only FastAPI container image
├── docker-compose.postgres.yml # Isolated PostgreSQL 16 service
└── docker-compose.app.yml      # Full-stack FastAPI + Nginx React deployment
```

---

## Testing & Validation

- **Backend & Integration Suite (`pytest -q`)**: `91 passed, 20 warnings, 5 subtests passed` covering schema validation, data loading, analytics, ML benchmarking, XAI stability, inference parity, and PostgreSQL + FastAPI integration.
- **Browser End-to-End QA**: `21/21` tested browser workflows passed on `http://localhost:8080` (`0` console errors, `0` unexpected network errors, `0` broken images) — see [`docs/BROWSER_QA_REPORT.md`](docs/BROWSER_QA_REPORT.md).
- **Frontend Build & Lint**: `npx tsc -b`, `npm run lint`, and `npm run build` pass with zero errors.

---

## Scientific Limitations & Responsible Use

- Genotypic AMR detections indicate sequence homology or curated mutations and do **not** confirm phenotypic resistance.
- Co-occurrence metrics reflect statistical association across samples and do **not** establish biological causation or plasmid linkage.
- `meropenem` is an **exploratory-only** model (`1.62%` resistant prevalence) and must not be used for decision-making.
- See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) and [`CITATION.cff`](CITATION.cff) for upstream dataset/tool licenses and citations.

---

## Author & Links

- **Author**: Saurabh Mazumdar
- **GitHub**: [https://github.com/Saurabh1234556](https://github.com/Saurabh1234556)
- **LinkedIn**: [https://www.linkedin.com/in/saurabh-mazumdar-73a1aa279](https://www.linkedin.com/in/saurabh-mazumdar-73a1aa279)
- **Repository**: [https://github.com/Saurabh1234556/ResistAI-AMR-Intelligence](https://github.com/Saurabh1234556/ResistAI-AMR-Intelligence)

---

## License

ResistAI's original source code is released under the **MIT License** ([`LICENSE`](LICENSE)). Upstream tools and datasets retain their respective licenses (see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)).
