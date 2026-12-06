"""Pytest suite for Stage 5: Research Reports, PDF/XLSX/CSV exports, and 8-page UI."""

import io

import openpyxl
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.data_loader import load_dataset_by_id
from src.reporting.exporter import (
    dataframe_to_csv_bytes,
    export_report_to_pdf_bytes,
    export_report_to_xlsx_bytes,
)
from src.reporting.report_generator import (
    REPORT_TYPES,
    RESISTAI_VERSION,
    generate_report_bundle,
)
from src.schema import CANONICAL_COLUMNS, Provenance


def test_generate_all_report_types_and_export_pdf_xlsx() -> None:
    syn_res = load_dataset_by_id("synthetic_amr_cohort")
    assert syn_res.dataframe is not None

    for rtype in REPORT_TYPES:
        bundle = generate_report_bundle(
            syn_res.dataframe,
            syn_res.metadata,
            rtype,
            validation=syn_res.validation,
        )
        assert bundle["eligible"] is True
        repro = bundle["reproducibility"]
        assert repro["resistai_version"] == RESISTAI_VERSION
        assert repro["provenance"] == Provenance.SYNTHETIC.value
        assert repro["random_seed"] == "42"
        assert repro["record_count"] == 52

        pdf_bytes = export_report_to_pdf_bytes(bundle)
        assert pdf_bytes.startswith(b"%PDF-")
        assert len(pdf_bytes) > 2000

        xlsx_bytes = export_report_to_xlsx_bytes(bundle)
        wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
        assert "Dataset Summary" in wb.sheetnames
        assert "Metadata" in wb.sheetnames
        summary_values = [
            row[1] for row in wb["Dataset Summary"].iter_rows(values_only=True)
        ]
        assert Provenance.SYNTHETIC.value in summary_values


def test_published_reference_report_handles_missing_metadata() -> None:
    pub_res = load_dataset_by_id("amrfinder_test_dna")
    assert pub_res.dataframe is not None

    bundle = generate_report_bundle(
        pub_res.dataframe,
        pub_res.metadata,
        "Species Comparison Report",
        validation=pub_res.validation,
    )
    assert bundle["eligible"] is False
    assert any("species" in lim.lower() for lim in bundle["limitations"])

    pdf_bytes = export_report_to_pdf_bytes(bundle)
    assert pdf_bytes.startswith(b"%PDF-")

    xlsx_bytes = export_report_to_xlsx_bytes(bundle)
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    assert "Dataset Summary" in wb.sheetnames
    assert "Species Comparison" not in wb.sheetnames


def test_empty_dataset_and_invalid_export_inputs() -> None:
    empty_df = pd.DataFrame(columns=list(CANONICAL_COLUMNS))
    bundle = generate_report_bundle(
        empty_df,
        {"dataset_id": "empty_test", "provenance": Provenance.UPLOADED.value},
        "Dataset Summary Report",
    )
    assert bundle["is_empty"] is True
    pdf_bytes = export_report_to_pdf_bytes(bundle)
    assert pdf_bytes.startswith(b"%PDF-")

    with pytest.raises(ValueError):
        generate_report_bundle(empty_df, {}, "Nonexistent Report")

    with pytest.raises(ValueError):
        export_report_to_pdf_bytes({})

    with pytest.raises(ValueError):
        export_report_to_xlsx_bytes({})


def test_csv_export_preserves_provenance_without_index() -> None:
    pub_res = load_dataset_by_id("amrfinder_test_dna")
    assert pub_res.dataframe is not None
    csv_text = dataframe_to_csv_bytes(pub_res.dataframe).decode("utf-8")
    header = csv_text.splitlines()[0]
    assert header.startswith("sample_id,")
    assert "Published Reference" in csv_text


def test_streamlit_eight_page_navigation_including_research_reports() -> None:
    at = AppTest.from_file("app.py", default_timeout=20)
    at.run()
    assert not at.exception

    at.sidebar.selectbox[0].select("synthetic_amr_cohort").run()
    assert not at.exception

    at.sidebar.radio[0].set_value("Research Reports").run()
    assert not at.exception
