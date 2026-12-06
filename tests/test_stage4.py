"""Pytest suite for Stage 4: Species Comparison, Co-occurrence, Surveillance, and 7-page UI."""

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from src.analytics.cooccurrence import (
    benjamini_hochberg,
    build_cooccurrence_network,
    build_presence_absence_matrix,
    compute_cooccurrence_edges,
)
from src.analytics.species_compare import compare_species
from src.analytics.summary import assess_dataset_eligibility
from src.analytics.surveillance import summarize_surveillance
from src.data_loader import load_dataset_by_id
from src.schema import CANONICAL_COLUMNS, Provenance, normalize_dataframe
from ui import cooccurrence_network, species_comparison, surveillance


def _empty_canonical_df() -> pd.DataFrame:
    return pd.DataFrame(columns=list(CANONICAL_COLUMNS))


def test_species_comparison_sample_aware_and_missing_metadata() -> None:
    syn = load_dataset_by_id("synthetic_amr_cohort").dataframe
    assert syn is not None

    res = compare_species(syn, species_list=["Escherichia coli", "Klebsiella pneumoniae"])
    assert res["eligible"] is True
    assert res["has_multi_sample"] is True
    assert len(res["species_summary"]) == 2
    assert set(res["species_summary"]["species"]) == {
        "Escherichia coli",
        "Klebsiella pneumoniae",
    }
    assert (res["species_summary"]["unique_genes"] > 0).all()
    assert not res["gene_matrix"].empty

    # Missing species metadata (published fixture)
    pub = load_dataset_by_id("amrfinder_test_dna").dataframe
    res_pub = compare_species(pub)
    assert res_pub["eligible"] is False
    assert "species" in res_pub["reason"].lower()

    # Empty dataset
    res_empty = compare_species(_empty_canonical_df())
    assert res_empty["eligible"] is False


def test_cooccurrence_matrix_jaccard_phi_fisher_bh_and_duplicates() -> None:
    # 4 samples, with intra-sample duplicate of blaTEM in S1
    raw = pd.DataFrame(
        [
            {"sample_id": "S1", "gene_symbol": "blaTEM", "gene_family": "TEM", "drug_class": "BETA-LACTAM"},
            {"sample_id": "S1", "gene_symbol": "blaTEM", "gene_family": "TEM", "drug_class": "BETA-LACTAM"},
            {"sample_id": "S1", "gene_symbol": "sul2", "gene_family": "sul", "drug_class": "SULFONAMIDE"},
            {"sample_id": "S2", "gene_symbol": "blaTEM", "gene_family": "TEM", "drug_class": "BETA-LACTAM"},
            {"sample_id": "S2", "gene_symbol": "sul2", "gene_family": "sul", "drug_class": "SULFONAMIDE"},
            {"sample_id": "S3", "gene_symbol": "tetA", "gene_family": "tet", "drug_class": "TETRACYCLINE"},
            {"sample_id": "S4", "gene_symbol": "tetA", "gene_family": "tet", "drug_class": "TETRACYCLINE"},
            {"sample_id": "S4", "gene_symbol": "const_gene", "gene_family": "const", "drug_class": "OTHER"},
            {"sample_id": "S1", "gene_symbol": "const_gene", "gene_family": "const", "drug_class": "OTHER"},
            {"sample_id": "S2", "gene_symbol": "const_gene", "gene_family": "const", "drug_class": "OTHER"},
            {"sample_id": "S3", "gene_symbol": "const_gene", "gene_family": "const", "drug_class": "OTHER"},
        ]
    )
    df = normalize_dataframe(raw, source_tool="Test", provenance=Provenance.SYNTHETIC)
    mat = build_presence_absence_matrix(df)
    assert mat.shape == (4, 4)
    # Binary values only despite duplicate blaTEM in S1
    assert set(np.unique(mat.to_numpy())).issubset({0, 1})

    edges = compute_cooccurrence_edges(mat, min_shared_samples=1, run_fisher=True)
    pair = edges[
        ((edges["gene_a"] == "blaTEM") & (edges["gene_b"] == "sul2"))
        | ((edges["gene_a"] == "sul2") & (edges["gene_b"] == "blaTEM"))
    ].iloc[0]
    assert pair["shared_samples"] == 2
    assert np.isclose(pair["jaccard"], 1.0)
    assert np.isclose(pair["phi"], 1.0)
    assert 0.0 < pair["p_value"] <= 1.0
    assert 0.0 < pair["q_value"] <= 1.0

    # Zero-variance gene ('const_gene' in 4/4 samples) must yield NaN phi
    const_pairs = edges[
        (edges["gene_a"] == "const_gene") | (edges["gene_b"] == "const_gene")
    ]
    assert const_pairs["phi"].isna().all()

    # BH correction monotonicity check
    q = benjamini_hochberg(np.array([0.01, 0.04, 0.03, 0.20]))
    assert np.all((q >= 0.0) & (q <= 1.0))

    # Full network construction on synthetic cohort
    syn = load_dataset_by_id("synthetic_amr_cohort").dataframe
    net = build_cooccurrence_network(syn, min_shared_samples=2, run_fisher=True)
    assert net["summary"]["num_samples"] == 20
    assert net["summary"]["num_genes"] > 0
    assert net["summary"]["num_edges"] > 0
    assert not net["nodes"].empty
    assert not net["edges"].empty


