# XAI Report: trimethoprim-sulfamethoxazole (primary)

- **Selected Pipeline (Phase 3.2.1)**: `E4` / `XGBoost`
- **Explainer**: `TreeExplainer (XGBoost)` (scale: `log-odds (margin)`)
- **Background / Explained Samples**: `200` / `400`
- **5-Fold Stability**: Top-10 Jaccard `0.43`, Top-20 Jaccard `0.406`, Spearman rho `0.7614`

## Top 10 Predictive Features

| Rank | Feature | Category | Mean |SHAP| | Share (%) | Direction |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | `cls__TRIMETHOPRIM` | Drug class | 3.1200 | 57.90% | increases_predicted_resistance |
| 2 | `cls__SULFONAMIDE` | Drug class | 0.5528 | 10.26% | increases_predicted_resistance |
| 3 | `fam__parC` | Gene family | 0.3038 | 5.64% | increases_predicted_resistance |
| 4 | `acq__sul2` | Acquired AMR gene | 0.2070 | 3.84% | increases_predicted_resistance |
| 5 | `acq__sul1` | Acquired AMR gene | 0.1444 | 2.68% | increases_predicted_resistance |
| 6 | `cls__TETRACYCLINE` | Drug class | 0.1094 | 2.03% | decreases_predicted_resistance |
| 7 | `acq__aph(3'')-Ib` | Acquired AMR gene | 0.0630 | 1.17% | decreases_predicted_resistance |
| 8 | `cls__QUINOLONE` | Drug class | 0.0613 | 1.14% | increases_predicted_resistance |
| 9 | `acq__blaTEM-1` | Acquired AMR gene | 0.0523 | 0.97% | increases_predicted_resistance |
| 10 | `cls__AMINOGLYCOSIDE` | Drug class | 0.0448 | 0.83% | decreases_predicted_resistance |
