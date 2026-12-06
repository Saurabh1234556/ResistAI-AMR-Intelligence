# Scientific Methods & Statistical Documentation

## 1. Canonical Normalization
Precomputed outputs from AMRFinderPlus, CARD RGI, and generic CSV/TSV tables are mapped into a unified schema (`src/schema.py`) without altering underlying biological calls.

## 2. Species Comparison
* **Eligibility**: Requires `>= 2` distinct values in `species`.
* **Sample-Aware Prevalence**: When multiple unique `sample_id` values exist, per-species gene prevalence is computed as:
  $$\text{Prevalence (\%)} = \frac{\text{Unique samples in species carrying gene } g}{\text{Total unique samples in species}} \times 100$$
* Single-fixture datasets report raw detection counts only.

## 3. Gene Co-occurrence Network
* **Binary Presence/Absence Matrix**: Intra-sample duplicate detections of the same gene are collapsed to `1` (`src/analytics/cooccurrence.py`).
* **Jaccard Similarity**: For gene pair $(A, B)$ with $a$ shared samples, $b$ samples with $A$ only, and $c$ samples with $B$ only:
  $$J(A, B) = \frac{a}{a + b + c}$$
* **Phi Correlation ($\phi$)**: For $2 \times 2$ contingency table $(a, b, c, d)$:
  $$\phi = \frac{ad - bc}{\sqrt{(a+b)(c+d)(a+c)(b+d)}}$$
  When any marginal sum is `0` (zero variance), $\phi$ is reported as `NaN` rather than dividing by zero.
* **Fisher's Exact Test & Benjamini–Hochberg FDR**: Optional two-sided Fisher's exact test (`scipy.stats.fisher_exact`) across tested pairs, followed by Benjamini–Hochberg step-up FDR adjustment (`q_value`).
* **Interpretation**: Co-occurrence reflects statistical association across samples and does **not** prove physical linkage, plasmid co-location, or biological interaction.

## 4. Genomic Surveillance
* Sample counts (`nunique(sample_id)`) are reported separately from detection-record counts (`len(df)`).
* Geographic summaries use location-level bar charts and never invent latitude/longitude coordinates.
