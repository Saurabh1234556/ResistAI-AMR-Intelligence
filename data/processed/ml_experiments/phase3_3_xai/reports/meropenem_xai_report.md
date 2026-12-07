# XAI Report: meropenem (exploratory_only)

- **Selected Pipeline (Phase 3.2.1)**: `E4` / `XGBoost`
- **Explainer**: `TreeExplainer (XGBoost)` (scale: `log-odds (margin)`)
- **Background / Explained Samples**: `200` / `400`
- **5-Fold Stability**: Top-10 Jaccard `0.3896`, Top-20 Jaccard `0.4637`, Spearman rho `0.7556`

## Top 10 Predictive Features

| Rank | Feature | Category | Mean |SHAP| | Share (%) | Direction |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | `fam__blaNDM` | Gene family | 1.3276 | 21.13% | increases_predicted_resistance |
| 2 | `mut__gyrA_D87N` | Point mutation | 0.8842 | 14.07% | increases_predicted_resistance |
| 3 | `fam__blaOXA` | Gene family | 0.3244 | 5.16% | increases_predicted_resistance |
| 4 | `int__emrD` | Intrinsic determinant | 0.2650 | 4.22% | increases_predicted_resistance |
| 5 | `int__mdtM` | Intrinsic determinant | 0.2484 | 3.95% | increases_predicted_resistance |
| 6 | `acq__tet(A)` | Acquired AMR gene | 0.2119 | 3.37% | decreases_predicted_resistance |
| 7 | `fam__blaKPC` | Gene family | 0.2084 | 3.32% | neutral_or_absent |
| 8 | `cls__MULTIDRUG` | Drug class | 0.1858 | 2.96% | decreases_predicted_resistance |
| 9 | `acq__blaCMY-2` | Acquired AMR gene | 0.1376 | 2.19% | increases_predicted_resistance |
| 10 | `cls__AMINOGLYCOSIDE` | Drug class | 0.1373 | 2.19% | decreases_predicted_resistance |
