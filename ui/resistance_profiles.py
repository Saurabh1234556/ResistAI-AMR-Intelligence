"""Module 3: Antibiotic Resistance Profiles view."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.analytics.resistance_profile import summarize_resistance_profiles
from src.reporting.exporter import resistance_profile_summary_to_csv_bytes
from src.schema import Provenance
from src.visualization.charts import (
    build_donut_chart,
    build_gene_class_heatmap,
    build_horizontal_bar_chart,
)
from ui.theme import render_provenance_banner


def _options(df: pd.DataFrame, col: str) -> list[str]:
    if col not in df.columns:
        return []
    vals = df[col].dropna().astype(str).str.strip()
    return sorted(v for v in vals.unique() if v)


def render_resistance_profiles(
    df: pd.DataFrame | None,
    metadata: dict[str, Any],
) -> None:
    """Render the Antibiotic Resistance Profiles analytical page."""
    st.header("Antibiotic Resistance Profiles")
    st.caption(
        "Explore genotypic resistance gene families, antimicrobial drug classes, "
        "resistance mechanisms, and gene-to-class relationships."
    )

    provenance = str(metadata.get("provenance", Provenance.PUBLISHED.value))
    render_provenance_banner(provenance)

    st.info(
        "Genotypic Profile Notice: These summaries reflect detected AMR genes and "
        "curated mutations present in the dataset. They do not represent phenotypic "
        "antimicrobial susceptibility testing (AST) or clinical treatment guidance."
    )

    if df is None or df.empty:
        st.warning("No records are available in the selected dataset.")
        return

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        sel_classes = st.multiselect("Filter Drug Class", options=_options(df, "drug_class"))
    with c2:
        sel_mechs = st.multiselect(
            "Filter Mechanism", options=_options(df, "resistance_mechanism")
        )
    with c3:
        sel_families = st.multiselect(
            "Filter Gene Family", options=_options(df, "gene_family")
        )
    with c4:
        sel_methods = st.multiselect(
            "Filter Detection Method", options=_options(df, "detection_method")
        )

    summary = summarize_resistance_profiles(
        df,
        drug_classes=sel_classes,
        mechanisms=sel_mechs,
        gene_families=sel_families,
        detection_methods=sel_methods,
    )

    filtered = summary["filtered"]
    st.markdown(f"**Filtered Detections:** `{len(filtered)}` of `{len(df)}`")

    if filtered.empty:
        st.info("No records match the selected resistance profile filters.")
        return

    col_a, col_b = st.columns(2)
    with col_a:
        by_class = summary["by_drug_class"]
        if not by_class.empty:
            st.plotly_chart(
                build_horizontal_bar_chart(
                    by_class, "drug_class", "Antimicrobial Drug-Class Distribution"
                ),
                use_container_width=True,
            )
        else:
            st.info("Drug-class annotations are not populated in this dataset.")

    with col_b:
        by_mech = summary["by_mechanism"]
        if not by_mech.empty:
            st.plotly_chart(
                build_donut_chart(
                    by_mech, "resistance_mechanism", "Resistance Mechanism Distribution"
                ),
                use_container_width=True,
            )
        else:
            st.info(
                "Resistance mechanism annotations are not populated in this dataset "
                "(common for AMRFinderPlus outputs without ontology mapping)."
            )

    col_c, col_d = st.columns(2)
    with col_c:
        by_fam = summary["by_gene_family"]
        if not by_fam.empty:
            st.plotly_chart(
                build_horizontal_bar_chart(
                    by_fam,
                    "gene_family",
                    "AMR Gene Family Distribution",
                    color="#14B8A6",
                ),
                use_container_width=True,
            )
        else:
            st.info("Gene family annotations are not populated in this dataset.")

    with col_d:
        by_method = summary["by_detection_method"]
        if not by_method.empty:
            st.plotly_chart(
                build_horizontal_bar_chart(
                    by_method,
                    "detection_method",
                    "Detection Method Distribution",
                    color="#3B82F6",
                ),
                use_container_width=True,
            )
        else:
            st.info("Detection method annotations are not populated in this dataset.")

    matrix = summary["gene_class_matrix"]
    if not matrix.empty:
        st.plotly_chart(
            build_gene_class_heatmap(
                matrix, title="Gene-to-Drug-Class Relationship Matrix (Top 20 Genes)"
            ),
            use_container_width=True,
        )
    else:
        st.info("Insufficient gene and drug-class pairs to render a relationship matrix.")

    st.download_button(
        label="Download Resistance Profile Summary (CSV)",
        data=resistance_profile_summary_to_csv_bytes(summary),
        file_name=f"{metadata.get('dataset_id', 'resistai')}_resistance_profile_summary.csv",
        mime="text/csv",
    )
