"""Pytest suite for Phase 2.3: Population structure, metadata bias, and stratified robustness."""

import json
from pathlib import Path

import pandas as pd

from src.analytics.population_structure import (
    assign_time_bin,
    audit_isolate_metadata,
    evaluate_stratified_associations,
    normalize_isolation_source,
    run_phase2_3_pipeline,
    wilson_ci,
)


def test_isolation_source_and_time_bin_normalization() -> None:
    assert normalize_isolation_source("human") == "Human / Clinical Specimen"
    assert normalize_isolation_source("urine") == "Human / Clinical Specimen"
    assert normalize_isolation_source("not provided") == "Missing / Not Provided"
    assert normalize_isolation_source("NA") == "Missing / Not Provided"
    assert normalize_isolation_source("feces") == "Ambiguous / Other"
    assert normalize_isolation_source("water") == "Environmental / Water"
    assert normalize_isolation_source("cattle manure") == "Animal / Livestock"

    assert assign_time_bin(1999) == "1980-2015"
    assert assign_time_bin(2017) == "2016-2018"
    assert assign_time_bin(2020) == "2019-2021"
    assert assign_time_bin(2024) == "2022-2026"
    assert assign_time_bin(pd.NA) == "Missing"


def test_wilson_ci_and_metadata_audit_denominators() -> None:
    lo, hi = wilson_ci(50, 100)
    assert 39.0 < lo < 42.0
    assert 58.0 < hi < 61.0
    assert wilson_ci(0, 0) == (0.0, 0.0)

    iso_df = pd.DataFrame(
        [
            {"sample_id": "S1", "collection_year": "2020", "country": "USA", "location": "USA", "isolation_source": "human", "assembly_accession": "GCA_1.1", "biosample_accession": "SAMN1", "amrfinderplus_version": "4.2.7", "refgene_db_version": "2026-03-24.1"},
            {"sample_id": "S2", "collection_year": "NA", "country": "NA", "location": "NA", "isolation_source": "NA", "assembly_accession": "NA", "biosample_accession": "SAMN2", "amrfinderplus_version": "4.2.7", "refgene_db_version": "2026-03-24.1"},
        ]
    )
    audit = audit_isolate_metadata(iso_df)
    assert audit["total_isolates"] == 2
    comp = dict(zip(audit["field_completeness"]["field"], audit["field_completeness"]["missing_count"]))
    assert comp["collection_year"] == 1
    assert comp["biosample_accession"] == 0


def test_small_strata_excluded_from_stratified_associations() -> None:
    iso = pd.DataFrame(
        [{"sample_id": f"S{i}", "country": "TinyCountry"} for i in range(10)]
    )
    mat = pd.DataFrame(
        {"mph(A)": [1] * 5 + [0] * 5, "mrx(A)": [1] * 5 + [0] * 5},
        index=[f"S{i}" for i in range(10)],
    )
    res = evaluate_stratified_associations(iso, mat, strata_col="country", min_stratum_size=50)
    assert res.empty


def test_phase2_3_artifacts_and_cohort_immutability() -> None:
    p23_dir = Path("data/processed/ecoli_500_v2/analysis/phase2_3")
    for fname in (
        "metadata_completeness.tsv",
        "missingness_patterns.tsv",
        "geographic_summary.tsv",
        "geographic_gene_prevalence.tsv",
        "temporal_summary.tsv",
        "temporal_gene_prevalence.tsv",
        "isolation_source_summary.tsv",
        "isolation_source_mapping.tsv",
        "stratified_associations.tsv",
        "metadata_audit.json",
        "figures/geographic_isolate_distribution.png",
        "figures/geographic_isolate_distribution.svg",
        "figures/temporal_bin_distribution.png",
        "figures/temporal_bin_distribution.svg",
        "figures/isolation_source_distribution.png",
        "figures/isolation_source_distribution.svg",
    ):
        assert (p23_dir / fname).is_file(), f"Missing Phase 2.3 artifact: {fname}"

    audit_json = json.loads((p23_dir / "metadata_audit.json").read_text(encoding="utf-8"))
    assert audit_json["total_isolates"] == 500
    assert audit_json["random_seed"] == 42

    # Verify original cohort remains exactly 500 isolates
    iso = pd.read_csv("data/processed/ecoli_500_v2/isolates.tsv", sep="\t")
    assert len(iso) == 500

    # Reproducibility check on geographic summary
    res = run_phase2_3_pipeline()
    saved_geo = pd.read_csv(p23_dir / "geographic_summary.tsv", sep="\t")
    pd.testing.assert_frame_equal(res["geographic_summary"], saved_geo)

    # Complete-family BH correction within strata & identical-profile audit
    sa = res["stratified_associations"]
    assert "bh_q_value" in sa.columns
    assert "stratum_tested_pairs" in sa.columns
    assert (sa["stratum_tested_pairs"] >= 4).all()
    assert (sa["bh_q_value"] >= sa["fisher_p_value"]).all()

    # Empty strata returns empty DataFrame cleanly
    assert evaluate_stratified_associations(pd.DataFrame(columns=["sample_id", "country"]), pd.DataFrame(), strata_col="country").empty

    # Identical profiles in synthetic stratum produce Jaccard=1.0, phi=1.0, valid bh_q_value
    iso_syn = pd.DataFrame([{"sample_id": f"S{i}", "country": "TestLand"} for i in range(60)])
    mat_syn = pd.DataFrame(
        {
            "mph(A)": [1] * 15 + [0] * 45,
            "mrx(A)": [1] * 15 + [0] * 45,
            "other1": [0] * 40 + [1] * 20,
        },
        index=[f"S{i}" for i in range(60)],
    )
    syn_sa = evaluate_stratified_associations(
        iso_syn, mat_syn, strata_col="country", min_stratum_size=50, pairs=[("mph(A)", "mrx(A)")]
    )
    assert len(syn_sa) == 1
    assert syn_sa.loc[0, "stratum_tested_pairs"] == 3
    assert syn_sa.loc[0, "jaccard"] == 1.0
    assert syn_sa.loc[0, "phi"] == 1.0
    assert syn_sa.loc[0, "bh_q_value"] <= 0.05
