# XAI Report: gentamicin (primary)

- **Selected Pipeline (Phase 3.2.1)**: `E1` / `XGBoost`
- **Explainer**: `TreeExplainer (XGBoost)` (scale: `log-odds (margin)`)
- **Background / Explained Samples**: `200` / `400`
- **5-Fold Stability**: Top-10 Jaccard `0.7112`, Top-20 Jaccard `0.6251`, Spearman rho `0.7868`

## Top 10 Predictive Features

| Rank | Feature | Category | Mean |SHAP| | Share (%) | Direction |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | `acq__sul1` | Acquired AMR gene | 1.2927 | 22.15% | increases_predicted_resistance |
| 2 | `acq__aac(3)-IId` | Acquired AMR gene | 0.8602 | 14.74% | increases_predicted_resistance |
| 3 | `acq__aac(3)-VIa` | Acquired AMR gene | 0.7623 | 13.06% | increases_predicted_resistance |
| 4 | `acq__aac(3)-IIe` | Acquired AMR gene | 0.6661 | 11.41% | increases_predicted_resistance |
| 5 | `acq__aadA1` | Acquired AMR gene | 0.4196 | 7.19% | increases_predicted_resistance |
| 6 | `acq__sul2` | Acquired AMR gene | 0.2214 | 3.79% | increases_predicted_resistance |
| 7 | `acq__aac(3)-IVa` | Acquired AMR gene | 0.1995 | 3.42% | increases_predicted_resistance |
| 8 | `acq__catB3` | Acquired AMR gene | 0.1176 | 2.01% | increases_predicted_resistance |
| 9 | `acq__ble` | Acquired AMR gene | 0.0773 | 1.32% | increases_predicted_resistance |
| 10 | `acq__dfrA1` | Acquired AMR gene | 0.0720 | 1.23% | decreases_predicted_resistance |
