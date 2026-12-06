"""Module 4: Bacterial Species Comparison view."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.analytics.species_compare import compare_species
from src.analytics.summary import assess_dataset_eligibility
from src.reporting.exporter import dataframe_to_csv_bytes
from src.schema import Provenance
from src.visualization.charts import build_gene_class_heatmap, build_grouped_bar_chart
from ui.theme import render_provenance_banner


def _unique_vals(df: pd.DataFrame, col: str) -> list[str]:
    if col not in df.columns:
        return []
    vals = df[col].dropna().astype(str).str.strip()
    return sorted(v for v in vals.unique() if v)


def render_species_comparison(
    df: pd.DataFrame | None,
    metadata: dict[str, Any],
) -> None:
    """Render the Bacterial Species Comparison page."""
    st.header("Bacterial Species Comparison")
    st.caption(
        "Compare antimicrobial resistance gene detections, gene families, and "
        "drug classes across bacterial species."
    )

    provenance = str(metadata.get("provenance", Provenance.PUBLISHED.value))
    render_provenance_banner(provenance)

    elig = assess_dataset_eligibility(df)["species_comparison"]
    if not elig["eligible"] or df is None or df.empty:
        st.warning(elig["reason"])
        st.info(
            "Select the Synthetic AMR Cohort or upload a multi-species CSV/TSV "
            "with a populated `species` column to enable cross-species comparison."
        )
        return

    st.info(
        "Genotypic detections do not confirm phenotypic resistance. Sample-level "
        "prevalence (%) is computed only when multiple unique sample IDs exist."
    )

    f1, f2 = st.columns(2)
    with f1:
        sel_species = st.multiselect(
            "Filter Species", options=_unique_vals(df, "species")
        )
    with f2:
        sel_classes = st.multiselect(
            "Filter Antimicrobial Class", options=_unique_vals(df, "drug_class")
        )

    result = compare_species(
        df,
        species_list=sel_species or None,
        drug_classes=sel_classes or None,
    )

    sp_summary = result["species_summary"]
    if sp_summary.empty:
        st.info(result["reason"])
        return

    # Species summary table + metrics
    m1, m2, m3 = st.columns(3)
    m1.metric("Species Compared", int(len(sp_summary)))
    m2.metric("Total Detections", int(sp_summary["record_count"].sum()))
    m3.metric("Unique Genes (Filtered)", int(result["filtered"]["gene_symbol"].nunique()))

    st.subheader("Species Summary")
    st.dataframe(sp_summary, use_container_width=True, hide_index=True)

    # Grouped bar chart comparing unique genes vs record counts
    melted = sp_summary.melt(
        id_vars="species",
        value_vars=["record_count", "unique_genes"],
        var_name="metric",
        value_name="count",
    )
    st.plotly_chart(
        build_grouped_bar_chart(
            melted,
            x_col="species",
            y_col="count",
            color_col="metric",
            title="Detection Records vs. Unique Genes by Species",
        ),
        use_container_width=True,
    )

    # Heatmap of gene presence / prevalence
    gene_matrix = result["gene_matrix"]
    if not gene_matrix.empty:
        is_prev = result["has_multi_sample"]
        hm_title = (
            "Sample-Level Gene Prevalence (%) Across Species"
            if is_prev
            else "Gene Detection Counts Across Species"
        )
        color_lbl = "Prevalence (%)" if is_prev else "Detections"
        st.plotly_chart(
            build_gene_class_heatmap(
                gene_matrix,
                title=hm_title,
                x_label="Species",
                y_label="Gene Symbol",
                color_label=color_lbl,
            ),
            use_container_width=True,
        )

    c1, c2 = st.columns(2)
    with c1:
        fam_df = result["family_by_species"]
        if not fam_df.empty:
            st.plotly_chart(
                build_grouped_bar_chart(
                    fam_df,
                    x_col="species",
                    y_col="count",
                    color_col="gene_family",
                    title="Gene-Family Distribution by Species",
                ),
                use_container_width=True,
            )
        else:
            st.info("Gene family annotations are unavailable.")

    with c2:
        cls_df = result["class_by_species"]
        if not cls_df.empty:
            st.plotly_chart(
                build_grouped_bar_chart(
                    cls_df,
                    x_col="species",
                    y_col="count",
                    color_col="drug_class",
                    title="Antimicrobial-Class Distribution by Species",
                ),
                use_container_width=True,
            )
        else:
            st.info("Drug-class annotations are unavailable.")

    mech_df = result["mechanism_by_species"]
    if not mech_df.empty:
        st.plotly_chart(
            build_grouped_bar_chart(
                mech_df,
                x_col="species",
                y_col="count",
                color_col="resistance_mechanism",
                title="Resistance Mechanism Comparison by Species",
                height=340,
            ),
            use_container_width=True,
        )

    st.subheader("Most Frequently Detected Genes by Species")
    top_genes_df = result["top_genes_by_species"]
    st.dataframe(top_genes_df, use_container_width=True, hide_index=True)

    d1, d2 = st.columns(2)
    with d1:
        st.download_button(
            label="Download Species Summary (CSV)",
            data=dataframe_to_csv_bytes(sp_summary),
            file_name=f"{metadata.get('dataset_id', 'resistai')}_species_summary.csv",
            mime="text/csv",
        )
    with d2:
        st.download_button(
            label="Download Genes-by-Species Table (CSV)",
            data=dataframe_to_csv_bytes(top_genes_df),
            file_name=f"{metadata.get('dataset_id', 'resistai')}_genes_by_species.csv",
            mime="text/csv",
        )
