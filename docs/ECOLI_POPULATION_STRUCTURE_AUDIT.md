# Population Structure, Metadata Bias, and Epidemiological Robustness Audit (`ecoli_500_v2`)

## 1. Cohort-Selection & Sampling Audit
* **Source Population**: Complete NCBI Pathogen Detection snapshot `PDG000000004.6500` (`599,355` total rows; `516,776` eligible *Escherichia coli* candidates after excluding `82,561` non-*E. coli* rows including `70,519` *Shigella* rows and `18` rows without `AMR_genotypes`).
* **Sampling**: Deterministic uniform random sampling without replacement (`seed=42`, `n=500`) over eligible rows (`cohort_manifest.json`).
* **Limits of Inference**: Uniform sampling from NCBI Pathogen Detection reproduces the submission biases of public surveillance (over-representing USA/UK and outbreak/MDR submissions) and is **not** globally representative. Potential clustering by submitting BioProject/study is unmeasured in `isolates.tsv` and remains an unresolved source of non-independence.

## 2. Metadata Completeness, Missingness & Denominator Verification (`N = 500`)
All percentages and denominators were independently verified against `isolates.tsv` (`sum(isolate_count) == 500` across geographic, temporal, and isolation-source tables; missing metadata is explicitly tabulated as `Missing` / `Missing / Not Provided` and never silently excluded or treated as negative):
* `biosample_accession`, `amrfinderplus_version`, `refgene_db_version`: `500/500` (`100.0%`)
* `country` / `location`: `440/500` (`88.0%`); `60` (`12.0%`) missing
* `collection_year`: `418/500` (`83.6%`, `1980`–`2026`); `82` (`16.4%`) missing
* `assembly_accession`: `406/500` (`81.2%`); `94` (`18.8%`) missing
* `isolation_source`: `316/500` (`63.2%`); `184` (`36.8%`) missing (`190` including `"not provided"`/`"not collected"`)
* **Complete 4-field metadata**: `273/500` (`54.6%`); `41` (`8.2%`) missing all four.

## 3. Geographic, Temporal & Isolation-Source Summaries
* **Geographic (`min_group_size = 15`)**: Only 5 of 53 countries meet `n >= 15`: `USA` (`178`, `36.52%` with acquired AMR), `United Kingdom` (`67`, `47.76%`), `France` (`15`, `66.67%`), `China` (`15`, `93.33%`), `Canada` (`15`, `60.00%`). Remaining `48` countries (`< 15`) are excluded from comparative ranking.
* **Temporal**: `1980–2015` (`84`, `57.14%`), `2016–2018` (`92`, `67.39%`), `2019–2021` (`116`, `52.59%`), `2022–2026` (`126`, `51.59%`), `Missing` (`82`, `70.73%`).
* **Isolation Source**: `Missing / Not Provided` (`190`, `54.74%`), `Human / Clinical Specimen` (`166`, `59.04%`), `Ambiguous / Other` (`112`, `65.18%`), `Animal / Livestock` (`16`, `75.00%`), `Food / Retail Meat` (`9`, `<15`), `Environmental / Water` (`7`, `<15`).
* **Wilson 95% CIs**: Computed using stratum isolate counts (`denominator_isolates >= 15`) as denominators, never detection counts.

## 4. Multiple-Testing Correction Methodology Within Strata
For each stratum with `n >= 50` isolates (`USA`, `United Kingdom`, four temporal bins, `Human / Clinical Specimen`, `Missing / Not Provided`, `Ambiguous / Other`), all acquired genes with `>= 5%` prevalence in that stratum define the complete hypothesis-testing family of `k * (k - 1) / 2` pairs (e.g., `136` pairs in `USA`, `105` in `UK`, `253` in `2022–2026`). Two-sided Fisher's exact tests and **Benjamini–Hochberg FDR (`bh_q_value`)** are computed across that complete within-stratum family (`stratified_associations.tsv`).

## 5. Identical & Near-Identical Gene Profile Audit (`N = 500`)
* **`mph(A)` vs `mrx(A)`**: `both=82`, `a_only=0`, `b_only=0`, `neither=418` — **100% identical binary presence/absence profile** across the 500 isolates, mathematically guaranteeing `Jaccard = 1.0` and `phi = 1.0`.
* **`aph(3'')-Ib` vs `aph(6)-Id`**: `both=133`, `a_only=1`, `b_only=1`, `neither=365` — nearly identical (`2` discordant isolates; `Jaccard = 0.9852`, `phi = 0.9898`).
* **`aadA5` vs `dfrA17`**: `both=53`, `a_only=0`, `b_only=7`, `neither=440` — nested/nearly identical (`Jaccard = 0.8833`, `phi = 0.9325`).

## 6. Descriptive Stratification vs. Independent Replication
Because geographic, temporal, and isolation-source strata are **overlapping/nested subsets of the same 500 isolates** (not independent cohorts), observing `mph(A)–mrx(A)` or `aph(3'')-Ib–aph(6)-Id` across multiple strata demonstrates internal consistency across metadata slices, **not** independent replication, physical plasmid linkage, transmission, or causality.
