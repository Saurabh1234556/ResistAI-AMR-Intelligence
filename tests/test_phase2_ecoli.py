"""Pytest suite for Phase 2: E. coli diversity, core/accessory, co-occurrence, sensitivity, and UI."""

import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.analytics.gene_diversity import (
    classify_amr_determinants,
    classify_core_accessory,
    compute_diversity_summary,
    compute_gene_prevalence,
    compute_isolate_gene_richness,
    compute_matrix_cooccurrence,
    run_sensitivity_analyses,
)
from src.analytics.cooccurrence import compute_cooccurrence_edges
from src.data_loader import load_dataset_by_id, load_ncbi_ecoli_cohort
from src.schema import Provenance


def test_real_ecoli_v2_loading_joins_and_annotation_provenance() -> None:
    res = load_dataset_by_id("ecoli_500_v2")
    assert res.import_status == "loaded"
    assert res.dataframe is not None
    df = res.dataframe
    assert len(df) == 4437
    assert df["sample_id"].nunique() == 500
    assert (df["data_source_type"] == Provenance.NCBI_SURVEILLANCE.value).all()
    assert "annotation_provenance" in df.columns
    assert df["annotation_provenance"].str.contains("Version-matched").any()
    assert df["annotation_provenance"].str.contains("Cross-version mapped").any()


def test_prevalence_denominator_duplicates_and_richness() -> None:
    # 2 isolates, S1 has duplicate blaEC -> prevalence must be 100% (2/2), not 150%
    df = pd.DataFrame(
        [
            {"sample_id": "S1", "gene_symbol": "blaEC", "gene_family": "blaEC", "drug_class": "BETA-LACTAM"},
            {"sample_id": "S1", "gene_symbol": "blaEC", "gene_family": "blaEC", "drug_class": "BETA-LACTAM"},
            {"sample_id": "S1", "gene_symbol": "sul2", "gene_family": "sul2", "drug_class": "SULFONAMIDE"},
            {"sample_id": "S2", "gene_symbol": "blaEC", "gene_family": "blaEC", "drug_class": "BETA-LACTAM"},
        ]
    )
    prev = compute_gene_prevalence(df)
    bla_row = prev[prev["gene_symbol"] == "blaEC"].iloc[0]
    assert bla_row["isolate_count"] == 2
    assert bla_row["detection_count"] == 3
    assert bla_row["prevalence_pct"] == 100.0

    rich = compute_isolate_gene_richness(df)
    s1_rich = rich[rich["sample_id"] == "S1"].iloc[0]
    assert s1_rich["gene_richness"] == 2
    assert s1_rich["detection_count"] == 3


def test_core_accessory_thresholds_and_empty_handling() -> None:
    prev = pd.DataFrame(
        [
            {"gene_symbol": "g_core", "prevalence_pct": 96.0},
            {"gene_symbol": "g_inter", "prevalence_pct": 25.0},
            {"gene_symbol": "g_rare", "prevalence_pct": 2.0},
        ]
    )
    classified = classify_core_accessory(prev, core_threshold=95.0, intermediate_threshold=10.0)
    cats = dict(zip(classified["gene_symbol"], classified["gene_category"]))
    assert cats == {
        "g_core": "Core",
        "g_inter": "Intermediate",
        "g_rare": "Rare/Accessory",
    }

    with pytest.raises(ValueError):
        classify_core_accessory(prev, core_threshold=10.0, intermediate_threshold=20.0)

    assert compute_gene_prevalence(pd.DataFrame()).empty
    assert compute_diversity_summary(pd.DataFrame())["unique_genes"] == 0


