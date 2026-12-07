"""Pytest suite for Stage 3 analytics, exports, and Streamlit UI pages."""

import io

import pandas as pd
from streamlit.testing.v1 import AppTest

import app as resistai_app
from src.analytics.resistance_profile import summarize_resistance_profiles
from src.analytics.summary import compute_overview_metrics, filter_amr_records, top_counts
from src.data_loader import discover_datasets, load_dataset_by_id
from src.parsers.detector import detect_format, load_amr_file
from src.reporting.exporter import (
    dataframe_to_csv_bytes,
    resistance_profile_summary_to_csv_bytes,
)
from src.schema import CANONICAL_COLUMNS, ParserError, Provenance
from ui import gene_explorer, overview, resistance_profiles, theme, upload_analysis


def test_all_navigation_pages_import_cleanly() -> None:
    assert hasattr(resistai_app, "main")
    assert hasattr(overview, "render_overview")
    assert hasattr(gene_explorer, "render_gene_explorer")
    assert hasattr(resistance_profiles, "render_resistance_profiles")
    assert hasattr(upload_analysis, "render_upload_analysis")
    assert hasattr(theme, "render_provenance_banner")


def test_overview_metrics_and_empty_dataset_handling() -> None:
    empty_df = pd.DataFrame(columns=list(CANONICAL_COLUMNS))
    empty_metrics = compute_overview_metrics(empty_df)
    assert empty_metrics["total_records"] == 0
    assert empty_metrics["unique_genes"] == 0
    assert empty_metrics["unique_drug_classes"] is None
    assert top_counts(empty_df, "gene_symbol").empty

    syn_res = load_dataset_by_id("synthetic_amr_cohort")
    assert syn_res.dataframe is not None
    syn_metrics = compute_overview_metrics(syn_res.dataframe)
    assert syn_metrics["total_records"] == 52
    assert syn_metrics["unique_samples"] == 20
    assert syn_metrics["has_multi_sample"] is True
    assert syn_metrics["provenance_values"] == [Provenance.SYNTHETIC.value]


def test_gene_filtering_and_resistance_profile_summaries() -> None:
    res = load_dataset_by_id("amrfinder_test_dna")
    assert res.dataframe is not None
    df = res.dataframe

    filtered = filter_amr_records(df, search_gene="blaTEM")
    assert not filtered.empty
    assert filtered["gene_symbol"].str.contains("blaTEM", case=False).all()
    assert (filtered["data_source_type"] == Provenance.PUBLISHED.value).all()

    profile = summarize_resistance_profiles(df, drug_classes=["BETA-LACTAM"])
    assert not profile["filtered"].empty
    assert (profile["filtered"]["drug_class"] == "BETA-LACTAM").all()
    assert not profile["by_drug_class"].empty
    assert not profile["gene_class_matrix"].empty


def test_csv_exports() -> None:
    res = load_dataset_by_id("synthetic_amr_cohort")
    assert res.dataframe is not None
    csv_bytes = dataframe_to_csv_bytes(res.dataframe)
    assert b"gene_symbol" in csv_bytes
    assert b"Synthetic Demonstration" in csv_bytes

    summary = summarize_resistance_profiles(res.dataframe)
    summary_bytes = resistance_profile_summary_to_csv_bytes(summary)
    assert b"category_type,category_value,detection_count" in summary_bytes
    assert b"Drug Class" in summary_bytes


def test_upload_parser_selection_and_invalid_upload_errors() -> None:
    csv_buf = io.BytesIO(b"gene_symbol,drug_class\nmcr-1,COLISTIN\n")
    assert detect_format(csv_buf, filename="up.csv") == "generic_table"
    df = load_amr_file(csv_buf, provenance=Provenance.UPLOADED, filename="up.csv")
    assert df.loc[0, "data_source_type"] == Provenance.UPLOADED.value

    try:
        load_amr_file(io.BytesIO(b"col_x,col_y\n1,2\n"), filename="bad.csv")
        assert False, "Expected ParserError for missing gene_symbol"
    except ParserError as exc:
        assert "gene_symbol" in str(exc)


def test_streamlit_app_smoke_all_pages_and_datasets() -> None:
    at = AppTest.from_file("app.py", default_timeout=15)
    at.run()
    assert not at.exception

    # Verify all catalog datasets are selectable
    entries = discover_datasets()
    assert len(entries) >= 7
    assert "ecoli_500_v2" in {e["dataset_id"] for e in entries}
    at.sidebar.selectbox[0].select("synthetic_amr_cohort").run()
    assert not at.exception

    # Switch across all four navigation pages
    for page_name in ("Gene Explorer", "Resistance Profiles", "Upload Analysis", "Overview"):
        at.sidebar.radio[0].set_value(page_name).run()
        assert not at.exception
