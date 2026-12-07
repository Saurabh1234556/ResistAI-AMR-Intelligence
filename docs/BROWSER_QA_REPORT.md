# ResistAI — Browser QA & End-to-End Verification Report

- **Date**: `2026-12-08`
- **Environment**: Dockerized stack (`resistai-frontend` Nginx + React on `http://localhost:8080`, `resistai-backend` FastAPI on `/api/`, `resistai-postgres` PostgreSQL 16.16)
- **Browser & Viewports**: Headless Google Chrome (`/usr/bin/google-chrome`) via Playwright; Desktop `1440×1000`, Mobile `390×844`
- **Machine-Readable Summary**: [`docs/screenshots/browser_qa_results.json`](screenshots/browser_qa_results.json)

---

## 1. Tested Pages & Workflows (`21` total: `21 PASS`, `0 FAIL`, `0 BLOCKED`)

| Feature | Browser test | Result | Evidence |
| :--- | :--- | :---: | :--- |
| Overview Dashboard | Load dashboard, inspect KPI cards & Recharts SVGs | `PASS` | Rendered main dashboard with `3` SVGs; captured `03-dashboard.png` |
| Protected Route Guard | Unauthenticated click on Projects redirects to AuthPage | `PASS` | Protected page rendered `Sign In to ResistAI` form; captured `01-login.png` |
| Authentication (Invalid Login) | Submit invalid credentials and verify rejection | `PASS` | Invalid login rejected with visible error banner |
| Authentication (Register & Login) | Register dedicated synthetic QA user and verify login | `PASS` | Registered synthetic QA user and navigated into authenticated shell; captured `02-registration.png` |
| Projects | Create QA project and verify project listing | `PASS` | Created `QA E. coli Surveillance` and verified in project list; captured `04-projects.png` |
| Dataset Management | Upload synthetic CSV to Dataset Registry & test invalid file handling | `PASS` | Uploaded `qa_synthetic_amr.csv` and tested invalid `.txt` rejection; captured `05-dataset-management.png` |
| Upload Analysis | Open Upload Analysis page and inspect upload workflow | `PASS` | Upload Analysis page rendered cleanly |
| ML Resistance Prediction | Run single prediction and synthetic batch prediction | `PASS` | Single prediction & batch prediction (`QA_BATCH_1`, `6` rows) rendered; captured `06-ml-prediction.png` & `07-prediction-results.png` |
| Prediction History | Verify prediction history page loads persisted records | `PASS` | Prediction History rendered cleanly |
| Explainable AI (SHAP) | Inspect SHAP global feature importance and model explanation | `PASS` | Explainable AI rendered with `6` SVGs; captured `08-explainable-ai.png` |
| AMR Analytics (Resistance Profiles) | Inspect antibiotic class and resistance profile charts | `PASS` | Resistance Profiles rendered `4` SVGs; captured `09-amr-analytics.png` |
| Genomics Analytics (Gene Explorer) | Inspect gene prevalence and determinant explorer | `PASS` | Gene Explorer rendered `3` SVGs; captured `10-genomics-analytics.png` |
| Co-occurrence Network | Navigate to Co-occurrence Network and verify render | `PASS` | Rendered `4,530` chars and `2` SVGs; captured `13-cooccurrence-network.png` |
| Species Comparison | Navigate to Species Comparison and verify render | `PASS` | Rendered `210` chars and `2` SVGs (correctly flagged single-species cohort ineligibility) |
| Genomic Surveillance | Navigate to Genomic Surveillance and verify render | `PASS` | Rendered `431` chars and `3` SVGs; captured `14-genomic-surveillance.png` |
| API / Model Info | Navigate to API / Model Info and verify render | `PASS` | Rendered `1,712` chars and `1` SVG |
| Analysis History | Navigate to Analysis History and verify render | `PASS` | Rendered `387` chars and `4` SVGs |
| Research Reports | Inspect Research Reports & export capabilities | `PASS` | Research Reports page rendered cleanly; captured `11-report-generation.png` |
| Authentication (Logout) | Log out and verify protected pages require sign-in again | `PASS` | After logout, `Projects` returned to `Sign In to ResistAI` form |
| Mobile Responsiveness (`390×844`) | Verify mobile layout rendering without severe horizontal overflow | `PASS` | `horizontal_overflow=false`; captured `12-mobile-responsive.png` |
| API Security & User Isolation | Verify unauthenticated `401` rejection and cross-user project isolation | `PASS` | Unauthenticated `/api/projects` returned HTTP `401`; User B access to User A project returned HTTP `403` (`Not authorized to access this project.`) |

---

## 2. Console, Network & Asset Checks

- **Browser Console Errors**: `0`
- **Unexpected Failed Network Requests (`>= 400`)**: `0` (excluding intentional negative-test `401`/`400`/`422` checks)
- **Broken Images (`naturalWidth === 0`)**: `0`
- **Captured Screenshots (`14`)**: Listed and described in [`docs/screenshots/README.md`](screenshots/README.md).

---

## 3. Known Issues & Recommendations

- **State-based Navigation**: The React shell currently uses component state (`activePage`) rather than URL route paths; adding React Router deep links is a clean future enhancement if shareable page URLs are desired.
- **No Blocking Defects**: All `16` discovered UI pages, authentication/authorization boundaries, dataset uploads, ML single/batch inference, SHAP visualizations, analytics modules, and Nginx `/api/` proxying operated cleanly.
