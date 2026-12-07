# ResistAI – Antimicrobial Resistance Intelligence Platform

An interactive computational biology and bioinformatics intelligence platform for exploring precomputed antimicrobial resistance (AMR) gene detections, genotypic resistance profiles, cross-species comparisons, gene co-occurrence networks, genomic surveillance metadata, and reproducible research reports.

---

## 1. Application Overview

ResistAI provides a unified, provenance-aware analytical workspace for precomputed AMR detection outputs without requiring heavy sequence-alignment pipelines at runtime. Every record is normalized into a canonical schema with strict separation between **Published Reference**, **Synthetic Demonstration**, and **User Uploaded** datasets.

## 2. Main Features

1. **Overview Dashboard** (`ui/overview.py`): Dataset-aware KPIs, top resistance genes, identity/subtype distributions, drug-class and mechanism charts, validation diagnostics, and full CSV export.
2. **Gene Explorer** (`ui/gene_explorer.py`): Gene symbol search, multi-attribute filtering, sorting, pagination, per-record detail inspector, and filtered CSV download.
3. **Resistance Profiles** (`ui/resistance_profiles.py`): Drug-class, resistance mechanism, gene-family, and detection-method breakdowns, gene-to-class heatmap, and summary CSV export.
4. **Species Comparison** (`ui/species_comparison.py`): Sample-aware cross-species comparisons, gene prevalence/count heatmaps, and downloadable comparison tables.
5. **Gene Co-occurrence Network** (`ui/cooccurrence_network.py`): Binary sample-by-gene matrix, Jaccard similarity, phi correlation, optional Fisher's exact test + Benjamini–Hochberg FDR, interactive NetworkX + Plotly graph, and node/edge CSV exports.
6. **Genomic Surveillance** (`ui/surveillance.py`): Temporal and geographic sample/detection breakdowns (using location bar charts rather than invented coordinates).
7. **Upload Analysis** (`ui/upload_analysis.py`): Session-based file upload with auto-format detection, raw preview, normalization, validation report, and CSV download.
8. **Research Reports** (`ui/research_reports.py`): Six selectable report types with reproducibility metadata and downloadable **PDF**, **Excel (`.xlsx`)**, and **CSV** exports.

## 3. Screenshots

*Interactive dark-navy scientific dashboard featuring 8 modules, Plotly visualizations, NetworkX co-occurrence graphs, and A4 PDF / multi-sheet XLSX report exports (run `streamlit run app.py` to view locally).*

## 4. Architecture Overview

```mermaid
flowchart LR
    U[User / Catalog] --> D[src/data_loader.py & src/parsers/]
    D --> S[src/schema.py & src/validation.py]
    S --> A[src/analytics/: summary, resistance_profile, species_compare, cooccurrence, surveillance]
    A --> V[src/visualization/charts.py]
    A --> R[src/reporting/report_generator.py & exporter.py]
    V --> UI[ui/ 8 Modular Streamlit Pages]
    R --> UI
    UI --> APP[app.py]
```

## 5. Installation & Conda Environment Setup

ResistAI runs in the `analysis` Conda environment with zero external bioinformatics binaries required:

```bash
conda activate analysis
# For a fresh environment:
# pip install -r requirements.txt
```

## 6. Launching the Application

```bash
cd ~/Projects/ResistAI
conda activate analysis
streamlit run app.py
```

## 7. Supported Input Formats

* **NCBI AMRFinderPlus TSV**: Modern 23-column & legacy `--mutation_all` 22-column outputs.
* **CARD RGI `main` TSV** (`.txt`/`.tsv`) & **CARD RGI `main` JSON** (`.json`).
* **Generic CSV / TSV**: Automatic column alias normalization (`sample_id`, `gene_symbol`, `species`, `drug_class`, `collection_year`, `location`, etc.).

## 8. Dataset Information & Provenance

* **Published Reference (`data/published/`)**: 5 unmodified Public Domain test fixtures from `ncbi/amr` v4.2.7 (`24`, `25`, `14`, `8`, and `70` records). See [docs/DATA_PROVENANCE.md](docs/DATA_PROVENANCE.md).
* **Synthetic Demonstration (`data/demo/synthetic_amr_cohort.csv`)**: 20 synthetic samples (`52` records across `5` species, `seed=42`) strictly for software testing and demonstration.
* **User Uploaded**: Processed in session memory only (`st.session_state`), never mixed silently with other datasets.

## 9. Statistical Methods

