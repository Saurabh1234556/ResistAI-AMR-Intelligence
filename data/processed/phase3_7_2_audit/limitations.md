# Phase 3.7.2 Backend Image Optimization Limitations

1. **Remaining ~765 MB image footprint**: `shap` depends on `numba` and `llvmlite` (~206 MB unpacked), and `scipy`/`pandas`/`numpy`/`scikit-learn` account for ~273 MB; removing `shap` would break Phase 3.3 explainability, so these scientific libraries are retained.
2. **Container stats & startup timing**: `sudo docker` requires an interactive password in this environment, so `docker stats` CPU/memory after rebuild and exact container startup seconds were not re-measured by the non-interactive agent (prior baseline `~491.5 MiB / 2 GiB` and `RestartCount=0` were reported by the user).
3. **Optional environment versions in API container**: Inside the slim API container, `get_environment_versions()` reports `"Unavailable"` for `streamlit`, `plotly`, `openpyxl`, and `biopython`, while preserving full version strings inside the Conda `analysis` environment.
4. **Non-clinical status**: All ML predictions and SHAP attributions remain research/surveillance outputs only; `meropenem` remains `exploratory_only`.
