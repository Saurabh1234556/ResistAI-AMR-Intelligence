# Phase 3.5.1 Frontend Integration & QA Limitations

1. **Charting vendor chunk**: `charts-vendor` (`recharts`) is `401.32 KiB` (`410.95 kB` Vite reported) and is loaded lazily only when chart pages mount; entry `index` chunk is `255.86 KiB` (`262.00 kB`).
2. **Non-clinical status**: All ML predictions and SHAP attributions remain strictly research and surveillance outputs; `meropenem` is flagged `exploratory_only`.
3. **Browser automation scope**: Headless Google Chrome Playwright QA verified all 11 pages, desktop (`1440x900`) and mobile (`390x844`) layouts, theme toggle, dataset switching, single/batch prediction, CSV/AMRFinderPlus uploads, error handling, and CSV export. Visual aesthetic inspection by a human reviewer on physical mobile hardware remains optional.
