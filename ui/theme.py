"""Shared scientific styling and provenance banners for ResistAI UI."""

from __future__ import annotations

import streamlit as st

from src.schema import Provenance

PROVENANCE_MESSAGES: dict[str, str] = {
    Provenance.PUBLISHED.value: (
        "NCBI AMRFinderPlus reference test data. These are software test fixtures, "
        "not a representative epidemiological cohort."
    ),
    Provenance.NCBI_SURVEILLANCE.value: (
        "NCBI Pathogen Detection published surveillance data (snapshot PDG000000004.6500). "
        "Genotypic detections do not confirm phenotypic resistance, and NCBI submissions "
        "reflect sampling and submission biases."
    ),
    Provenance.SYNTHETIC.value: (
        "Synthetic demonstration data. These records are artificially generated "
        "and must not be interpreted as biological evidence."
    ),
    Provenance.UPLOADED.value: (
        "User-provided data. Results depend on the completeness and correctness "
        "of the uploaded file."
    ),
}


def apply_scientific_theme() -> None:
    """Inject custom CSS for a dark-navy biomedical research platform look."""
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #0B1220;
            color: #E2E8F0;
        }
        [data-testid="stSidebar"] {
            background-color: #0F172A;
            border-right: 1px solid rgba(56, 189, 248, 0.16);
        }
        [data-testid="stMetric"] {
            background-color: #111C33;
            border: 1px solid rgba(56, 189, 248, 0.22);
            border-radius: 10px;
            padding: 14px 16px;
        }
        [data-testid="stMetricLabel"] {
            color: #94A3B8;
            font-size: 0.85rem;
        }
        [data-testid="stMetricValue"] {
            color: #38BDF8;
            font-weight: 600;
        }
        .resistai-badge {
            display: inline-block;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            letter-spacing: 0.02em;
            margin-bottom: 6px;
        }
        .badge-published {
            background-color: rgba(6, 182, 212, 0.16);
            color: #22D3EE;
            border: 1px solid rgba(6, 182, 212, 0.45);
        }
        .badge-synthetic {
            background-color: rgba(245, 158, 11, 0.16);
            color: #FBBF24;
            border: 1px solid rgba(245, 158, 11, 0.45);
        }
        .badge-uploaded {
            background-color: rgba(20, 184, 166, 0.16);
            color: #2DD4BF;
            border: 1px solid rgba(20, 184, 166, 0.45);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def get_provenance_display(provenance: str) -> tuple[str, str]:
    """Return display label and warning message for a provenance category."""
    if provenance == Provenance.SYNTHETIC.value:
        return "Synthetic Demo", PROVENANCE_MESSAGES[Provenance.SYNTHETIC.value]
    if provenance == Provenance.NCBI_SURVEILLANCE.value:
        return (
            "NCBI Pathogen Detection — Published Surveillance Data",
            PROVENANCE_MESSAGES[Provenance.NCBI_SURVEILLANCE.value],
        )
    if provenance == Provenance.UPLOADED.value:
        return "User Uploaded", PROVENANCE_MESSAGES[Provenance.UPLOADED.value]
    return "Published Reference", PROVENANCE_MESSAGES[Provenance.PUBLISHED.value]


def render_provenance_banner(provenance: str) -> None:
    """Render a prominent provenance badge and appropriate scientific warning."""
    label, message = get_provenance_display(provenance)
    css_class = (
        "badge-synthetic"
        if provenance == Provenance.SYNTHETIC.value
        else "badge-uploaded"
        if provenance == Provenance.UPLOADED.value
        else "badge-published"
    )
    st.markdown(
        f'<span class="resistai-badge {css_class}">Provenance: {label}</span>',
        unsafe_allow_html=True,
    )
    if provenance == Provenance.SYNTHETIC.value:
        st.warning(message)
    else:
        st.info(message)
