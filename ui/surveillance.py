"""Module 6: Genomic Surveillance view."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.analytics.summary import assess_dataset_eligibility
from src.analytics.surveillance import summarize_surveillance
from src.reporting.exporter import dataframe_to_csv_bytes
from src.schema import Provenance
from src.visualization.charts import (
    build_grouped_bar_chart,
    build_horizontal_bar_chart,
    build_line_trend_chart,
)
from ui.theme import render_provenance_banner


def _options(df: pd.DataFrame, col: str) -> list[Any]:
    if col not in df.columns:
        return []
    vals = df[col].dropna().unique().tolist()
    return sorted(vals)


def render_surveillance(
    df: pd.DataFrame | None,
    metadata: dict[str, Any],
) -> None:
    """Render the Exploratory Genomic Surveillance page."""
    st.header("Genomic Surveillance")
    st.caption(
        "Exploratory analysis of sample metadata across collection years, "
        "geographic locations, and bacterial species."
    )

    provenance = str(metadata.get("provenance", Provenance.PUBLISHED.value))
    render_provenance_banner(provenance)

    st.info(
        "Surveillance Scope Notice: These charts summarize metadata present in the "
        "selected dataset only. They do not imply population representativeness, "
        "outbreak detection, or epidemiological forecasting."
    )

    elig = assess_dataset_eligibility(df)
    temp_ok = elig["temporal_surveillance"]["eligible"]
    geo_ok = elig["geographic_surveillance"]["eligible"]

    if df is None or df.empty or (not temp_ok and not geo_ok):
        st.warning(
            "Surveillance analysis is unavailable for this dataset because neither "
            "collection-year nor geographic-location metadata is populated."
        )
        st.caption(
            f"Temporal check: {elig['temporal_surveillance']['reason']} | "
            f"Geographic check: {elig['geographic_surveillance']['reason']}"
        )
        return

    # Filters
    f1, f2, f3, f4 = st.columns(4)
    with f1:
        sel_species = st.multiselect("Species", options=_options(df, "species"))
    with f2:
        sel_years = st.multiselect("Collection Year", options=_options(df, "collection_year"))
    with f3:
        sel_locs = st.multiselect("Location", options=_options(df, "location"))
    with f4:
        sel_classes = st.multiselect("Drug Class", options=_options(df, "drug_class"))

    surv = summarize_surveillance(
        df,
        species_list=sel_species or None,
        years=sel_years or None,
        locations=sel_locs or None,
        drug_classes=sel_classes or None,
    )

    filtered = surv["filtered"]
    if filtered.empty:
        st.info("No records match the selected surveillance filters.")
        return

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Unique Samples", int(filtered["sample_id"].nunique()))
    m2.metric("Detection Records", int(len(filtered)))
    m3.metric(
        "Collection Years",
        int(filtered["collection_year"].dropna().nunique()) if temp_ok else "N/A",
    )
    m4.metric(
        "Locations",
        int(filtered["location"].dropna().nunique()) if geo_ok else "N/A",
    )

    # Temporal charts
    if temp_ok and not surv["by_year"].empty:
        c1, c2 = st.columns(2)
        with c1:
            yr_melt = surv["by_year"].melt(
                id_vars="collection_year",
                value_vars=["sample_count", "detection_count"],
                var_name="metric",
                value_name="count",
            )
            st.plotly_chart(
                build_line_trend_chart(
                    yr_melt,
                    x_col="collection_year",
                    y_col="count",
                    color_col="metric",
                    title="Samples & Detections Over Collection Years",
                ),
                use_container_width=True,
            )
        with c2:
            if not surv["class_by_year"].empty:
                st.plotly_chart(
                    build_line_trend_chart(
                        surv["class_by_year"],
                        x_col="collection_year",
                        y_col="detection_count",
                        color_col="drug_class",
                        title="Antimicrobial-Class Detections Over Time",
                    ),
                    use_container_width=True,
                )
    else:
        st.info(elig["temporal_surveillance"]["reason"])

    # Geographic & Species charts (location bar chart — never invented map coordinates)
    if geo_ok and not surv["by_location"].empty:
        g1, g2 = st.columns(2)
        with g1:
            loc_df = surv["by_location"].rename(columns={"sample_count": "count"})
            st.plotly_chart(
                build_horizontal_bar_chart(
                    loc_df,
                    "location",
                    "Sample Counts by Geographic Location",
                    color="#14B8A6",
                ),
                use_container_width=True,
            )
        with g2:
            if not surv["species_by_location"].empty:
                st.plotly_chart(
                    build_grouped_bar_chart(
                        surv["species_by_location"],
                        x_col="location",
                        y_col="sample_count",
                        color_col="species",
                        title="Species Distribution by Location (Sample Counts)",
                    ),
                    use_container_width=True,
                )

        if not surv["gene_by_location"].empty:
            st.plotly_chart(
                build_grouped_bar_chart(
                    surv["gene_by_location"],
                    x_col="location",
                    y_col="detection_count",
                    color_col="gene_symbol",
                    title="Top Resistance Gene Detections by Location",
                ),
                use_container_width=True,
            )
    else:
        st.info(elig["geographic_surveillance"]["reason"])

    if not surv["by_species"].empty:
        sp_df = surv["by_species"].rename(columns={"sample_count": "count"})
        st.plotly_chart(
            build_horizontal_bar_chart(
                sp_df,
                "species",
                "Sample Counts by Species",
                color="#3B82F6",
                height=320,
            ),
            use_container_width=True,
        )

    st.download_button(
        label="Download Filtered Surveillance Records (CSV)",
        data=dataframe_to_csv_bytes(filtered),
        file_name=f"{metadata.get('dataset_id', 'resistai')}_surveillance_filtered.csv",
        mime="text/csv",
    )
