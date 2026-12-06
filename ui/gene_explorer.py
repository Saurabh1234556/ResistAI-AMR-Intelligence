"""Module 2: Interactive AMR Gene Explorer view."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.analytics.summary import filter_amr_records, top_counts
from src.reporting.exporter import dataframe_to_csv_bytes
from src.schema import Provenance
from src.visualization.charts import build_horizontal_bar_chart
from ui.theme import render_provenance_banner


def _unique_options(df: pd.DataFrame, col: str) -> list[str]:
    if col not in df.columns:
        return []
    vals = df[col].dropna().astype(str).str.strip()
    return sorted(v for v in vals.unique() if v)


def _fmt_value(val: Any, suffix: str = "") -> str:
    if pd.isna(val) or str(val).strip() == "":
        return "Not available in dataset"
    return f"{val}{suffix}"


def render_gene_explorer(
    df: pd.DataFrame | None,
    metadata: dict[str, Any],
) -> None:
    """Render the interactive AMR Gene Explorer."""
    st.header("AMR Gene Explorer")
    st.caption(
        "Search, filter, sort, and inspect individual antimicrobial resistance gene detections."
    )

    provenance = str(metadata.get("provenance", Provenance.PUBLISHED.value))
    render_provenance_banner(provenance)

    if df is None or df.empty:
        st.warning("No records are available in the selected dataset.")
        return

    # Filter controls
    f1, f2, f3 = st.columns(3)
    with f1:
        search_gene = st.text_input(
            "Search by Gene Symbol",
            placeholder="e.g., blaTEM, vanA, pmrB",
        )
    with f2:
        selected_families = st.multiselect(
            "Gene Family", options=_unique_options(df, "gene_family")
        )
    with f3:
        selected_classes = st.multiselect(
            "Drug Class", options=_unique_options(df, "drug_class")
        )

    f4, f5, f6, f7 = st.columns([2, 2, 2, 1])
    with f4:
        selected_mechs = st.multiselect(
            "Resistance Mechanism",
            options=_unique_options(df, "resistance_mechanism"),
        )
    with f5:
        selected_methods = st.multiselect(
            "Detection Method", options=_unique_options(df, "detection_method")
        )
    with f6:
        sort_choices = [
            c
            for c in ("gene_symbol", "drug_class", "identity_pct", "coverage_pct", "contig", "sample_id")
            if c in df.columns
        ]
        sort_by = st.selectbox("Sort By", options=sort_choices)
    with f7:
        sort_order = st.selectbox("Order", options=["Asc", "Desc"])

    filtered = filter_amr_records(
        df,
        search_gene=search_gene,
        gene_families=selected_families,
        drug_classes=selected_classes,
        mechanisms=selected_mechs,
        detection_methods=selected_methods,
        sort_by=sort_by,
        ascending=(sort_order == "Asc"),
    )

    st.markdown(f"**Matching Records:** `{len(filtered)}` of `{len(df)}`")

    if filtered.empty:
        st.info("No records match the current search and filter criteria.")
        return

    # Interactive gene distribution chart
    gene_dist = top_counts(filtered, "gene_symbol", top_n=15)
    if not gene_dist.empty:
        st.plotly_chart(
            build_horizontal_bar_chart(
                gene_dist, "gene_symbol", "Filtered Gene Detection Distribution"
            ),
            use_container_width=True,
        )

    # Pagination
    page_size = st.selectbox("Rows per page", options=[10, 25, 50, 100], index=1)
    total_pages = max(1, (len(filtered) - 1) // page_size + 1)
    page_num = st.number_input("Page", min_value=1, max_value=total_pages, value=1, step=1)
    start_idx = (int(page_num) - 1) * int(page_size)
    end_idx = start_idx + int(page_size)

    display_cols = [
        c
        for c in (
            "sample_id",
            "species",
            "gene_symbol",
            "gene_family",
            "drug_class",
            "resistance_mechanism",
            "detection_method",
            "identity_pct",
            "coverage_pct",
            "contig",
            "start",
            "stop",
            "strand",
            "data_source_type",
        )
        if c in filtered.columns
    ]
    st.dataframe(
        filtered.iloc[start_idx:end_idx][display_cols],
        use_container_width=True,
        hide_index=True,
    )

    st.download_button(
        label="Download Filtered Records (CSV)",
        data=dataframe_to_csv_bytes(filtered),
        file_name=f"{metadata.get('dataset_id', 'resistai')}_filtered_genes.csv",
        mime="text/csv",
    )

    # Gene Detail Inspector
    st.subheader("Gene Detection Inspector")
    record_labels = [
        f"#{i + 1}: {row.get('gene_symbol', 'NA')} | contig={row.get('contig', 'NA')} "
        f"| sample={row.get('sample_id', 'NA')}"
        for i, row in filtered.iterrows()
    ]
    selected_idx = st.selectbox(
        "Select a detection record to inspect details",
        options=list(range(len(filtered))),
        format_func=lambda idx: record_labels[idx],
    )
    row = filtered.iloc[selected_idx]

    d1, d2, d3 = st.columns(3)
    with d1:
        st.markdown(f"**Gene Symbol:** `{_fmt_value(row.get('gene_symbol'))}`")
        st.markdown(f"**Gene Family:** {_fmt_value(row.get('gene_family'))}")
        st.markdown(f"**Drug Class:** {_fmt_value(row.get('drug_class'))}")
        st.markdown(f"**Resistance Mechanism:** {_fmt_value(row.get('resistance_mechanism'))}")
    with d2:
        st.markdown(f"**Detection Method:** {_fmt_value(row.get('detection_method'))}")
        st.markdown(f"**Identity (%):** {_fmt_value(row.get('identity_pct'), '%')}")
        st.markdown(f"**Coverage (%):** {_fmt_value(row.get('coverage_pct'), '%')}")
        st.markdown(f"**Provenance:** {_fmt_value(row.get('data_source_type'))}")
    with d3:
        st.markdown(f"**Contig:** `{_fmt_value(row.get('contig'))}`")
        start_v = row.get("start")
        stop_v = row.get("stop")
        coords = (
            f"{int(start_v)} - {int(stop_v)}"
            if pd.notna(start_v) and pd.notna(stop_v)
            else "Not available in dataset"
        )
        st.markdown(f"**Genomic Coordinates:** {coords}")
        st.markdown(f"**Strand:** {_fmt_value(row.get('strand'))}")
        st.markdown(f"**Species:** {_fmt_value(row.get('species'))}")
