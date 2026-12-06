"""Reproducible generator for the ResistAI synthetic demonstration cohort.

IMPORTANT: This script generates purely synthetic, non-clinical records with a
fixed random seed for software testing and UI demonstration only.
"""

from __future__ import annotations

import random
from pathlib import Path

import pandas as pd

DEFAULT_SEED = 42
OUTPUT_PATH = Path(__file__).resolve().parent / "synthetic_amr_cohort.csv"

_SPECIES_PROFILES: dict[str, list[dict[str, str]]] = {
    "Escherichia coli": [
        {
            "gene_symbol": "blaCTX-M-15",
            "gene_name": "synthetic extended-spectrum beta-lactamase CTX-M-15",
            "gene_family": "CTX-M",
            "drug_class": "BETA-LACTAM",
            "resistance_mechanism": "antibiotic inactivation",
            "detection_method": "ALLELEX",
        },
        {
            "gene_symbol": "sul2",
            "gene_name": "synthetic sulfonamide-resistant dihydropteroate synthase Sul2",
            "gene_family": "sul",
            "drug_class": "SULFONAMIDE",
            "resistance_mechanism": "antibiotic target replacement",
            "detection_method": "BLASTX",
        },
        {
            "gene_symbol": "tet(A)",
            "gene_name": "synthetic tetracycline efflux MFS transporter Tet(A)",
            "gene_family": "tet(A)",
            "drug_class": "TETRACYCLINE",
            "resistance_mechanism": "antibiotic efflux",
            "detection_method": "EXACTX",
        },
        {
            "gene_symbol": "aph(3'')-Ib",
            "gene_name": "synthetic aminoglycoside O-phosphotransferase APH(3'')-Ib",
            "gene_family": "APH(3'')",
            "drug_class": "AMINOGLYCOSIDE",
            "resistance_mechanism": "antibiotic inactivation",
            "detection_method": "BLASTX",
        },
    ],
    "Klebsiella pneumoniae": [
        {
            "gene_symbol": "blaKPC-2",
            "gene_name": "synthetic carbapenem-hydrolyzing class A beta-lactamase KPC-2",
            "gene_family": "KPC",
            "drug_class": "BETA-LACTAM",
            "resistance_mechanism": "antibiotic inactivation",
            "detection_method": "ALLELEX",
        },
        {
            "gene_symbol": "blaNDM-1",
            "gene_name": "synthetic metallo-beta-lactamase NDM-1",
            "gene_family": "NDM",
            "drug_class": "BETA-LACTAM",
            "resistance_mechanism": "antibiotic inactivation",
            "detection_method": "EXACTX",
        },
        {
            "gene_symbol": "oqxA",
            "gene_name": "synthetic multidrug efflux RND transporter OqxA",
            "gene_family": "OqxAB",
            "drug_class": "QUINOLONE",
            "resistance_mechanism": "antibiotic efflux",
            "detection_method": "BLASTX",
        },
        {
            "gene_symbol": "fosA",
            "gene_name": "synthetic fosfomycin resistance glutathione transferase FosA",
            "gene_family": "FosA",
            "drug_class": "FOSFOMYCIN",
            "resistance_mechanism": "antibiotic inactivation",
            "detection_method": "BLASTX",
        },
    ],
    "Pseudomonas aeruginosa": [
        {
            "gene_symbol": "blaPDC-3",
            "gene_name": "synthetic class C beta-lactamase PDC-3",
            "gene_family": "PDC",
            "drug_class": "BETA-LACTAM",
            "resistance_mechanism": "antibiotic inactivation",
            "detection_method": "ALLELEX",
        },
        {
            "gene_symbol": "mexA",
            "gene_name": "synthetic MexAB-OprM multidrug efflux subunit MexA",
            "gene_family": "MexAB-OprM",
            "drug_class": "MULTIDRUG",
            "resistance_mechanism": "antibiotic efflux",
            "detection_method": "BLASTX",
        },
        {
            "gene_symbol": "aph(3')-IIb",
            "gene_name": "synthetic aminoglycoside O-phosphotransferase APH(3')-IIb",
            "gene_family": "APH(3')",
            "drug_class": "AMINOGLYCOSIDE",
            "resistance_mechanism": "antibiotic inactivation",
            "detection_method": "BLASTX",
        },
    ],
    "Staphylococcus aureus": [
        {
            "gene_symbol": "mecA",
            "gene_name": "synthetic PBP2a family beta-lactam-resistant peptidoglycan transpeptidase MecA",
            "gene_family": "mecA",
            "drug_class": "BETA-LACTAM",
            "resistance_mechanism": "antibiotic target replacement",
            "detection_method": "EXACTX",
        },
        {
            "gene_symbol": "erm(C)",
            "gene_name": "synthetic 23S rRNA methyltransferase Erm(C)",
            "gene_family": "Erm",
            "drug_class": "MACROLIDE",
            "resistance_mechanism": "antibiotic target alteration",
            "detection_method": "BLASTX",
        },
        {
            "gene_symbol": "tet(K)",
            "gene_name": "synthetic tetracycline efflux MFS transporter Tet(K)",
            "gene_family": "tet(K)",
            "drug_class": "TETRACYCLINE",
            "resistance_mechanism": "antibiotic efflux",
            "detection_method": "BLASTX",
        },
    ],
    "Enterococcus faecium": [
        {
            "gene_symbol": "vanA",
            "gene_name": "synthetic D-alanine--(R)-lactate ligase VanA",
            "gene_family": "vanA",
            "drug_class": "GLYCOPEPTIDE",
            "resistance_mechanism": "antibiotic target alteration",
            "detection_method": "EXACTX",
        },
        {
            "gene_symbol": "aac(6')-Ii",
            "gene_name": "synthetic aminoglycoside N-acetyltransferase AAC(6')-Ii",
            "gene_family": "AAC(6')",
            "drug_class": "AMINOGLYCOSIDE",
            "resistance_mechanism": "antibiotic inactivation",
            "detection_method": "BLASTX",
        },
        {
            "gene_symbol": "msr(C)",
            "gene_name": "synthetic ABC-F ribosomal protection protein Msr(C)",
            "gene_family": "msr",
            "drug_class": "MACROLIDE",
            "resistance_mechanism": "antibiotic target protection",
            "detection_method": "BLASTX",
        },
    ],
}

