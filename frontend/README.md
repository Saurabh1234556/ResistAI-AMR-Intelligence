# ResistAI Frontend (React + TypeScript + Vite)

Production-oriented React dashboard for the **ResistAI Antimicrobial Resistance Intelligence Platform**, integrating with the FastAPI ML inference, Phase 3.3 SHAP Explainable AI, and cohort analytics backend.

## 1. Environment Setup

```bash
cd frontend
cp .env.example .env
npm install
```

Configure `VITE_API_BASE_URL` in `.env` (defaults to `http://127.0.0.1:8000`).

## 2. Development & Build Commands

Start the FastAPI backend (from the repository root):
```bash
conda activate analysis
uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Start the React development server:
```bash
cd frontend
npm run dev
```

Type-check, lint, and build for production:
```bash
cd frontend
npx tsc -b
npm run lint
npm run build
```

## 3. Architecture

- `src/types/api.ts`: Typed TypeScript interfaces aligned with FastAPI Pydantic schemas.
- `src/services/apiClient.ts`: Centralized fetch client with structured `ApiError` handling.
- `src/hooks/useResistAiApi.ts`: TanStack Query hooks.
- `src/layouts/DashboardLayout.tsx`: Responsive deep-navy sidebar, dataset selector, API status indicator, and dark/light theme toggle.
- `src/pages/`: 11 live backend-connected pages (`Overview`, `ML Resistance Prediction`, `Explainable AI`, `Gene Explorer`, `Resistance Profiles`, `Upload Analysis`, `Species Comparison`, `Co-occurrence Network`, `Genomic Surveillance`, `Research Reports`, `API / Model Info`).

## 4. Scientific Disclaimer

All ML predictions and SHAP attributions are research and surveillance outputs only and are not clinical antimicrobial susceptibility testing (AST) results.
