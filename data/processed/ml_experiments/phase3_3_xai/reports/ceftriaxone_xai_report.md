# XAI Report: ceftriaxone (primary)

- **Selected Pipeline (Phase 3.2.1)**: `E4` / `XGBoost`
- **Explainer**: `TreeExplainer (XGBoost)` (scale: `log-odds (margin)`)
- **Background / Explained Samples**: `200` / `400`
- **5-Fold Stability**: Top-10 Jaccard `0.4425`, Top-20 Jaccard `0.4325`, Spearman rho `0.7779`

## Top 10 Predictive Features

| Rank | Feature | Category | Mean |SHAP| | Share (%) | Direction |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | `fam__blaCTX-M` | Gene family | 1.6691 | 30.61% | increases_predicted_resistance |
| 2 | `fam__blaCMY` | Gene family | 1.4285 | 26.20% | increases_predicted_resistance |
| 3 | `cls__QUINOLONE` | Drug class | 0.2968 | 5.44% | increases_predicted_resistance |
| 4 | `mut__parC_S80I` | Point mutation | 0.2438 | 4.47% | increases_predicted_resistance |
| 5 | `mut__gyrA_S83L` | Point mutation | 0.1843 | 3.38% | increases_predicted_resistance |
| 6 | `fam__ampC` | Gene family | 0.1506 | 2.76% | increases_predicted_resistance |
| 7 | `acq__mph(A)` | Acquired AMR gene | 0.1386 | 2.54% | increases_predicted_resistance |
| 8 | `acq__blaCMY-2` | Acquired AMR gene | 0.1222 | 2.24% | increases_predicted_resistance |
| 9 | `cls__TRIMETHOPRIM` | Drug class | 0.1150 | 2.11% | increases_predicted_resistance |
| 10 | `mut__marR_S3N` | Point mutation | 0.1035 | 1.90% | decreases_predicted_resistance |
