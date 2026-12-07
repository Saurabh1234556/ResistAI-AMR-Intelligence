# External *Escherichia coli* Genotype–Phenotype Validation Dataset Assessment

## 1. Candidate Comparison Summary

| Metric | Zenodo `12692732` (Arcadia Science) | NCBI Pathogen Detection AST (`PDG000000004.6500`) | EMBL-EBI AMR Portal (CABBAGE `2026-07`) |
| :--- | :--- | :--- | :--- |
| **Source** | [Zenodo 12692732](https://zenodo.org/records/12692732) | [NCBI AST Docs](https://www.ncbi.nlm.nih.gov/pathogens/docs/ast/) / FTP | [EMBL-EBI AMR Portal](https://www.ebi.ac.uk/amr/) / FTP |
| **E. coli Isolates** | `>7,000` (exact unverified) | `516,794` | `~21%` of `>170,000` portal samples (exact unverified) |
| **With Genotype + Phenotype** | Unknown without 6.09 GB download | **`10,791`** (`8,477` with `>=1` R/I/S call) | Available (`phenotype_genotype_merged.csv.gz`) |
| **Antibiotic Coverage** | Unknown without download | **`95`** unique antibiotic labels | Reconciled portal compounds |
| **MIC / Disk Availability** | Yes (MICs documented) | Yes (in AST Browser / BioSample; summary R/I/S/ND in `amr.metadata.tsv`) | Yes |
| **Accessions & Clustering** | SRA/strain IDs | `target_acc`, `biosample_acc`, `asm_acc` (`10,570`), `82` BioProjects, SNP clusters | Sample & assembly accessions |
| **License** | MIT (`mit-license`) | **Public Domain** (U.S. Government Work) | EMBL-EBI Terms of Use |
| **Storage Size** | `6.09 GB` (`ecoli_7000_amr.zip`) | `~560 MB` (already on disk) + `~5–20 MB` AST Browser export | `3.9 MB` (`phenotype_genotype_merged.csv.gz`) |
| **Suitability** | Secondary (heavy archive, variant-calling focus) | **Primary Recommended** | **Strong Complementary** (for Phase 2.5 cross-check) |

Supporting machine-readable tables are saved under `data/external/validation_assessment/`:
* `dataset_comparison.tsv`
* `identifier_overlap_report.tsv`
* `phenotype_availability_report.tsv`

---

## 2. Identifier Overlap Assessment (`ecoli_500_v2`)

Direct comparison of the `10,791` NCBI *E. coli* isolates with both `AMR_genotypes` and `AST_phenotypes` against `data/processed/ecoli_500_v2/isolates.tsv` (`N = 500`):
* Overlap on `target_acc`: **`12`** isolates
* Overlap on `biosample_acc`: **`12`** isolates
* Overlap on `asm_acc`: **`12`** isolates
* **Non-overlapping independent *E. coli* isolates**: **`10,779`** (`8,477` cohort-wide with `>= 1` R/I/S call, minus any overlapping R/I/S isolates). Independent validation can be performed cleanly with zero isolate overlap by excluding those `12` IDs.

---

## 3. Phenotype Harmonization Framework (Design Specification — Not Yet Implemented)

To prevent invalid cross-drug or cross-standard comparisons, ResistAI's future phenotype harmonization layer will preserve raw experimental measurements alongside normalized fields:

1. **Preserved Raw Fields**:
   * `original_isolate_id` (`target_acc` / `biosample_acc` / `asm_acc`)
   * `original_antibiotic_name`
   * `original_ast_result` (`R`, `I`, `S`, `ND`, `SDD`, etc.)
   * `original_mic_value` & `mic_operator` (`<=`, `<`, `=`, `>`, `>=`)
   * `disk_diffusion_mm`
   * `testing_standard` (`CLSI`, `EUCAST`, etc.) & `laboratory_typing_method`
   * `source_laboratory` / `vendor`
2. **Strict Harmonization Rules**:
   * **Never collapse `Intermediate (I)` into `Susceptible (S)` or `Resistant (R)`** without an explicit, documented, drug-specific protocol.
   * **Never compare raw MIC values across different antibiotics** without applying antibiotic- and standard-specific breakpoints.
   * **Exclude `ND` (not determined) and contradictory duplicate `(isolate, antibiotic)` calls** (flagging conflicts rather than silently picking one).
   * **Provenance Warning**: Submitter-provided AST records on NCBI are experimental phenotypes submitted by laboratories and are **not** independently verified by NCBI.

---

## 4. Recommended Resource & Acquisition Plan

1. **Primary Recommendation**: **NCBI Pathogen Detection AST** (`10,779` non-overlapping *E. coli* isolates with matched AMRFinderPlus genotypes and BioSample AST phenotypes), complemented optionally by **EMBL-EBI AMR Portal `2026-07`** (`phenotype_genotype_merged.csv.gz`, only `3.9 MB`).
2. **Acquisition Plan (Next Phase)**:
   * Filter out the `12` overlapping `target_acc` IDs and `2,314` `ND`-only isolates from the `10,791` NCBI candidates.
   * Export row-level AST measurements (`MIC`, `disk_diffusion`, `testing_standard`, `laboratory_typing_method`) from NCBI AST Browser (`scientific_name:"Escherichia coli"`) for the selected non-overlapping BioSamples (`~5–20 MB` TSV).
   * Optionally fetch EMBL-EBI `phenotype_genotype_merged.csv.gz` (`3.9 MB`) to cross-check BioSample overlap and EUCAST/CLSI annotations.

---

## 5. Scientific Limitations

* NCBI AST records are submitter-reported and not independently verified by NCBI for method/concentration accuracy.
* `2,314` of `10,791` AST-tagged *E. coli* isolates in `amr.metadata.full.tsv` contain only `ND` calls, and some isolates carry multiple conflicting `R`/`S` calls for the same drug.
* Zenodo `12692732` (`6.09 GB`) and EMBL-EBI `2026-07` were not downloaded in this discovery phase, so their exact overlap with `ecoli_500_v2` remains unverified.