def test_ecoli_v2_analysis_artifacts_and_sensitivity() -> None:
    analysis_dir = Path("data/processed/ecoli_500_v2/analysis")
    for fname in (
        "gene_prevalence.tsv",
        "gene_diversity_summary.json",
        "core_accessory_genes.tsv",
        "cooccurrence_edges.tsv",
        "network_nodes.tsv",
        "network_edges.tsv",
        "analysis_config.json",
    ):
        assert (analysis_dir / fname).is_file(), f"Missing analysis artifact: {fname}"

    cfg = json.loads((analysis_dir / "analysis_config.json").read_text(encoding="utf-8"))
    assert cfg["sample_count"] == 500
    assert cfg["random_seed"] == 42

    df, _ = load_ncbi_ecoli_cohort(
        detections_path="data/processed/ecoli_500_v2/amr_detections.tsv",
        isolates_path="data/processed/ecoli_500_v2/isolates.tsv",
    )
    mat = pd.read_csv("data/processed/ecoli_500_v2/isolate_gene_matrix.csv", index_col=0)
    sens = run_sensitivity_analyses(df, mat)
    assert list(sens["prevalence_cutoffs"]["min_prevalence_pct"]) == [1.0, 5.0, 10.0]
    assert len(sens["refgene_db_versions"]) == 4

    net = compute_matrix_cooccurrence(mat, min_prevalence_pct=5.0, min_shared_isolates=5, run_fisher=True)
    assert net["summary"]["num_nodes"] == 37
    assert net["summary"]["num_edges"] == 319
    assert net["testing_stats"]["total_hypotheses_tested"] == 666


def test_audit_determinant_classification_and_complete_family_bh() -> None:
    df = pd.DataFrame(
        [
            {"sample_id": "S1", "gene_symbol": "acrF", "gene_family": "acrF", "element_type": "AMR", "element_subtype": "AMR", "drug_class": "EFFLUX", "detection_method": "COMPLETE"},
            {"sample_id": "S1", "gene_symbol": "sul2", "gene_family": "sul2", "element_type": "AMR", "element_subtype": "AMR", "drug_class": "SULFONAMIDE", "detection_method": "COMPLETE"},
            {"sample_id": "S1", "gene_symbol": "gyrA_S83L", "gene_family": "gyrA", "element_type": "AMR", "element_subtype": "POINT", "drug_class": "QUINOLONE", "detection_method": "POINT"},
            {"sample_id": "S1", "gene_symbol": "ant(3'')", "gene_family": pd.NA, "element_type": "AMR", "element_subtype": "AMR", "drug_class": pd.NA, "detection_method": "HMM"},
        ]
    )
    cat_df = pd.DataFrame(
        [
            {"allele": "", "gene_family": "acrF", "hierarchy_node": "acrF", "type": "AMR", "scope": "plus", "subtype": "AMR"},
            {"allele": "", "gene_family": "sul2", "hierarchy_node": "sul2", "type": "AMR", "scope": "core", "subtype": "AMR"},
            {"allele": "", "gene_family": "gyrA", "hierarchy_node": "gyrA", "type": "AMR", "scope": "core", "subtype": "POINT"},
        ]
    )
    cls_df = classify_amr_determinants(df, cat_df)
    cats = dict(zip(cls_df["gene_symbol"], cls_df["determinant_category"]))
    assert cats["acrF"] == "Intrinsic resistance-associated gene"
    assert cats["sul2"] == "Acquired antimicrobial resistance gene"
    assert cats["gyrA_S83L"] == "Point mutation or resistance-associated allele"
    assert cats["ant(3'')"] == "Unclassified"

    # Identical profiles -> Jaccard=1.0, phi=1.0; BH tested across all k*(k-1)/2 pairs
    mat = pd.DataFrame(
        {
            "g1": [1, 1, 0, 0, 0, 0],
            "g2": [1, 1, 0, 0, 0, 0],
            "g3": [0, 0, 1, 0, 0, 0],
        },
        index=["S1", "S2", "S3", "S4", "S5", "S6"],
    )
    edges = compute_cooccurrence_edges(mat, min_shared_samples=2, run_fisher=True)
    assert edges.attrs["testing_stats"]["total_hypotheses_tested"] == 3
    assert len(edges) == 1
    assert edges.loc[0, "jaccard"] == 1.0
    assert edges.loc[0, "phi"] == 1.0


def test_streamlit_ecoli_v2_and_real_world_page() -> None:
    at = AppTest.from_file("app.py", default_timeout=25)
    at.run()
    assert not at.exception

    at.sidebar.selectbox[0].select("ecoli_500_v2").run()
    assert not at.exception

    for page_name in (
        "Overview",
        "Gene Explorer",
        "Resistance Profiles",
        "Gene Co-occurrence Network",
        "Genomic Surveillance",
        "Real-world E. coli Analysis",
        "Research Reports",
    ):
        at.sidebar.radio[0].set_value(page_name).run()
        assert not at.exception