See [docs/SCIENTIFIC_METHODS.md](docs/SCIENTIFIC_METHODS.md) for mathematical definitions of sample-aware prevalence, Jaccard similarity, phi correlation, Fisher's exact test, and Benjamini–Hochberg FDR correction.

### Explainable AI (XAI)

Phase 3.3 adds model-appropriate SHAP explanations (`src/ml/explainability/`), ReferenceGeneCatalog biological mapping, representative isolate local explanations, and 5-fold BioProject-grouped explanation stability analysis for the validated Phase 3.2.1 AMR models. See [docs/EXPLAINABLE_AI.md](docs/EXPLAINABLE_AI.md).

### ML Inference Engine & FastAPI Service

Phase 3.4 packages the validated Phase 3.2.1 models into a versioned inference engine (`src/ml/inference/`), a FastAPI REST service (`src/api/main.py`: `/health`, `/models`, `/predict`, `/predict/batch`), and a Streamlit **ML Resistance Inference** page (`ui/ml_inference.py`). See [docs/ML_INFERENCE_ENGINE.md](docs/ML_INFERENCE_ENGINE.md).

### Dockerized Deployment (FastAPI + React + PostgreSQL)

See [docs/DOCKER_ARCHITECTURE.md](docs/DOCKER_ARCHITECTURE.md) and [docs/DATABASE_SETUP.md](docs/DATABASE_SETUP.md) for running `docker-compose.postgres.yml` and `docker-compose.app.yml` alongside the Conda-hosted Streamlit app (`streamlit run app.py`).

## 10. Scientific Limitations

* Genotypic AMR detections indicate sequence homology or curated mutations and do **not** confirm phenotypic antimicrobial susceptibility or guide clinical treatment.
* Co-occurrence is a statistical association across samples and does not prove biological interaction or genetic linkage.
* Published AMRFinderPlus test fixtures lack isolate `species`, `collection_year`, and `location` metadata.

## 11. Provenance & Attribution

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for upstream licenses, CARD/RGI non-commercial boundary notes, and full bibliographic citations.

## 12. Reproducibility: External NCBI Data & Active Model Artifacts

### External NCBI Source Data
The complete raw NCBI Pathogen Detection snapshot (`559,978,414` bytes) is excluded from Git due to GitHub file size limits. Full provenance (`source_url`, `original_filename`, `ncbi_snapshot_id`, `amrfinderplus_version`, `refgene_db_version`, `file_size_bytes`, and `sha256`) is recorded in [`data/external/ncbi_pathogen_detection/manifests/source_manifest.json`](data/external/ncbi_pathogen_detection/manifests/source_manifest.json).

To download and verify the exact snapshot (`PDG000000004.6500`) against the manifest SHA256 before running acquisition/analysis:

```bash
mkdir -p data/external/ncbi_pathogen_detection/raw
curl -fL -o data/external/ncbi_pathogen_detection/raw/PDG000000004.6500.amr.metadata.full.tsv \
  "https://ftp.ncbi.nlm.nih.gov/pathogen/Results/Escherichia_coli_Shigella/latest_snps/AMR/PDG000000004.6500.amr.metadata.tsv"
echo "dec1e9284fe2fac587fe86f53d062792f0c342007b38e70d1f484804a730395d  data/external/ncbi_pathogen_detection/raw/PDG000000004.6500.amr.metadata.full.tsv" | sha256sum -c -
```

### Included Active Model Artifacts
The repository includes `8` Phase 3.4 ML inference bundles registered in [`data/processed/ml_experiments/phase3_4_models/registry.json`](data/processed/ml_experiments/phase3_4_models/registry.json) under `data/processed/ml_experiments/phase3_4_models/`:
- **Primary research/surveillance models (`7`)**: `ciprofloxacin`, `ampicillin`, `gentamicin`, `trimethoprim-sulfamethoxazole`, `tetracycline`, `ceftriaxone`, `amoxicillin-clavulanic acid`
- **Exploratory model (`1`)**: `meropenem` (**exploratory only** due to `1.62%` resistant prevalence in the training cohort; must not be presented as a validated clinical prediction model)

These models are research and surveillance tools only and do not provide clinical antimicrobial susceptibility testing (AST), MIC prediction, or clinical diagnostic capability.

## 13. Testing

```bash
cd ~/Projects/ResistAI
conda activate analysis
python -m pytest -q
```

## 14. Citation

See [CITATION.cff](CITATION.cff) for citing ResistAI, and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for citing AMRFinderPlus, CARD/RGI, and statistical methods.

## 15. License

ResistAI's original source code is released under the **MIT License** ([LICENSE](LICENSE)). Upstream tools and datasets retain their respective licenses.