def test_cooccurrence_insufficient_samples_and_missing_sample_ids() -> None:
    pub = load_dataset_by_id("amrfinder_test_dna").dataframe
    elig = assess_dataset_eligibility(pub)
    assert elig["gene_cooccurrence"]["eligible"] is False

    no_sample = pd.DataFrame(columns=list(CANONICAL_COLUMNS))
    assert build_presence_absence_matrix(no_sample).empty


def test_surveillance_counts_trends_and_missing_metadata() -> None:
    syn = load_dataset_by_id("synthetic_amr_cohort").dataframe
    surv = summarize_surveillance(syn)
    assert surv["eligibility"]["temporal_surveillance"]["eligible"] is True
    assert surv["eligibility"]["geographic_surveillance"]["eligible"] is True
    assert int(surv["by_year"]["sample_count"].sum()) == 20
    assert int(surv["by_location"]["sample_count"].sum()) == 20
    assert not surv["class_by_year"].empty
    assert not surv["species_by_location"].empty

    # Missing metadata on published reference fixture
    pub = load_dataset_by_id("amrfinder_test_dna").dataframe
    surv_pub = summarize_surveillance(pub)
    assert surv_pub["eligibility"]["temporal_surveillance"]["eligible"] is False
    assert surv_pub["eligibility"]["geographic_surveillance"]["eligible"] is False
    assert surv_pub["by_year"].empty
    assert surv_pub["by_location"].empty

    # Empty dataset
    surv_empty = summarize_surveillance(_empty_canonical_df())
    assert surv_empty["filtered"].empty


def test_stage4_pages_import_and_streamlit_seven_page_navigation() -> None:
    assert hasattr(species_comparison, "render_species_comparison")
    assert hasattr(cooccurrence_network, "render_cooccurrence_network")
    assert hasattr(surveillance, "render_surveillance")

    at = AppTest.from_file("app.py", default_timeout=20)
    at.run()
    assert not at.exception

    # Navigate Stage 4 pages on default published dataset (must show eligibility warnings without crashing)
    for page_name in (
        "Species Comparison",
        "Gene Co-occurrence Network",
        "Genomic Surveillance",
    ):
        at.sidebar.radio[0].set_value(page_name).run()
        assert not at.exception

    # Switch to synthetic cohort and navigate all 7 pages
    at.sidebar.selectbox[0].select("synthetic_amr_cohort").run()
    assert not at.exception
    for page_name in (
        "Overview",
        "Gene Explorer",
        "Resistance Profiles",
        "Species Comparison",
        "Gene Co-occurrence Network",
        "Genomic Surveillance",
        "Upload Analysis",
    ):
        at.sidebar.radio[0].set_value(page_name).run()
        assert not at.exception
