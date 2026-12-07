# XAI Report: tetracycline (primary)

- **Selected Pipeline (Phase 3.2.1)**: `E4` / `XGBoost`
- **Explainer**: `TreeExplainer (XGBoost)` (scale: `log-odds (margin)`)
- **Background / Explained Samples**: `200` / `400`
- **5-Fold Stability**: Top-10 Jaccard `0.3919`, Top-20 Jaccard `0.4364`, Spearman rho `0.786`

## Top 10 Predictive Features

| Rank | Feature | Category | Mean |SHAP| | Share (%) | Direction |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | `cls__TETRACYCLINE` | Drug class | 3.7235 | 52.29% | increases_predicted_resistance |
| 2 | `acq__tet(A)` | Acquired AMR gene | 0.6501 | 9.13% | increases_predicted_resistance |
| 3 | `acq__tet(B)` | Acquired AMR gene | 0.2813 | 3.95% | increases_predicted_resistance |
| 4 | `acq__aadA5` | Acquired AMR gene | 0.1794 | 2.52% | increases_predicted_resistance |
| 5 | `int__emrD` | Intrinsic determinant | 0.1609 | 2.26% | decreases_predicted_resistance |
| 6 | `acq__aph(3')-Ia` | Acquired AMR gene | 0.1523 | 2.14% | increases_predicted_resistance |
| 7 | `fam__blaCTX-M` | Gene family | 0.1444 | 2.03% | decreases_predicted_resistance |
| 8 | `cls__MACROLIDE` | Drug class | 0.1016 | 1.43% | increases_predicted_resistance |
| 9 | `acq__sul2` | Acquired AMR gene | 0.0900 | 1.26% | increases_predicted_resistance |
| 10 | `fam__blaCMY` | Gene family | 0.0892 | 1.25% | increases_predicted_resistance |
