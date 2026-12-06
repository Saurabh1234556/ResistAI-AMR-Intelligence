"""Pytest suite for Stage 2 data loader, dataset catalog, and synthetic cohort."""

from pathlib import Path

import pandas as pd

from data.demo.generate_synthetic_cohort import generate_synthetic_cohort
from src.data_loader import (
    discover_datasets,
    discover_published_files,
    load_all_catalog_datasets,
    load_amrfinder_reference,
    load_dataset_by_id,
    load_dataset_catalog,
)
from src.schema import CANONICAL_COLUMNS, Provenance

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_catalog_discovers_all_published_and_demo_datasets() -> None:
    entries = load_dataset_catalog()
    ids = {e["dataset_id"] for e in entries}
    assert {
        "amrfinder_test_dna",
        "amrfinder_test_both",
        "amrfinder_test_prot",
        "amrfinder_test_disrupt",
        "amrfinder_test_dna_mut_all",
        "synthetic_amr_cohort",
    }.issubset(ids)

    published = discover_datasets(provenance_filter=Provenance.PUBLISHED)
    assert len(published) == 5

    demo = discover_datasets(provenance_filter=Provenance.SYNTHETIC)
    assert len(demo) == 1


def test_load_all_catalog_datasets_succeeds() -> None:
    results = load_all_catalog_datasets()
    expected_counts = {
        "amrfinder_test_dna": 24,
        "amrfinder_test_both": 25,
        "amrfinder_test_prot": 14,
        "amrfinder_test_disrupt": 8,
        "amrfinder_test_dna_mut_all": 70,
        "synthetic_amr_cohort": 52,
    }
    for ds_id, expected_rows in expected_counts.items():
        res = results[ds_id]
        assert res.import_status == "loaded", f"{ds_id} failed: {res.error_message}"
        assert res.dataframe is not None
        assert tuple(res.dataframe.columns) == CANONICAL_COLUMNS
        assert len(res.dataframe) == expected_rows
        assert res.validation is not None
        assert res.validation.is_valid
        assert res.metadata["num_records"] == expected_rows
        assert res.metadata["num_unique_genes"] > 0


def test_discover_and_load_published_files_individually() -> None:
    files = discover_published_files()
    assert len(files) == 5
    for path in files:
        res = load_amrfinder_reference(path)
        assert res.import_status == "loaded"
        assert res.dataframe is not None
        assert (res.dataframe["data_source_type"] == Provenance.PUBLISHED.value).all()
        assert res.metadata["tool_version"] == "4.2.7"
        assert res.metadata["source"] == "NCBI AMRFinderPlus"


def test_missing_dataset_returns_error_without_crashing() -> None:
    res = load_dataset_by_id("nonexistent_dataset_id")
    assert res.import_status == "error"
    assert res.dataframe is None
    assert res.error_message and "not found" in res.error_message.lower()

    missing_file_res = load_amrfinder_reference(PROJECT_ROOT / "data" / "published" / "missing.tsv")
    assert missing_file_res.import_status == "error"
    assert missing_file_res.dataframe is None
    assert missing_file_res.error_message and "not found" in missing_file_res.error_message.lower()


def test_synthetic_cohort_reproducibility_and_provenance() -> None:
    df_a = generate_synthetic_cohort(seed=42, n_samples=20)
    df_b = generate_synthetic_cohort(seed=42, n_samples=20)
    pd.testing.assert_frame_equal(df_a, df_b)

    assert df_a["sample_id"].nunique() == 20
    assert df_a["species"].nunique() == 5
    assert len(df_a) == 52
    assert (df_a["data_source_type"] == Provenance.SYNTHETIC.value).all()

    res = load_dataset_by_id("synthetic_amr_cohort")
    assert res.import_status == "loaded"
    assert res.dataframe is not None
    assert (res.dataframe["data_source_type"] == Provenance.SYNTHETIC.value).all()
    assert res.dataframe["sample_id"].nunique() == 20
