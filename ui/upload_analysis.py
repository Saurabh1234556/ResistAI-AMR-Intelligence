"""Module 7: User Data Upload and Analysis view."""

from __future__ import annotations

import io

import pandas as pd
import streamlit as st

from src.analytics.summary import compute_overview_metrics
from src.parsers.detector import detect_format, load_amr_file
from src.reporting.exporter import dataframe_to_csv_bytes
from src.schema import ParserError, Provenance
from src.validation import validate_amr_dataframe
from ui.theme import render_provenance_banner


def _preview_raw_upload(raw_bytes: bytes, filename: str, fmt: str) -> pd.DataFrame | None:
    """Safely preview the raw uploaded file without executing any code."""
    try:
        if fmt == "rgi_json":
            return None
        sep = "\t" if fmt in {"amrfinder_tsv", "rgi_tsv"} or filename.lower().endswith((".tsv", ".txt")) else ","
        return pd.read_csv(io.BytesIO(raw_bytes), sep=sep, nrows=50, dtype=str)
    except Exception:
        return None


def render_upload_analysis() -> None:
    """Render the Upload Analysis page for user-provided AMR files."""
    st.header("Upload Analysis")
    st.caption(
        "Upload precomputed AMRFinderPlus TSV, CARD RGI TSV/JSON, or generic CSV/TSV "
        "files for format detection, validation, and normalized exploration."
    )

    render_provenance_banner(Provenance.UPLOADED.value)

    uploaded_file = st.file_uploader(
        "Choose an AMR output file",
        type=["tsv", "txt", "csv", "json"],
        help="Files are processed in memory for your current session and are not saved permanently.",
    )

    if uploaded_file is not None:
        raw_bytes = uploaded_file.getvalue()
        filename = uploaded_file.name

        if not raw_bytes.strip():
            st.error("The uploaded file is empty. Please select a non-empty AMR output file.")
            return

        try:
            detected_fmt = detect_format(io.BytesIO(raw_bytes), filename=filename)
        except ParserError as exc:
            st.error(f"Format detection failed: {exc}")
            return

        st.success(f"Detected format: `{detected_fmt}` (`{filename}`)")

        with st.expander("Preview Original Uploaded Data (first 50 rows)", expanded=False):
            raw_preview = _preview_raw_upload(raw_bytes, filename, detected_fmt)
            if raw_preview is not None:
                st.dataframe(raw_preview, use_container_width=True, hide_index=True)
            else:
                st.caption("Raw tabular preview is omitted for nested RGI JSON files.")

        try:
            norm_df = load_amr_file(
                io.BytesIO(raw_bytes),
                provenance=Provenance.UPLOADED,
                filename=filename,
            )
            validation = validate_amr_dataframe(
                norm_df, expected_provenance=Provenance.UPLOADED
            )
        except ParserError as exc:
            st.error(f"Could not parse `{filename}`: {exc}")
            return
        except Exception as exc:
            st.error(f"Unexpected error while processing `{filename}`: {exc}")
            return

        st.session_state["uploaded_dataset"] = {
            "dataframe": norm_df,
            "validation": validation,
            "metadata": {
                "dataset_id": f"upload_{filename}",
                "dataset_name": f"Uploaded: {filename}",
                "source": f"User Upload ({norm_df['source_tool'].iloc[0] if not norm_df.empty else detected_fmt})",
                "provenance": Provenance.UPLOADED.value,
                "description": f"Session-uploaded file '{filename}' parsed as {detected_fmt}.",
                "limitations": "User-provided data; results depend on upstream tool settings and file completeness.",
                "populated_canonical_columns": [
                    c for c in norm_df.columns if norm_df[c].notna().any()
                ],
            },
        }
        st.info(
            "Uploaded dataset is active in this session. You can also select "
            "'Uploaded Dataset (Session)' in the sidebar to explore it across all pages."
        )

    active_upload = st.session_state.get("uploaded_dataset")
    if not active_upload:
        st.caption("No uploaded dataset in the current session yet.")
        return

    norm_df = active_upload["dataframe"]
    validation = active_upload["validation"]
    meta = active_upload["metadata"]

    # Validation summary
    st.subheader("Validation Report")
    if validation.is_valid:
        st.success(f"Validation passed for {validation.total_records} record(s).")
    else:
        st.error("Validation reported errors in the uploaded dataset:")
    for err in validation.errors:
        st.error(f"[{err.code}] {err.message}")
    for warn in validation.warnings:
        st.warning(f"[{warn.code}] {warn.message}")

    # Summary metrics
    metrics = compute_overview_metrics(norm_df)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Normalized Records", metrics["total_records"])
    m2.metric("Unique Genes", metrics["unique_genes"])
    m3.metric("Unique Contigs", metrics["unique_contigs"])
    m4.metric(
        "Unique Drug Classes",
        metrics["unique_drug_classes"] if metrics["unique_drug_classes"] is not None else "N/A",
    )

    st.subheader("Normalized Records")
    st.dataframe(norm_df, use_container_width=True, hide_index=True)

    st.download_button(
        label="Download Normalized Dataset (CSV)",
        data=dataframe_to_csv_bytes(norm_df),
        file_name=f"{meta.get('dataset_id', 'uploaded_amr')}_normalized.csv",
        mime="text/csv",
    )
