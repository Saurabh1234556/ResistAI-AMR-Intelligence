"""ResistAI — Antimicrobial Resistance Intelligence Platform (Streamlit App)."""

from __future__ import annotations

from typing import Any

import streamlit as st

from src.data_loader import DatasetLoadResult, discover_datasets, load_dataset_by_id
from src.schema import Provenance
from ui.cooccurrence_network import render_cooccurrence_network
from ui.gene_explorer import render_gene_explorer
from ui.overview import render_overview
from ui.real_world_ecoli import render_real_world_ecoli
from ui.research_reports import render_research_reports
from ui.resistance_profiles import render_resistance_profiles
from ui.species_comparison import render_species_comparison
from ui.surveillance import render_surveillance
from ui.theme import apply_scientific_theme, get_provenance_display
from ui.ml_inference import render_ml_inference
from ui.upload_analysis import render_upload_analysis

PAGES = (
    "Overview",
    "Gene Explorer",
    "Resistance Profiles",
    "Species Comparison",
    "Gene Co-occurrence Network",
    "Genomic Surveillance",
    "Real-world E. coli Analysis",
    "ML Resistance Inference",
    "Upload Analysis",
    "Research Reports",
)


@st.cache_data(show_spinner=False)
def get_catalog_entries() -> list[dict[str, Any]]:
    """Cached discovery of dataset catalog entries."""
    return discover_datasets()


@st.cache_data(show_spinner=False)
def get_cached_dataset(dataset_id: str) -> DatasetLoadResult:
    """Cached loading of a catalog dataset by ID."""
    return load_dataset_by_id(dataset_id)


def main() -> None:
    """Configure and run the ResistAI Streamlit dashboard."""
    st.set_page_config(
        page_title="ResistAI — Antimicrobial Resistance Intelligence Platform",
        page_icon="🧬",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    apply_scientific_theme()

    with st.sidebar:
        st.title("ResistAI")
        st.caption("Antimicrobial Resistance Intelligence Platform")
        st.divider()

        page = st.radio("Navigation", options=list(PAGES), index=0)
        st.divider()

        entries = get_catalog_entries()
        option_ids = [e["dataset_id"] for e in entries]
        label_map = {
            e["dataset_id"]: f"{e['dataset_name']} [{get_provenance_display(e.get('provenance', ''))[0]}]"
            for e in entries
        }

        has_upload = "uploaded_dataset" in st.session_state
        if has_upload:
            option_ids.append("__session_upload__")
            up_name = st.session_state["uploaded_dataset"]["metadata"].get(
                "dataset_name", "Uploaded Dataset (Session)"
            )
            label_map["__session_upload__"] = f"{up_name} [User Uploaded]"

        selected_id = st.selectbox(
            "Active Dataset",
            options=option_ids,
            format_func=lambda ds_id: label_map.get(ds_id, ds_id),
        )

    # Load active dataset without mixing provenance categories
    active_df = None
    active_meta: dict[str, Any] = {}
    active_validation = None

    if selected_id == "__session_upload__" and "uploaded_dataset" in st.session_state:
        up = st.session_state["uploaded_dataset"]
        active_df = up["dataframe"]
        active_meta = up["metadata"]
        active_validation = up["validation"]
    else:
        load_res = get_cached_dataset(selected_id)
        active_meta = load_res.metadata
        active_validation = load_res.validation
        if load_res.import_status != "loaded" or load_res.dataframe is None:
            st.error(f"Failed to load dataset `{selected_id}`: {load_res.error_message}")
            return
        active_df = load_res.dataframe

    with st.sidebar:
        prov_label, _ = get_provenance_display(
            str(active_meta.get("provenance", Provenance.PUBLISHED.value))
        )
        st.caption(f"**Provenance:** {prov_label}")
        if active_df is not None:
            st.caption(f"**Records:** {len(active_df)}")

    if page == "Overview":
        render_overview(active_df, active_meta, active_validation)
    elif page == "Gene Explorer":
        render_gene_explorer(active_df, active_meta)
    elif page == "Resistance Profiles":
        render_resistance_profiles(active_df, active_meta)
    elif page == "Species Comparison":
        render_species_comparison(active_df, active_meta)
    elif page == "Gene Co-occurrence Network":
        render_cooccurrence_network(active_df, active_meta)
    elif page == "Genomic Surveillance":
        render_surveillance(active_df, active_meta)
    elif page == "Real-world E. coli Analysis":
        render_real_world_ecoli(active_df, active_meta)
    elif page == "ML Resistance Inference":
        render_ml_inference()
    elif page == "Upload Analysis":
        render_upload_analysis()
    elif page == "Research Reports":
        render_research_reports(active_df, active_meta, active_validation)


if __name__ == "__main__":
    main()
