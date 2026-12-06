# Changelog

All notable changes to **ResistAI** are documented in this file.

## [0.5.0] - Stage 5: Research Reports, Export System & Release Preparation
* Added `src/reporting/report_generator.py` with 6 report types and full reproducibility metadata.
* Added A4 PDF export (`export_report_to_pdf_bytes` via Matplotlib `PdfPages`) and multi-sheet Excel XLSX export (`export_report_to_xlsx_bytes` via OpenPyXL).
* Implemented `ui/research_reports.py` and integrated **Research Reports** into `app.py` (8 total pages).
* Added `CITATION.cff`, `CONTRIBUTING.md`, `docs/SCIENTIFIC_METHODS.md`, `docs/DATA_PROVENANCE.md`, and expanded `THIRD_PARTY_NOTICES.md` and `README.md`.

## [0.4.0] - Stage 4: Comparative Genomics, Co-occurrence & Surveillance
* Implemented `src/analytics/species_compare.py`, `src/analytics/cooccurrence.py`, and `src/analytics/surveillance.py`.
* Added dataset eligibility assessment (`assess_dataset_eligibility`).
* Implemented `ui/species_comparison.py`, `ui/cooccurrence_network.py`, and `ui/surveillance.py`.

## [0.3.0] - Stage 3: Analytics & Core Explorer Dashboard
* Implemented `src/analytics/summary.py`, `src/analytics/resistance_profile.py`, `src/visualization/charts.py`, and CSV exports.
* Implemented `app.py`, `ui/theme.py`, `ui/overview.py`, `ui/gene_explorer.py`, `ui/resistance_profiles.py`, and `ui/upload_analysis.py`.

## [0.2.0] - Stage 2: Reference Data Integration & Validation
* Implemented `src/data_loader.py`, `src/validation.py`, `data/dataset_catalog.json`, and the reproducible synthetic cohort (`data/demo/generate_synthetic_cohort.py`).

## [0.1.0] - Stage 1: Core Schema & Independent Parsers
* Implemented `src/schema.py` and clean-room parsers for AMRFinderPlus TSV, CARD RGI TSV/JSON, and generic CSV/TSV.
