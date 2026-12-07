# ResistAI — Explainable AI (XAI) Methodology & Interpretation Guide

## 1. Overview

The ResistAI Phase 3.3 XAI package (`src/ml/explainability/`) provides global, local, biological, and cross-fold stability explanations for the validated Phase 3.2.1 antimicrobial resistance (AMR) prediction models (`data/processed/ml_experiments/phase3_2_1/revised_benchmark_results.tsv`).

All models explained are selected strictly via training-only BioProject-grouped inner cross-validation (`inner_cv_pr_auc`) and evaluated on multi-study (`test_bioprojects >= 2`) outer test partitions.

---

## 2. Model-Specific Explainers

Explanations are computed on the fitted uncalibrated base pipeline (`Pipeline([('prep', ...), ('model', ...)])`) trained strictly on the training partition so that preprocessing (`SimpleImputer`, `StandardScaler`) is never fitted on test data and calibration wrappers do not obscure native feature attributions:

| Model Family | SHAP Explainer | Attribution Scale | Notes |
| --- | --- | --- | --- |
| `XGBoost` | `shap.TreeExplainer` | Log-odds (margin) | Exact tree-path SHAP values. |
| `RandomForest` | `shap.TreeExplainer` | Probability (class 1 = Resistant) | Extracts positive-class (`[:, :, 1]` / `[1]`) binary SHAP values. |
| `LogisticRegression` | `shap.LinearExplainer` | Log-odds | Exact linear SHAP with training-set background distribution. |
| `SVM` (RBF) | `shap.KernelExplainer` | Probability (class 1 = Resistant) | Documented sampling approximation (`nsamples=100`) on a small stratified background/explain subset when RBF SVM is selected. |

---

## 3. Background & Explanation Sampling

- **Background dataset**: Stratified subsample (`max_background = 200`, `seed = 42`) drawn strictly from the outer **training** partition (`X_train`, `y_train`).
- **Explanation dataset**: Stratified subsample (`max_explain = 400`, `seed = 42`) drawn from the frozen outer **test** partition (`X_test`, `y_test`) strictly *after* model selection and training are complete.
- Outer test labels are never used to tune hyperparameters, select feature blocks, or refit preprocessing.

---

## 4. Biological Feature Mapping & Interpretation Caveats

Features are mapped to five genomic categories via `src/ml/explainability/biological_mapping.py` and linked to NCBI `ReferenceGeneCatalog.txt` annotations (`product_name`, `gene_family`, `amr_class`, `amr_subclass`, `element_type`, `element_subtype`):

- `acq__`: Acquired AMR genes
- `mut__`: Point mutations / resistance-associated alleles
- `int__`: Intrinsic determinants
- `fam__`: Aggregated AMRFinderPlus gene families
- `cls__`: AMRFinderPlus curated determinant-to-drug-class counts

### Predictive Importance vs. Biological Causality

- **Predictive importance** (`mean |SHAP|`) measures how much a feature shifts a model's predicted log-odds or probability across evaluated isolates.
- **Statistical association** can arise from co-carriage on mobile genetic elements (e.g., `sul2` / `aph(3'')-Ib` / `aph(6)-Id` or `mph(A)` / `mrx(A)`), clonal lineage structure, or BioProject-specific sampling bias.
- **Established biological mechanism** requires microbiological and genetic evidence independent of observational SHAP values.
- **Annotation/dataset artifacts**: `cls__*` and `fam__*` features encode curated ontology groupings; missing catalog matches are handled gracefully and flagged (`catalog_matched = False`).

**SHAP values must never be interpreted as proof of causal biological mechanism.**

---

## 5. Cross-Fold Explanation Stability

To assess whether explanations generalize across independent study populations, `src/ml/explainability/stability.py` retrains each antibiotic's selected `(feature_block, model_name)` across all 5 outer BioProject-grouped `StratifiedGroupKFold` folds (using inner CV strictly within each fold's training set) and computes across all 10 fold pairs:

- **Top-10 Jaccard overlap** (`top10_jaccard_mean`, `top10_jaccard_min`)
- **Top-20 Jaccard overlap** (`top20_jaccard_mean`, `top20_jaccard_min`)
- **Spearman rank correlation** (`spearman_rho_mean`, `spearman_rho_min`)
- Per-feature mean and standard deviation of `mean |SHAP|` and rank across folds.

---

## 6. Output Artifacts

All Phase 3.3 outputs are written to `data/processed/ml_experiments/phase3_3_xai/`:

- `xai_manifest.json`
- `xai_validation_report.json`
- `global_feature_importance.tsv`
- `shap_values_summary.tsv` (Top 20 per antibiotic)
- `local_explanations.tsv` (Representative TP, TN, FN, FP isolates)
- `fold_stability.tsv`
- `biological_feature_annotations.tsv`
- `figures/` (SHAP beeswarm, Top-20 bars, local waterfall/bars, cross-antibiotic heatmap, category contributions, cross-fold stability)
- `reports/` (Per-antibiotic markdown summaries)
