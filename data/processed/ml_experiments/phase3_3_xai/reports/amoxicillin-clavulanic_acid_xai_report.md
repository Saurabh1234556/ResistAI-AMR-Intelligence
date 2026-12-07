# XAI Report: amoxicillin-clavulanic acid (primary)

- **Selected Pipeline (Phase 3.2.1)**: `E4` / `XGBoost`
- **Explainer**: `TreeExplainer (XGBoost)` (scale: `log-odds (margin)`)
- **Background / Explained Samples**: `200` / `400`
- **5-Fold Stability**: Top-10 Jaccard `0.5195`, Top-20 Jaccard `0.4532`, Spearman rho `0.7235`

## Top 10 Predictive Features

| Rank | Feature | Category | Mean |SHAP| | Share (%) | Direction |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | `fam__blaCMY` | Gene family | 1.7201 | 38.53% | increases_predicted_resistance |
| 2 | `cls__QUINOLONE` | Drug class | 0.4265 | 9.55% | increases_predicted_resistance |
| 3 | `fam__ampC` | Gene family | 0.2648 | 5.93% | increases_predicted_resistance |
| 4 | `fam__blaOXA` | Gene family | 0.2496 | 5.59% | increases_predicted_resistance |
| 5 | `fam__blaTEM` | Gene family | 0.2271 | 5.09% | increases_predicted_resistance |
| 6 | `mut__parC_S80I` | Point mutation | 0.1580 | 3.54% | increases_predicted_resistance |
| 7 | `int__emrD` | Intrinsic determinant | 0.1394 | 3.12% | increases_predicted_resistance |
| 8 | `mut__marR_S3N` | Point mutation | 0.1171 | 2.62% | decreases_predicted_resistance |
| 9 | `cls__TRIMETHOPRIM` | Drug class | 0.1035 | 2.32% | increases_predicted_resistance |
| 10 | `acq__blaCMY-2` | Acquired AMR gene | 0.0822 | 1.84% | increases_predicted_resistance |
