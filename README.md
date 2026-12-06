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

## 10. Scientific Limitations

* Genotypic AMR detections indicate sequence homology or curated mutations and do **not** confirm phenotypic antimicrobial susceptibility or guide clinical treatment.
* Co-occurrence is a statistical association across samples and does not prove biological interaction or genetic linkage.
* Published AMRFinderPlus test fixtures lack isolate `species`, `collection_year`, and `location` metadata.

## 11. Provenance & Attribution

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for upstream licenses, CARD/RGI non-commercial boundary notes, and full bibliographic citations.

## 12. Testing

```bash
cd ~/Projects/ResistAI
conda activate analysis
python -m pytest -q
```

## 13. Citation

See [CITATION.cff](CITATION.cff) for citing ResistAI, and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for citing AMRFinderPlus, CARD/RGI, and statistical methods.

## 14. License

ResistAI's original source code is released under the **MIT License** ([LICENSE](LICENSE)). Upstream tools and datasets retain their respective licenses.
