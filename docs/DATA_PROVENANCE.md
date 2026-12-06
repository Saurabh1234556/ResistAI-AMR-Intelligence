# Data Provenance & Governance

Every record in ResistAI carries an explicit `data_source_type` field (`src/schema.py`):

| Provenance Label | Location | Description & Rules |
| :--- | :--- | :--- |
| `Published Reference` | `data/published/` | Unmodified Public Domain test outputs from NCBI AMRFinderPlus (`ncbi/amr` v4.2.7). Software validation fixtures; not epidemiological cohorts. |
| `Synthetic Demonstration` | `data/demo/` | Programmatically generated (`seed=42`, 20 samples, 52 records) for multi-sample UI testing. Never interpret as biological evidence. |
| `User Uploaded` | Session memory (`st.session_state`) | User-provided AMRFinderPlus, CARD RGI, or generic CSV/TSV files. Not persisted to disk; never mixed silently with reference or synthetic data. |
