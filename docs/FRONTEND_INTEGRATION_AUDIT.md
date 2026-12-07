# ResistAI — Phase 3.5.1 Frontend Integration, Browser QA & Performance Audit

## 1. Issues Discovered & Fixed During Browser QA

1. **`OverviewPage.tsx` Crash on `unique_drug_classes` Key Mismatch**:
   - **Defect**: `OverviewPage.tsx` read `metrics.unique_classes.toLocaleString()`, whereas `compute_overview_metrics()` returns `unique_drug_classes`. Headless Chrome QA caught `TypeError: Cannot read properties of undefined (reading 'toLocaleString')`.
   - **Fix**: Updated `OverviewResponse` in `src/types/api.ts` and `OverviewPage.tsx` to use `unique_drug_classes` with null-safe fallbacks.
2. **`ErrorBoundary` State Persistence Across Navigation**:
   - **Defect**: `ErrorBoundary` in `App.tsx` did not reset when switching sidebar pages.
   - **Fix**: Keyed `<ErrorBoundary key={activePage}>` so page navigation resets any per-page error boundary.
3. **Missing Favicon 404**:
   - **Fix**: Added an inline SVG `<link rel="icon">` in `frontend/index.html`.
4. **ESLint Fast-Refresh Warning**:
   - **Defect**: `DashboardLayout.tsx` exported `PageId` and `NAV_ITEMS` alongside the layout component.
   - **Fix**: Extracted `PageId` and `NAV_ITEMS` to `src/lib/navigation.ts` (`0` ESLint errors, `0` warnings).
5. **751 KB Single-Chunk JS Bundle**:
   - **Fix**: Added `React.lazy()` + `<Suspense>` in `App.tsx` and `manualChunks` (`react-vendor`, `charts-vendor`) in `vite.config.ts`, reducing the main entry chunk from `751.13 kB` to `262.00 kB` (`82.56 kB` gzip) with `0` Vite chunk-size warnings.

---

## 2. Browser QA Results (Headless Google Chrome via Playwright)

- **11/11 pages rendered** with real FastAPI data and visible research-only disclaimer (`page_errors = 0`).
- **ML Resistance Prediction**: Verified single-isolate prediction + SHAP attributions, engineered matrix CSV upload, AMRFinderPlus CSV upload, `meropenem` exploratory badge, CSV export download, and HTTP 400 error handling on phenotype-leakage CSV upload.
- **Responsive & Theme**: Verified desktop (`1440x900`), mobile drawer (`390x844`), dark/light theme toggle, and dataset selector (`ecoli_500_v2` vs `synthetic_amr_cohort` on `Species Comparison`).

---

## 3. Audit Deliverables

Stored in `data/processed/frontend_audit/`:
- `frontend_audit.json`
- `page_validation.tsv`
- `api_integration_audit.tsv`
- `prediction_workflow_audit.tsv`
- `performance_audit.json`
- `limitations.md`
