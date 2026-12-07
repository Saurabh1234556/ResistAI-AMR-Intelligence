# ResistAI — Browser QA Screenshots

All screenshots below were captured directly from the running Dockerized ResistAI React + Nginx + FastAPI + PostgreSQL application at `http://localhost:8080` using Chromium (desktop `1440×1000`, mobile `390×844`) with synthetic QA data only.

| Screenshot | Page / Workflow | Description |
| :--- | :--- | :--- |
| `01-login.png` | **Authentication — Sign In** | Protected-route guard redirecting an unauthenticated user to the ResistAI Sign In form (`1440×1000`). |
| `02-registration.png` | **Authentication — Register** | Account registration form used to onboard a dedicated synthetic QA researcher account (`1440×1000`). |
| `03-dashboard.png` | **Overview Dashboard** | Cohort KPI cards (`4,437` AMR records, `500` isolates, `244` genes, `23` drug classes, `8` validated ML models), top AMR genes/classes bar charts, and analytical module eligibility cards (`1440×1000`). |
| `04-projects.png` | **Research Projects** | Authenticated project management workspace showing newly created `QA E. coli Surveillance` project (`1440×1000`). |
| `05-dataset-management.png` | **Dataset Registry** | Controlled CSV/TSV dataset upload (`qa_synthetic_amr.csv`), validation status, SHA256/metadata tracking, and invalid-file rejection (`1440×1000`). |
| `06-ml-prediction.png` | **ML Resistance Prediction** | Multi-antibiotic selector (`7` primary + `meropenem` exploratory), threshold slider, SHAP attribution toggle, and single/batch input forms (`1440×1000`). |
| `07-prediction-results.png` | **Prediction Results & Validation** | Batch inference output (`6` rows for `2` synthetic isolates across `3` selected antibiotics), schema-alignment warnings, and CSV export (`1440×1000`). |
| `08-explainable-ai.png` | **Explainable AI (SHAP)** | Model-specific SHAP global feature importance rankings and biological determinant attributions (`1440×1000`). |
| `09-amr-analytics.png` | **Resistance Profiles** | Antimicrobial class distribution and determinant resistance profile visualizations (`1440×1000`). |
| `10-genomics-analytics.png` | **Gene Explorer** | AMR gene prevalence, allele/family breakdown, and determinant classification explorer (`1440×1000`). |
| `11-report-generation.png` | **Research Reports** | Cohort summary report generation and export interface (`1440×1000`). |
| `12-mobile-responsive.png` | **Mobile Responsive View** | Narrow viewport (`390×844`) confirming clean responsive layout with zero horizontal overflow. |
| `13-cooccurrence-network.png` | **Co-occurrence Network** | Statistical AMR gene co-occurrence edges, Jaccard/phi metrics, and network visualization (`1440×1000`). |
| `14-genomic-surveillance.png` | **Genomic Surveillance** | Temporal and geographic distribution summaries across `31` collection years and `151` locations (`1440×1000`). |