_LOCATIONS = ["Synthetic Site A", "Synthetic Site B", "Synthetic Site C"]
_YEARS = [2022, 2023, 2024, 2025]


def generate_synthetic_cohort(
    *,
    seed: int = DEFAULT_SEED,
    n_samples: int = 20,
) -> pd.DataFrame:
    """Generate a deterministic synthetic multi-species AMR cohort DataFrame."""
    rng = random.Random(seed)
    species_list = list(_SPECIES_PROFILES.keys())
    rows: list[dict[str, object]] = []

    for idx in range(1, n_samples + 1):
        sample_id = f"SYN-{idx:03d}"
        species = species_list[(idx - 1) % len(species_list)]
        year = rng.choice(_YEARS)
        location = rng.choice(_LOCATIONS)
        pool = _SPECIES_PROFILES[species]
        k_genes = rng.randint(2, min(3, len(pool)))
        chosen_genes = rng.sample(pool, k=k_genes)

        for g_idx, gene in enumerate(chosen_genes, start=1):
            start = 100 + (g_idx - 1) * 1400 + rng.randint(0, 150)
            stop = start + rng.randint(600, 1150)
            rows.append(
                {
                    "sample_id": sample_id,
                    "species": species,
                    "contig": f"{sample_id}_contig_{g_idx}",
                    "start": start,
                    "stop": stop,
                    "strand": rng.choice(["+", "-"]),
                    "gene_symbol": gene["gene_symbol"],
                    "gene_name": gene["gene_name"],
                    "gene_family": gene["gene_family"],
                    "element_type": "AMR",
                    "element_subtype": "AMR",
                    "drug_class": gene["drug_class"],
                    "resistance_mechanism": gene["resistance_mechanism"],
                    "detection_method": gene["detection_method"],
                    "confidence_tier": "Synthetic Demo",
                    "identity_pct": round(rng.uniform(95.0, 100.0), 2),
                    "coverage_pct": round(rng.uniform(92.0, 100.0), 2),
                    "collection_year": year,
                    "location": location,
                    "data_source_type": "Synthetic Demonstration",
                }
            )

    return pd.DataFrame(rows)


def main() -> None:
    df = generate_synthetic_cohort(seed=DEFAULT_SEED, n_samples=20)
    df.to_csv(OUTPUT_PATH, index=False)
    print(f"Generated {len(df)} synthetic records across {df['sample_id'].nunique()} samples -> {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
