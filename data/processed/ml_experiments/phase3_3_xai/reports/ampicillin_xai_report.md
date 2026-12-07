# XAI Report: ampicillin (primary)

- **Selected Pipeline (Phase 3.2.1)**: `E4` / `LogisticRegression`
- **Explainer**: `LinearExplainer (LogisticRegression)` (scale: `log-odds`)
- **Background / Explained Samples**: `200` / `400`
- **5-Fold Stability**: Top-10 Jaccard `0.5481`, Top-20 Jaccard `0.5165`, Spearman rho `0.6739`

## Top 10 Predictive Features

| Rank | Feature | Category | Mean |SHAP| | Share (%) | Direction |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | `acq__blaTEM-1` | Acquired AMR gene | 1.2981 | 10.50% | increases_predicted_resistance |
| 2 | `fam__blaTEM` | Gene family | 1.2146 | 9.82% | increases_predicted_resistance |
| 3 | `acq__blaCMY-2` | Acquired AMR gene | 1.0160 | 8.22% | increases_predicted_resistance |
| 4 | `fam__blaCMY` | Gene family | 0.9462 | 7.65% | increases_predicted_resistance |
| 5 | `fam__blaCTX-M` | Gene family | 0.9282 | 7.51% | increases_predicted_resistance |
| 6 | `acq__blaCTX-M-1` | Acquired AMR gene | 0.4037 | 3.27% | increases_predicted_resistance |
| 7 | `acq__blaCTX-M-15` | Acquired AMR gene | 0.3573 | 2.89% | increases_predicted_resistance |
| 8 | `acq__blaCTX-M-27` | Acquired AMR gene | 0.2266 | 1.83% | increases_predicted_resistance |
| 9 | `fam__blaSHV` | Gene family | 0.1948 | 1.58% | increases_predicted_resistance |
| 10 | `mut__ampC_C-42T` | Point mutation | 0.1924 | 1.56% | increases_predicted_resistance |
