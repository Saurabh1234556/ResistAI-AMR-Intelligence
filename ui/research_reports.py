"""Module 8: Exportable Research Reports view."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.reporting.exporter import (
    dataframe_to_csv_bytes,
    export_report_to_pdf_bytes,
    export_report_to_xlsx_bytes,
)
from src.reporting.report_generator import REPORT_TYPES, generate_report_bundle
from src.schema import Provenance
from src.validation import ValidationResult
from ui.theme import render_provenance_banner


def render_research_reports(
    df: pd.DataFrame | None,
    metadata: dict[str, Any],
    validation: ValidationResult | None = None,
) -> None:
    """Render the Exportable Research Reports page."""
    st.header("Exportable Research Reports")
    st.caption(
        "Generate reproducible, provenance-tagged scientific reports in PDF, "
        "Excel (XLSX), and CSV formats from the active dataset."
    )

    provenance = str(metadata.get("provenance", Provenance.PUBLISHED.value))
    render_provenance_banner(provenance)

    if df is None or df.empty:
        st.warning("No records are available in the selected dataset to generate a report.")
        return

    c1, c2 = st.columns([2, 1])
    with c1:
        report_type = st.selectbox("Select Report Type", options=list(REPORT_TYPES))
    with c2:
        dataset_id = str(metadata.get("dataset_id", "resistai_dataset"))
        safe_slug = report_type.lower().replace(" ", "_").replace("-", "_")

    filters: dict[str, Any] = {}
    network_params: dict[str, Any] = {}

    if report_type == "Gene Exploration Report":
        filters["search_gene"] = st.text_input(
            "Optional Gene Symbol Filter", placeholder="e.g., blaTEM, vanA"
        )
    elif report_type == "Gene Co-occurrence Network Report":
        n1, n2, n3 = st.columns(3)
        with n1:
            network_params["min_shared_samples"] = st.slider(
                "Minimum Shared Samples", 1, 10, 2
            )
        with n2:
            network_params["min_jaccard"] = st.slider(
                "Minimum Jaccard", 0.0, 1.0, 0.2, 0.05
            )
        with n3:
            network_params["run_fisher"] = st.checkbox(
                "Fisher's exact + BH FDR", value=True
            )

    with st.spinner("Assembling report bundle..."):
        bundle = generate_report_bundle(
            df,
            metadata,
            report_type,
            validation=validation,
            filters=filters,
            network_params=network_params,
        )

    if not bundle["eligible"]:
        st.warning(
            "This report type is not eligible for the currently selected dataset. "
            "See the limitations below."
        )

    # Preview Report Sections
    repro = bundle["reproducibility"]
    st.subheader("Report Preview & Reproducibility Metadata")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Records", repro["record_count"])
    m2.metric("Samples", repro["sample_count"])
    m3.metric("ResistAI Version", repro["resistai_version"])
    m4.metric("Random Seed", repro["random_seed"])

    with st.expander("Key Findings & Methodology", expanded=True):
        for bullet in bundle["summary_bullets"]:
            st.markdown(f"- {bullet}")
        if bundle["methodology"]:
            st.markdown("**Methodology:**")
            for m in bundle["methodology"]:
                st.markdown(f"- {m}")

    with st.expander("Limitations, Disclaimer & References", expanded=False):
        st.warning(bundle["disclaimer"])
        for lim in bundle["limitations"]:
            st.markdown(f"- {lim}")
        st.markdown("**References:**")
        for ref in bundle["references"]:
            st.markdown(f"- {ref}")

    for tbl_name, tbl_df in bundle["tables"].items():
        if tbl_name == "Normalized Records":
            continue
        if tbl_df is not None and not tbl_df.empty:
            with st.expander(f"Table: {tbl_name} ({len(tbl_df)} rows)", expanded=False):
                st.dataframe(tbl_df, use_container_width=True, hide_index=True)

    # Export Controls
    st.subheader("Download Report")
    d1, d2, d3 = st.columns(3)
    with d1:
        pdf_bytes = export_report_to_pdf_bytes(bundle)
        st.download_button(
            label="Download PDF Report (.pdf)",
            data=pdf_bytes,
            file_name=f"{dataset_id}_{safe_slug}.pdf",
            mime="application/pdf",
        )
    with d2:
        xlsx_bytes = export_report_to_xlsx_bytes(bundle)
        st.download_button(
            label="Download Excel Workbook (.xlsx)",
            data=xlsx_bytes,
            file_name=f"{dataset_id}_{safe_slug}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    with d3:
        csv_target = bundle["tables"].get("Normalized Records", df)
        st.download_button(
            label="Download Active Records (.csv)",
            data=dataframe_to_csv_bytes(csv_target),
            file_name=f"{dataset_id}_{safe_slug}.csv",
            mime="text/csv",
        )
