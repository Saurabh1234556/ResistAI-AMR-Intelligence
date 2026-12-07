# Phase 3.2.1 Validation Limitations

1. **Dominant BioProjects**: Three NCBI BioProjects (`PRJNA292663`, `PRJNA809394`, `PRJNA966974`) account for roughly 75% of isolates, causing large fold-size and positive-rate variance across BioProject-grouped splits.
2. **Meropenem class rarity**: Only 104 resistant isolates (1.62%) exist across 6,429 usable records; meropenem results are exploratory only and cannot be reliably validated.
3. **Calibration under study shift**: Training-only Platt/sigmoid calibration improves Brier score on most splits but can slightly degrade Brier score when held-out BioProjects have shifted base rates.
4. **Observational surveillance bias**: NCBI Pathogen Detection isolates are not a random clinical sample; results reflect genotype–phenotype associations in curated public surveillance genomes and are not clinically validated.
