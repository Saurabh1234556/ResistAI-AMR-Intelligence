"""Module 5: Gene Co-occurrence Network view."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.analytics.cooccurrence import build_cooccurrence_network
from src.analytics.summary import assess_dataset_eligibility
from src.reporting.exporter import dataframe_to_csv_bytes
from src.schema import Provenance
from src.visualization.charts import build_network_graph_figure
from ui.theme import render_provenance_banner


@st.cache_data(show_spinner=False)
def _cached_cooccurrence(
    df: pd.DataFrame,
    min_shared: int,
    min_jaccard: float,
    min_abs_phi: float,
    method: str,
    max_genes: int,
    gene_families: tuple[str, ...],
    run_fisher: bool,
) -> dict[str, Any]:
    return build_cooccurrence_network(
        df,
        min_shared_samples=min_shared,
        min_jaccard=min_jaccard,
        min_abs_phi=min_abs_phi,
        association_method=method,
        max_genes=max_genes,
        gene_families=list(gene_families) if gene_families else None,
        run_fisher=run_fisher,
    )


def render_cooccurrence_network(
    df: pd.DataFrame | None,
    metadata: dict[str, Any],
) -> None:
    """Render the interactive Gene Co-occurrence Network page."""
    st.header("Gene Co-occurrence Network")
    st.caption(
        "Explore sample-level AMR gene co-occurrence patterns using Jaccard similarity, "
        "phi correlation, and optional Fisher's exact test with Benjamini-Hochberg FDR."
    )

    provenance = str(metadata.get("provenance", Provenance.PUBLISHED.value))
    render_provenance_banner(provenance)

    st.info(
        "Association Notice: Statistical co-occurrence across samples does not establish "
        "biological interaction, physical genetic linkage, causality, or functional cooperation."
    )

    elig = assess_dataset_eligibility(df)["gene_cooccurrence"]
    if not elig["eligible"] or df is None or df.empty:
        st.warning(elig["reason"])
        st.info(
            "Select a multi-sample dataset (such as the Synthetic AMR Cohort) or upload "
            "a multi-sample CSV/TSV with distinct `sample_id` values."
        )
        return

    # Interactive network controls
    c1, c2, c3 = st.columns(3)
    with c1:
        method = st.selectbox(
            "Association Method",
            options=["Jaccard", "Phi correlation", "Combined"],
        )
        min_shared = st.slider("Minimum Shared Samples", min_value=1, max_value=10, value=2)
    with c2:
        min_jaccard = st.slider(
            "Minimum Jaccard Similarity", min_value=0.0, max_value=1.0, value=0.2, step=0.05
        )
        min_abs_phi = st.slider(
            "Minimum |Phi| Correlation", min_value=0.0, max_value=1.0, value=0.0, step=0.05
        )
    with c3:
        max_genes = st.slider("Maximum Displayed Genes", min_value=5, max_value=80, value=30)
        fam_options = (
            sorted(df["gene_family"].dropna().astype(str).unique().tolist())
            if "gene_family" in df.columns
            else []
        )
        sel_families = st.multiselect("Filter Gene Family (Optional)", options=fam_options)

    run_fisher = st.checkbox(
        "Compute Fisher's exact test & Benjamini-Hochberg FDR (q-value)",
        value=True,
    )

    net = _cached_cooccurrence(
        df,
        min_shared=min_shared,
        min_jaccard=min_jaccard,
        min_abs_phi=min_abs_phi,
        method=method,
        max_genes=max_genes,
        gene_families=tuple(sel_families),
        run_fisher=run_fisher,
    )

    summary = net["summary"]
    if summary["num_genes"] == 0:
        st.warning("No genes/samples remain after applying the selected filters.")
        return

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Samples Analyzed", summary["num_samples"])
    m2.metric("Genes (Nodes)", summary["num_genes"])
    m3.metric("Edges", summary["num_edges"])
    m4.metric("Network Density", summary["density"])
    m5.metric("Connected Components", summary["connected_components"])

    st.plotly_chart(
        build_network_graph_figure(net["graph"]),
        use_container_width=True,
    )

    nodes_df = net["nodes"]
    edges_df = net["edges"]

    t1, t2 = st.columns(2)
    with t1:
        st.subheader("Most Connected Genes (Node Table)")
        st.dataframe(nodes_df, use_container_width=True, hide_index=True)
        st.download_button(
            label="Download Node Table (CSV)",
            data=dataframe_to_csv_bytes(nodes_df),
            file_name=f"{metadata.get('dataset_id', 'resistai')}_network_nodes.csv",
            mime="text/csv",
        )

    with t2:
        st.subheader("Co-occurrence Edge List")
        if edges_df.empty:
            st.info("No gene pairs meet the current association thresholds.")
        else:
            st.dataframe(edges_df, use_container_width=True, hide_index=True)
            st.download_button(
                label="Download Edge List (CSV)",
                data=dataframe_to_csv_bytes(edges_df),
                file_name=f"{metadata.get('dataset_id', 'resistai')}_network_edges.csv",
                mime="text/csv",
            )
