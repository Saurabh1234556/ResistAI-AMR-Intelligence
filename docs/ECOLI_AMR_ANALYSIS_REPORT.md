# Real-world *Escherichia coli* AMR Diversity & Co-occurrence Analysis Report (Post-Audit)

## 1. Research Objective
Characterize antimicrobial resistance (AMR) determinant diversity, operational core/accessory profiles, and sample-level co-occurrence patterns across 500 unique *Escherichia coli* isolates sampled from the complete NCBI Pathogen Detection snapshot `PDG000000004.6500`.

## 2. Data Source and Cohort Selection
* **Source**: NCBI Pathogen Detection (`Escherichia_coli_Shigella/latest_snps/AMR/PDG000000004.6500.amr.metadata.tsv`, `559,978,414` bytes, SHA-256 `dec1e9284fe2fac587fe86f53d062792f0c342007b38e70d1f484804a730395d`).
* **Candidate Filtering**: Out of `599,355` total rows, `82,579` were excluded (`82,561` non-*Escherichia coli* including `70,519` *Shigella* rows, plus `18` *E. coli* rows lacking `AMR_genotypes`), yielding `516,776` eligible *E. coli* candidates.
* **Cohort Selection**: `500` unique isolates selected deterministically without replacement (`seed=42`).

## 3. Dataset & Determinant Category Breakdown
* **AMR Detections**: `4,437` AMR-only detections (`stress_genotypes` and `virulence_genotypes` excluded).
* **Unique Determinant Symbols (`244` total)** classified strictly by AMRFinderPlus `scope`, `element_type`, `element_subtype`, and `detection_method` (`determinant_classification.tsv`):
  * **Acquired antimicrobial resistance genes** (`scope=core`, `subtype=AMR`): `130`
  * **Point mutations / resistance-associated alleles** (`subtype=POINT` / `method=POINT`, e.g., `gyrA_S83L`, `gyrA_D87N`, `parC_S80I`): `107`
  * **Intrinsic resistance-associated genes** (`scope=plus`, `subtype=AMR`, e.g., `acrF`, `blaEC`, `mdtM`): `6`
  * **Unclassified** (unmapped HMM-level `ant(3'')`): `1`
* **Temporal & Geographic Coverage**: `418/500` isolates have `collection_year` (`1980`–`2026`); `440/500` have `country` across `53` countries.

## 4. Gene Diversity & Prevalence
* **Isolate Determinant Richness**: Min `2`, Q25 `3.0`, Median `6.0`, Mean `8.76`, Q75 `13.0`, Max `28` unique determinants per isolate.
* **Frequency Spectrum**: `111` singletons (1 isolate), `77` in `2–9` isolates, `56` in `>= 10` isolates.
* **Top Determinants by Isolate Prevalence (`N = 500`)**:
  * Intrinsic (`plus`-scope): `acrF` (`97.2%`, `486/500`), `blaEC` (`96.8%`, `484/500`), `mdtM` (`88.4%`, `442/500`)
  * Acquired (`core`-scope): `sul2` (`27.6%`, `138/500`), `tet(A)` (`27.6%`, `138/500`), `aph(6)-Id` (`26.8%`, `134/500`), `aph(3'')-Ib` (`26.8%`, `134/500`), `blaTEM-1` (`24.8%`, `124/500`), `sul1` (`21.0%`, `105/500`)
  * Point mutation (`core`-scope): `gyrA_S83L` (`25.4%`, `127/500`)

## 5. Operational Core / Accessory Classification
Under default cohort-specific operational thresholds (not universal biological definitions):
* **Core (`>= 95%`)**: `2` determinants — **both are intrinsic `plus`-scope genes** (`acrF`, `blaEC`); `0` acquired AMR genes reach `>= 95%`.
* **Intermediate (`10% to <95%`)**: `19` (`13` acquired, `4` point mutations, `2` intrinsic)
* **Rare/Accessory (`< 10%`)**: `223` (`117` acquired, `103` point mutations, `2` intrinsic, `1` unclassified)

## 6. Co-occurrence, Complete-Family Multiple Testing & Network Analysis
* Constructed from the `500 x 244` binary presence/absence matrix (`57` intra-isolate duplicate detections collapsed to `1`). Category-specific matrices (`acquired_gene_matrix.csv`, `mutation_allele_matrix.csv`, `intrinsic_gene_matrix.csv`) are also exported.
* **Multiple-Testing Procedure**: For the `37` determinants with `>= 5%` prevalence, two-sided Fisher's exact tests were computed across **all `666` pairs** (`37 * 36 / 2`), and Benjamini–Hochberg FDR (`q <= 0.05`) was applied across the **complete 666-test family** *before* applying display filters (`min_shared_isolates >= 5`):
  * Total hypotheses tested: `666` (`666` valid Fisher tests)
  * Significant (`q <= 0.05`) before display filters: `325`
  * Retained after display filter (`shared_isolates >= 5`) + FDR: `319` edges (`37` nodes, density `0.4790`, `2` connected components)
* **Identical Profiles**: Pairs with identical binary profiles yield `Jaccard = 1.0` and `phi = 1.0`; this is a mathematical identity and must not be interpreted as proof of physical linkage.

## 7. Sensitivity Analysis & Reference Database Version Heterogeneity
* **Prevalence Cutoffs** (`min_shared >= 5`, complete-family `q <= 0.05`): `1%` (`60` genes, `1,770` tests), `5%` (`37` genes, `666` tests, `319` edges), `10%` (`21` genes, `210` tests).
* **Reference DB Versions**: `2026-03-24.1` (`464` isolates, median richness `6.0`), `2026-08-07.1` (`17`, median `8.0`), `2026-05-15.1` (`15`, median `13.0`), `2026-10-29.1` (`4`, median `3.0`). Because NCBI FTP hosts only `latest` `ReferenceGeneCatalog.txt` (`2026-10-29.1`), `4,415` detections are cross-version mapped, `19` are version-matched, and `3` (`ant(3'')`) remain unmapped (`Unclassified`).

## 8. Scientific & Statistical Limitations
* Genotypic detections do **not** prove phenotypic antimicrobial resistance or clinical treatment failure.
* Statistical co-occurrence does **not** establish physical plasmid linkage, functional cooperation, or causality.
* High network degree reflects sample co-occurrence frequency, not biological importance.
* NCBI submissions reflect surveillance and outbreak sampling biases and are not globally representative.
