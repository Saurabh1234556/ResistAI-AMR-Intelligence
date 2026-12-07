# Phase 3.4.1 Inference Validation Limitations

1. **Non-clinical status**: All inference outputs are statistical resistance probabilities trained on public NCBI surveillance genomes and are not clinical AST results.
2. **AMRFinderPlus vocabulary boundary**: Raw AMRFinderPlus ingestion maps only alleles, point mutations, gene families, and drug classes present in the fixed training schema; novel alleles outside the training vocabulary are ignored and logged as warnings.
3. **E4 family/class dependency**: Six of eight models (`ampicillin`, `trimethoprim-sulfamethoxazole`, `tetracycline`, `ceftriaxone`, `amoxicillin-clavulanic acid`, `meropenem`) use `E4` (`acq + mut + int + fam + cls`). Raw AMRFinderPlus tables lacking `Hierarchy node`/`Class` columns require `ReferenceGeneCatalog.txt` fallback and are rejected if neither is available.
4. **Default 0.5 threshold**: Default binary classification uses `0.5`, which is not tuned for clinical sensitivity/specificity trade-offs.
5. **Ciprofloxacin calibration**: Uses uncalibrated `RandomForest` probabilities because post-hoc sigmoid calibration degraded Brier score (`0.0503 -> 0.0662`) in Phase 3.2.1.
6. **Meropenem exploratory status**: `meropenem` (`1.62%` resistant) remains `exploratory_only`.
