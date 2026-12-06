"""Module 1: Overview Dashboard view."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.analytics.summary import compute_overview_metrics, top_counts
from src.reporting.exporter import dataframe_to_csv_bytes
from src.schema import Provenance
from src.validation import ValidationResult
from src.visualization.charts import (
    build_donut_chart,
    build_horizontal_bar_chart,
    build_identity_coverage_histogram,
)
from ui.theme import render_provenance_banner


def render_overview(
    df: pd.DataFrame | None,
    metadata: dict[str, Any],
    validation: ValidationResult | None = None,
) -> None:
    """Render the ResistAI Overview Dashboard."""
    st.header("Overview Dashboard")
    st.caption(
        "Descriptive summary of antimicrobial resistance gene detections, "
        "sequence quality metrics, and dataset provenance."
    )

    provenance = str(metadata.get("provenance", Provenance.PUBLISHED.value))
    render_provenance_banner(provenance)

    if df is None or df.empty:
        st.warning("No records are available in the selected dataset.")
        return

    metrics = compute_overview_metrics(df)

    # Metric cards — only show supported metrics
    cols = st.columns(5)
    cols[0].metric("Total Detections", metrics["total_records"])
    cols[1].metric("Unique Resistance Genes", metrics["unique_genes"])
    cols[2].metric("Unique Contigs", metrics["unique_contigs"])

    if metrics["has_multi_sample"]:
        cols[3].metric("Unique Samples", metrics["unique_samples"])
    else:
        cols[3].metric("Unique Samples", "N/A (single fixture)")

    if metrics["unique_drug_classes"] is not None:
        cols[4].metric("Unique Drug Classes", metrics["unique_drug_classes"])
    else:
        cols[4].metric("Unique Drug Classes", "Not annotated")

    if not metrics["has_multi_sample"]:
        st.caption(
            "Sample-level prevalence is omitted because this dataset represents a "
            "single fixture/sample rather than a multi-isolate cohort."
        )

    st.info(
        "Genotypic AMR detections indicate sequence homology or curated point "
        "mutations; they do not by themselves confirm phenotypic antibiotic resistance."
    )

    # Row 1 charts: Top resistance genes & Gene detection distribution
    c1, c2 = st.columns(2)
    with c1:
        gene_counts = top_counts(df, "gene_symbol", top_n=15)
        if not gene_counts.empty:
            st.plotly_chart(
                build_horizontal_bar_chart(
                    gene_counts, "gene_symbol", "Top Detected Resistance Genes"
                ),
                use_container_width=True,
            )
        else:
            st.info("Gene symbol annotations are unavailable for charting.")

    with c2:
        if "identity_pct" in df.columns and df["identity_pct"].notna().any():
            st.plotly_chart(
                build_identity_coverage_histogram(
                    df, title="Gene Detection Identity (%) Distribution"
                ),
                use_container_width=True,
            )
        else:
            subtype_counts = top_counts(df, "element_subtype", top_n=10)
            if not subtype_counts.empty:
                st.plotly_chart(
                    build_donut_chart(
                        subtype_counts, "element_subtype", "Element Subtype Distribution"
                    ),
                    use_container_width=True,
                )
            else:
                st.info("Identity (%) and element subtype annotations are unavailable.")

    # Row 2 charts: Drug class & Mechanism / Detection method
    c3, c4 = st.columns(2)
    with c3:
        class_counts = top_counts(df, "drug_class", top_n=15)
        if not class_counts.empty:
            st.plotly_chart(
                build_horizontal_bar_chart(
                    class_counts,
                    "drug_class",
                    "Antimicrobial Drug-Class Distribution",
                    color="#14B8A6",
                ),
                use_container_width=True,
            )
        else:
            st.info("Drug-class annotations are not present in this dataset.")

    with c4:
        mech_counts = top_counts(df, "resistance_mechanism", top_n=10)
        if not mech_counts.empty:
            st.plotly_chart(
                build_donut_chart(
                    mech_counts,
                    "resistance_mechanism",
                    "Resistance Mechanism Distribution",
                ),
                use_container_width=True,
            )
        else:
            method_counts = top_counts(df, "detection_method", top_n=10)
            if not method_counts.empty:
                st.plotly_chart(
                    build_donut_chart(
                        method_counts,
                        "detection_method",
                        "Detection Method Distribution (Mechanism Not Annotated)",
                    ),
                    use_container_width=True,
                )
            else:
                st.info(
                    "Resistance mechanism and detection method annotations are not "
                    "populated in this dataset."
                )

    # Row 3: Detection method bar chart if both mechanism and method exist
    if (
        not top_counts(df, "resistance_mechanism").empty
        and not top_counts(df, "detection_method").empty
    ):
        method_counts = top_counts(df, "detection_method", top_n=12)
        st.plotly_chart(
            build_horizontal_bar_chart(
                method_counts,
                "detection_method",
                "Detection Method Distribution",
                color="#3B82F6",
                height=320,
            ),
            use_container_width=True,
        )

    # Dataset Information & Validation Section
    st.subheader("Dataset Information & Validation")
    info_col, val_col = st.columns(2)
    with info_col:
        st.markdown(f"**Dataset Name:** {metadata.get('dataset_name', 'N/A')}")
        st.markdown(f"**Source:** {metadata.get('source', 'N/A')}")
        st.markdown(f"**Provenance:** {provenance}")
        st.markdown(f"**Records:** {metrics['total_records']}")
        if metadata.get("description"):
            st.markdown(f"**Description:** {metadata['description']}")
        if metadata.get("limitations"):
            st.caption(f"**Limitations:** {metadata['limitations']}")
        populated = metadata.get("populated_canonical_columns") or [
            c for c in df.columns if df[c].notna().any()
        ]
        st.markdown(f"**Populated Columns ({len(populated)}):** `{', '.join(populated)}`")

    with val_col:
        if validation is None:
            st.info("Validation summary is unavailable for this dataset.")
        else:
            st.markdown(
                f"**Validation Status:** {'Passed' if validation.is_valid else 'Errors Detected'}"
            )
            for err in validation.errors:
                st.error(f"[{err.code}] {err.message}")
            if validation.warnings:
                for warn in validation.warnings:
                    st.warning(f"[{warn.code}] {warn.message}")
            else:
                st.success("No validation warnings reported.")

    st.download_button(
        label="Download Complete Normalized Dataset (CSV)",
        data=dataframe_to_csv_bytes(df),
        file_name=f"{metadata.get('dataset_id', 'resistai_dataset')}_normalized.csv",
        mime="text/csv",
    )
