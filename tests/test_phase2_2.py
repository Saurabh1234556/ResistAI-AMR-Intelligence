"""Pytest suite for Phase 2.2: Biological interpretation, stratified networks, and robustness."""

import json
from pathlib import Path

import pandas as pd

from src.analytics.biological_interpretation import (
    ACQUIRED_CAT,
    INTRINSIC_CAT,
    MUTATION_CAT,
    analyze_acquired_diversity,
    analyze_antimicrobial_classes,
    analyze_reference_version_sensitivity,
    build_stratified_networks,
    filter_detections_by_category,
    run_acquired_threshold_sensitivity,
)
from src.analytics.gene_diversity import classify_amr_determinants, compute_gene_prevalence
from src.data_loader import load_ncbi_ecoli_cohort


def test_acquired_mutation_intrinsic_filtering_and_empty_sparse() -> None:
    df = pd.DataFrame(
        [
            {"sample_id": "S1", "gene_symbol": "sul2", "gene_family": "sul2", "drug_class": "SULFONAMIDE", "drug_subclass": "SULFONAMIDE", "refgene_db_version": "2026-10-29.1", "annotation_provenance": "Version-matched"},
            {"sample_id": "S1", "gene_symbol": "acrF", "gene_family": "acrF", "drug_class": "EFFLUX", "drug_subclass": "EFFLUX", "refgene_db_version": "2026-10-29.1", "annotation_provenance": "Version-matched"},
            {"sample_id": "S1", "gene_symbol": "gyrA_S83L", "gene_family": "gyrA", "drug_class": "QUINOLONE", "drug_subclass": "QUINOLONE", "refgene_db_version": "2026-03-24.1", "annotation_provenance": "Cross-version"},
            {"sample_id": "S2", "gene_symbol": "acrF", "gene_family": "acrF", "drug_class": "EFFLUX", "drug_subclass": "EFFLUX", "refgene_db_version": "2026-03-24.1", "annotation_provenance": "Cross-version"},
        ]
    )
    det_cls = pd.DataFrame(
        [
            {"gene_symbol": "sul2", "determinant_category": ACQUIRED_CAT},
            {"gene_symbol": "acrF", "determinant_category": INTRINSIC_CAT},
            {"gene_symbol": "gyrA_S83L", "determinant_category": MUTATION_CAT},
        ]
    )

    acq_only = filter_detections_by_category(df, det_cls, (ACQUIRED_CAT,))
    assert list(acq_only["gene_symbol"]) == ["sul2"]

    mut_only = filter_detections_by_category(df, det_cls, (MUTATION_CAT,))
    assert list(mut_only["gene_symbol"]) == ["gyrA_S83L"]

    # Richness over all 2 isolates (S2 has 0 acquired genes)
    div = analyze_acquired_diversity(df, det_cls, all_isolate_ids=["S1", "S2"])
    assert div["summary"]["isolates_with_acquired_gene"] == 1
    assert div["summary"]["richness_stats"]["min"] == 0

    # Empty & sparse edge cases
    empty_div = analyze_acquired_diversity(pd.DataFrame(columns=df.columns), det_cls, all_isolate_ids=[])
    assert empty_div["summary"]["unique_acquired_genes"] == 0
    assert analyze_antimicrobial_classes(pd.DataFrame(), total_isolates=0).empty


def test_phase2_2_artifacts_consistency_and_sensitivity_reproducibility() -> None:
    p22_dir = Path("data/processed/ecoli_500_v2/analysis/phase2_2")
    for fname in (
        "acquired_gene_prevalence.tsv",
        "acquired_family_prevalence.tsv",
        "antimicrobial_class_summary.tsv",
        "network_summary.tsv",
        "network_A_acquired_edges.tsv",
        "network_A_acquired_nodes.tsv",
        "network_B_acquired_intrinsic_edges.tsv",
        "network_C_mutations_edges.tsv",
        "reference_version_sensitivity.tsv",
        "threshold_sensitivity.tsv",
        "robust_acquired_associations.tsv",
        "phase2_2_config.json",
        "figures/acquired_top20_prevalence.png",
        "figures/acquired_top20_prevalence.svg",
        "figures/acquired_class_distribution.png",
        "figures/acquired_class_distribution.svg",
        "figures/threshold_sensitivity.png",
        "figures/threshold_sensitivity.svg",
    ):
        assert (p22_dir / fname).is_file(), f"Missing Phase 2.2 artifact: {fname}"

    cfg = json.loads((p22_dir / "phase2_2_config.json").read_text(encoding="utf-8"))
    assert cfg["acquired_summary"]["unique_acquired_genes"] == 130
    assert cfg["acquired_summary"]["isolates_with_acquired_gene"] == 294

    # Verify exported network_summary matches live stratified network computation
    df, _ = load_ncbi_ecoli_cohort(
        detections_path="data/processed/ecoli_500_v2/amr_detections.tsv",
        isolates_path="data/processed/ecoli_500_v2/isolates.tsv",
    )
    mat = pd.read_csv("data/processed/ecoli_500_v2/isolate_gene_matrix.csv", index_col=0)
    det_cls = pd.read_csv("data/processed/ecoli_500_v2/analysis/determinant_classification.tsv", sep="\t")
    prev = compute_gene_prevalence(df, total_isolates=500)

    strat = build_stratified_networks(mat, det_cls, prev)
    saved_net_sum = pd.read_csv(p22_dir / "network_summary.tsv", sep="\t")
    pd.testing.assert_frame_equal(strat["summary_table"], saved_net_sum)

    # Verify version-matched subset count (n=4 isolates)
    ver_sens = analyze_reference_version_sensitivity(df, det_cls)
    vm_row = ver_sens[ver_sens["subset"].str.contains("Version-matched")].iloc[0]
    assert vm_row["isolates"] == 4

    # Verify threshold sensitivity reproducibility
    acq_cols = [c for c in mat.columns if c in set(det_cls.loc[det_cls["determinant_category"] == ACQUIRED_CAT, "gene_symbol"])]
    t1, _ = run_acquired_threshold_sensitivity(mat[acq_cols], prev)
    saved_t = pd.read_csv(p22_dir / "threshold_sensitivity.tsv", sep="\t")
    pd.testing.assert_frame_equal(t1, saved_t)
