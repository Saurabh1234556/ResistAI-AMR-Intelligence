# NCBI Pathogen Detection: *Escherichia coli* AMR Cohort Documentation

## 1. Verified Data Access Methods

Inspected against official NCBI documentation:
* [NCBI Pathogen Detection Help Document](https://www.ncbi.nlm.nih.gov/pathogens/pathogens_help/)
* [NCBI Pathogen Detection Data Processing Pipeline](https://www.ncbi.nlm.nih.gov/pathogens/docs/data_processing/)
* [NCBI Pathogen Detection FTP ReadMe](https://ftp.ncbi.nlm.nih.gov/pathogen/ReadMe.txt)

### Method 1: Public HTTPS / FTP Snapshot (Automated, Unauthenticated)
NCBI publishes daily organism-group snapshots under:
* `https://ftp.ncbi.nlm.nih.gov/pathogen/Results/Escherichia_coli_Shigella/latest_snps/AMR/`
  * Complete snapshot file: `PDG000000004.6500.amr.metadata.tsv` (559,978,414 bytes; snapshot `PDG000000004.6500`), stored locally as `data/external/ncbi_pathogen_detection/raw/PDG000000004.6500.amr.metadata.full.tsv` after HTTP 200 / `Content-Length` / SHA-256 verification.
  * *(Note: An initial 4 MiB byte-range slice `PDG000000004.6500.amr.metadata.slice.tsv` and `data/processed/ecoli_500/` are preserved solely as an archived Phase 1 audit artifact; `data/processed/ecoli_500_v2/` is built from the complete snapshot.)*
* `https://ftp.ncbi.nlm.nih.gov/pathogen/Antimicrobial_resistance/AMRFinderPlus/database/latest/ReferenceGeneCatalog.txt`
  * Curated AMRFinderPlus Reference Gene Catalog mapping `allele` / `gene_family` to `type`, `subtype`, `class`, `subclass`, and `product_name` (BioProject `PRJNA313047`).

### Method 2: Browser Download (Isolates Browser & MicroBIGG-E)
For custom or targeted cohorts, users can export TSV/CSV files directly from the web interfaces and import them via `src/acquisition/source_importer.py`:
1. **Isolates Browser**: Filter by Organism group `Escherichia coli and Shigella`, `scientific_name:"Escherichia coli"`, and `AMR_genotypes:*` (or `number_amr_genes:[1 TO *]`), then choose **Download → Isolates table (TSV/CSV)**.
2. **MicroBIGG-E**: Query `scientific_name:"Escherichia coli"` and `type:AMR` (excluding `STRESS` and `VIRULENCE`), then export **MicroBIGG-E TSV**.

### Method 3: Google Cloud BigQuery (Not Used Automatically)
NCBI mirrors Isolates Browser and MicroBIGG-E tables on Google Cloud BigQuery (`ncbi-pathogen-detect.pdbrowser`). BigQuery access requires GCP project credentials and billing configuration; ResistAI does not bypass authentication and relies on Methods 1 and 2 instead.

---

## 2. Verified Identifiers, Metadata Fields, and AMR Separation

| Category | Verified Source Columns (`amr.metadata.tsv`) | Notes |
| :--- | :--- | :--- |
| **Stable Identifiers** | `target_acc` (e.g., `PDT000002365.3`), `asm_acc` (`GCA_...`), `biosample_acc` (`SAMN...`), `isolate_identifiers` | `target_acc`, `asm_acc`, and `biosample_acc` link Isolates Browser and MicroBIGG-E records. |
| **Taxonomy** | `scientific_name`, `taxid`, `species_taxid` | Filtered strictly to `scientific_name == "Escherichia coli"` (excluding *Shigella* spp. in the same taxgroup). |
| **Temporal & Geographic** | `collection_date`, `geo_loc_name`, `lat_lon`, `isolation_source`, `host` | `NULL` values are preserved as missing (`pd.NA`), never fabricated. |
| **Pipeline Versions** | `amrfinder_version`, `refgene_db_version`, `amrfinder_analysis_type`, `amrfinder_applied` | Older/re-annotated isolates may carry different software or database versions. |
| **AMR vs. Stress/Virulence** | `AMR_genotypes`, `AMR_genotypes_core` vs. `stress_genotypes`, `virulence_genotypes` | Primary AMR analysis uses `AMR_genotypes` only; `stress_genotypes` and `virulence_genotypes` are excluded. |

In `AMR_genotypes`, AMRFinderPlus suffixes (e.g., `=PARTIAL`, `=HMM`, `=MISTRANSLATION`, `=POINT`) indicate detection method/completeness, and each gene symbol is cross-referenced against `ReferenceGeneCatalog.txt` to populate `element_name`, `element_type`, `element_subtype`, `drug_class`, and `drug_subclass` without inventing missing annotations.

---

## 3. Scientific Integrity & Limitations

1. **Continuously Updated Resource**: NCBI Pathogen Detection updates daily; results reflect a specific snapshot (`PDG000000004.6500`) and retrieval timestamp.
2. **Pipeline Version Heterogeneity**: Different isolates in NCBI Pathogen Detection may be annotated with different AMRFinderPlus software (`amrfinder_version`) and reference database (`refgene_db_version`) versions.
3. **Genotype vs. Phenotype**: Detection of an AMR gene or point mutation is **not** proof of phenotypic antibiotic resistance or clinical treatment failure.
4. **Missing Metadata**: `NULL` or missing `collection_date`, `geo_loc_name`, or `isolation_source` must never be interpreted as absence of a characteristic.
5. **Co-occurrence**: Statistical co-occurrence of AMR genes across isolates does not establish direct biological interaction, physical plasmid linkage, or causality.
6. **Sampling & Submission Bias**: Public NCBI submissions over-represent outbreak investigations, clinical/foodborne surveillance programs, and specific countries; the 500-isolate cohort is not statistically representative of all *E. coli*.
7. **Database & Pipeline Bounds**: Detections are bounded by AMRFinderPlus cutoffs and the curated Reference Gene Catalog.

---

## 4. Citations

* NCBI Pathogen Detection Project: https://www.ncbi.nlm.nih.gov/pathogens/
* Feldgarden M, Brover V, Haft DH, et al. Validating the AMRFinder tool and resistance gene database by using antimicrobial resistance genotype-phenotype correlations in a collection of isolates. *Antimicrob Agents Chemother*. 2019;63(11):e00483-19. PMID: 31427293.
* Feldgarden M, Brover V, Gonzalez-Escalona N, et al. AMRFinderPlus and the Reference Gene Catalog facilitate examination of the genomic links among antimicrobial resistance, stress response, and virulence. *Sci Rep*. 2021;11(1):12728. doi: `10.1038/s41598-021-91456-0`. PMID: 34135355.
