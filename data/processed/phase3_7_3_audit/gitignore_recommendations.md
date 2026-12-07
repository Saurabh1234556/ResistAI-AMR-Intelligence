# `.gitignore` Rules — Applied in Phase 3.7.3.1

The following narrowly scoped `.gitignore` additions were applied and verified via `git check-ignore`:

```gitignore
*.sqlite
*.sql
*.dump

# Large raw datasets & heavy training model artifacts (reproducible / excluded from Git)
data/external/ncbi_pathogen_detection/raw/
data/processed/ml_experiments/model_artifacts/
```

## Verification Results

- **Ignored (verified `git check-ignore -v` exit 0)**:
  - `data/external/ncbi_pathogen_detection/raw/PDG000000004.6500.amr.metadata.full.tsv` (`559,978,414` bytes / `534.04 MB`)
  - `data/processed/ml_experiments/model_artifacts/` (`58.67 MB` legacy Phase 3.2 artifacts)
  - `.env`, `frontend/.env`, `*.sql`, `*.dump`, `*.sqlite`, `*.sqlite3`, `*.db`, `data/uploads/*` (preserving `data/uploads/.gitkeep`)
- **Preserved / Trackable (verified not ignored)**:
  - `data/dataset_catalog.json`
  - `data/external/ncbi_pathogen_detection/manifests/source_manifest.json`
  - `data/processed/ml_experiments/phase3_4_models/` (8 validated models + `registry.json`)
  - `data/processed/ecoli_500_v2/`
  - `data/processed/ml_datasets/`
  - `data/processed/phase3_3_xai/`
  - `data/processed/phase3_7_3_audit/` and all phase audit directories
