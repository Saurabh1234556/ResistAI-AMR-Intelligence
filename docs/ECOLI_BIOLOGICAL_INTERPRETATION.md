# Biological Interpretation & Robustness Report: 500-Isolate NCBI *Escherichia coli* Cohort

## 1. Research Objectives
Evaluate acquired antimicrobial resistance (AMR) gene diversity, antimicrobial class distribution, stratified co-occurrence network structure, and robustness to reference-database version heterogeneity and statistical thresholds in the 500-isolate NCBI Pathogen Detection *E. coli* cohort (`ecoli_500_v2`).

## 2. Cohort Description
* **Source**: Complete NCBI Pathogen Detection snapshot `PDG000000004.6500` (`516,776` eligible *E. coli* candidates; `500` sampled deterministically with `seed=42`).
* **Determinant Categories (`244` unique symbols across `4,437` detections)**:
  * `130` acquired AMR genes (`2,116` detections; `294/500` isolates carry `>= 1` acquired gene)
  * `107` point mutations / resistance-associated alleles
  * `6` intrinsic `plus`-scope determinants (`acrF`, `blaEC`, `mdtM`, etc.)
  * `1` unclassified HMM-only call (`ant(3'')`, `3` detections)

## 3. Acquired AMR Gene Diversity (Observed Results)
* **Unique Acquired Genes**: `130` across `88` gene families (`acquired_gene_prevalence.tsv`, `acquired_family_prevalence.tsv`).
* **Acquired Gene Richness per Isolate (`N = 500`)**: Min `0`, Q25 `0.0`, Median `2.0`, Mean `4.12`, Q75 `8.0`, Max `22`. Notably, `206` isolates (`41.2%`) carry zero acquired AMR genes.
* **Most Prevalent Acquired Genes**: `sul2` (`27.6%`, `138/500`), `tet(A)` (`27.6%`, `138/500`), `aph(6)-Id` (`26.8%`, `134/500`), `aph(3'')-Ib` (`26.8%`, `134/500`), `blaTEM-1` (`24.8%`, `124/500`), `sul1` (`21.0%`, `105/500`).

## 4. Antimicrobial Class Distribution (Acquired Determinants)
* **BETA-LACTAM**: `41` unique genes, `12` families, `242` isolates (`48.4%`), `383` detections
* **AMINOGLYCOSIDE**: `22` unique genes, `21` families, `223` isolates (`44.6%`), `577` detections
* **SULFONAMIDE**: `3` unique genes, `3` families, `200` isolates (`40.0%`), `267` detections
* **TETRACYCLINE**: `7` unique genes, `7` families, `196` isolates (`39.2%`), `219` detections
* **TRIMETHOPRIM**: `10` unique genes, `10` families, `166` isolates (`33.2%`), `180` detections
* **MACROLIDE**: `8` unique genes, `7` families, `96` isolates (`19.2%`), `191` detections

## 5. Separate Network Findings (`>=5%` Prevalence, `>=5` Shared Isolates, Complete-Family BH `q <= 0.05`)
* **Network A (Acquired AMR Genes Only)**: `24` nodes, `276` tested pairs, `156` BH-significant, `156` retained edges, density `0.5652`, `1` connected component.
* **Network B (Acquired + Intrinsic Determinants)**: `28` nodes, `378` tested pairs, `166` BH-significant, `166` retained edges, density `0.4392`, `2` connected components.
* **Network C (Point Mutations Only)**: `9` nodes, `36` tested pairs, `27` BH-significant, `25` retained edges, density `0.6944`, `1` connected component.

## 6. Reference-Version Sensitivity
* **All detections**: `500` isolates, `4,437` detections, `130` unique acquired genes, `23` drug classes.
* **Excluding unmapped annotations**: `500` isolates, `4,434` detections (`ant(3'')` excluded), `130` unique acquired genes.
* **Version-matched only (`refgene_db_version == 2026-10-29.1`)**: `4` isolates, `19` detections (`6` acquired genes). **This 4-isolate subset is not representative of the 500-isolate cohort.**

## 7. Threshold Sensitivity (Acquired Network across 18 Regimes)
* `1%` prevalence (`52` nodes, `1,326` tested pairs, `309` BH-significant at `q<=0.05`): `261` edges (`min_shared=5`), `177` (`min_shared=10`), `91` (`min_shared=20`).
* `5%` prevalence (`24` nodes, `276` tested pairs, `156` BH-significant): `156`, `140`, `92` edges.
* `10%` prevalence (`13` nodes, `78` tested pairs, `65` BH-significant): `65`, `64`, `61` edges.

## 8. Robust vs. Threshold-Sensitive Observations
* **Robust Associations (persisting in all `18/18` regimes)**: `mrx(A)–mph(A)` (`shared=82`, `J=1.000`, `phi=1.000`, `q=3.60e-94`), `aph(6)-Id–aph(3'')-Ib` (`133`, `J=0.9852`, `phi=0.9898`, `q=2.03e-118`), `dfrA17–aadA5` (`53`, `J=0.8833`, `phi=0.9325`, `q=1.43e-62`), `sul2–aph(3'')-Ib` (`118`, `J=0.7662`, `phi=0.8184`, `q=2.51e-72`), `sul2–aph(6)-Id` (`117`, `J=0.7548`, `phi=0.8083`, `q=2.15e-70`), `sul1–mrx(A)` (`69`, `J=0.5847`, `phi=0.6867`, `q=1.33e-42`).
* **Threshold-Sensitive Associations (`12/18` regimes, absent at `10%` prevalence cutoff)**: `aac(6')-Ib-cr5–catB3` (`shared=25`), `blaOXA-1–catB3` (`25`), `blaOXA-1–aac(6')-Ib-cr5` (`27`), `aadA2–dfrA12` (`32`).
* **Interpretation Hypothesis (Requires Independent Validation)**: The observed strong statistical co-occurrence among `sul2–aph(3'')-Ib–aph(6)-Id`, `dfrA17–aadA5`, and `mph(A)–mrx(A)` is consistent with commonly reported multi-resistance gene clusters in literature, **but** isolate-level presence/absence alone cannot verify plasmid localization, integron structure, or co-selection.

## 9. Scientific Limitations
1. Genotypic detection is not proof of phenotypic antimicrobial resistance.
2. Co-occurrence does not establish physical linkage, plasmid co-location, or causality.
3. `496/500` isolates rely on cross-version `ReferenceGeneCatalog 2026-10-29.1` mappings for `gene_family`/`drug_class`.
4. NCBI Pathogen Detection submissions carry geographic and surveillance sampling biases.

## 10. Conclusions & Future Validation Requirements
Separating acquired AMR genes (`130`) from intrinsic `plus`-scope determinants (`6`) and point mutations (`107`) prevents inflation of core-gene counts and clarifies class-level burden. Future validation requires contig-level assembly/plasmid reconstruction (e.g., MicroBIGG-E contig coordinates) and matched phenotypic AST data (NCBI AST Browser).
