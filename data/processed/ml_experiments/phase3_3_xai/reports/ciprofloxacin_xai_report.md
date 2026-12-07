# XAI Report: ciprofloxacin (primary)

- **Selected Pipeline (Phase 3.2.1)**: `E3` / `RandomForest`
- **Explainer**: `TreeExplainer (RandomForest)` (scale: `probability (class 1)`)
- **Background / Explained Samples**: `200` / `400`
- **5-Fold Stability**: Top-10 Jaccard `0.641`, Top-20 Jaccard `0.7945`, Spearman rho `0.7267`

## Top 10 Predictive Features

| Rank | Feature | Category | Mean |SHAP| | Share (%) | Direction |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | `mut__gyrA_S83L` | Point mutation | 0.0767 | 14.54% | increases_predicted_resistance |
| 2 | `mut__parC_S80I` | Point mutation | 0.0760 | 14.41% | increases_predicted_resistance |
| 3 | `mut__gyrA_D87N` | Point mutation | 0.0725 | 13.75% | increases_predicted_resistance |
| 4 | `acq__blaCTX-M-15` | Acquired AMR gene | 0.0213 | 4.03% | increases_predicted_resistance |
| 5 | `acq__mph(A)` | Acquired AMR gene | 0.0185 | 3.50% | increases_predicted_resistance |
| 6 | `mut__parC_E84V` | Point mutation | 0.0184 | 3.48% | increases_predicted_resistance |
| 7 | `mut__uhpT_E350Q` | Point mutation | 0.0168 | 3.19% | increases_predicted_resistance |
| 8 | `acq__mrx(A)` | Acquired AMR gene | 0.0130 | 2.46% | increases_predicted_resistance |
| 9 | `mut__ptsI_V25I` | Point mutation | 0.0125 | 2.36% | increases_predicted_resistance |
| 10 | `mut__parE_I529L` | Point mutation | 0.0124 | 2.35% | increases_predicted_resistance |
