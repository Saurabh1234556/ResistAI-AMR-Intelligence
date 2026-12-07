"""Module 9: Real-world E. coli AMR Diversity & Co-occurrence Analysis view."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from src.analytics.biological_interpretation import (
    analyze_acquired_diversity,
    analyze_antimicrobial_classes,
    analyze_reference_version_sensitivity,
    build_stratified_networks,
    identify_robust_acquired_associations,
    run_acquired_threshold_sensitivity,
)
from src.analytics.gene_diversity import (
    classify_amr_determinants,
    classify_core_accessory,
    compute_diversity_summary,
    compute_gene_prevalence,
    compute_isolate_gene_richness,
    compute_matrix_cooccurrence,
    compute_metadata_prevalence,
    run_sensitivity_analyses,
)
from src.analytics.population_structure import run_phase2_3_pipeline
from src.analytics.summary import top_counts
from src.data_loader import load_dataset_by_id
from src.schema import Provenance
from src.visualization.charts import (
    build_donut_chart,
    build_horizontal_bar_chart,
    build_network_graph_figure,
)
from ui.theme import render_provenance_banner

ECOLI_V2_MATRIX_PATH = Path("data/processed/ecoli_500_v2/isolate_gene_matrix.csv")


@st.cache_data(show_spinner=False)
def _load_ecoli_v2_bundle() -> tuple[pd.DataFrame | None, dict[str, Any], pd.DataFrame]:
    res = load_dataset_by_id("ecoli_500_v2")
    mat = (
        pd.read_csv(ECOLI_V2_MATRIX_PATH, index_col=0)
        if ECOLI_V2_MATRIX_PATH.is_file()
        else pd.DataFrame()
    )
    return res.dataframe, res.metadata, mat


def render_real_world_ecoli(
    active_df: pd.DataFrame | None,
    active_meta: dict[str, Any],
) -> None:
    """Render the Real-world NCBI E. coli AMR Diversity & Co-occurrence page."""
    st.header("Real-world E. coli Analysis")
    st.caption(
        "Isolate-level AMR gene diversity, operational core/accessory profiles, "
        "sample-level co-occurrence network, and sensitivity analysis for the "
        "500-isolate NCBI Pathogen Detection E. coli cohort."
    )

    if active_meta.get("dataset_id") != "ecoli_500_v2":
        st.info(
            "Displaying the dedicated `NCBI E. coli Real-world Cohort v2` dataset "
            "(kept strictly separate from synthetic or user-uploaded data)."
        )
        df, metadata, matrix_df = _load_ecoli_v2_bundle()
    else:
        df = active_df
        metadata = active_meta
        matrix_df = (
            pd.read_csv(ECOLI_V2_MATRIX_PATH, index_col=0)
            if ECOLI_V2_MATRIX_PATH.is_file()
            else pd.DataFrame()
        )

    render_provenance_banner(
        str(metadata.get("provenance", Provenance.NCBI_SURVEILLANCE.value))
    )

    if df is None or df.empty or matrix_df.empty:
        st.warning("Real-world E. coli cohort data is unavailable.")
        return

    # Annotation provenance audit notice
    if "annotation_provenance" in df.columns:
        prov_counts = df["annotation_provenance"].value_counts().to_dict()
        with st.expander("Reference Database Versioning & Annotation Audit", expanded=False):
            st.markdown(
                "Gene symbols and detection suffixes come directly from NCBI `amr.metadata.tsv` "
                "(snapshot `PDG000000004.6500`). Because NCBI FTP hosts only `latest` "
                "`ReferenceGeneCatalog.txt` (`2026-10-29.1`), `gene_family` and `drug_class` "
                "annotations for earlier isolate DB versions are explicitly marked as cross-version mapped."
            )
            st.json({str(k): int(v) for k, v in prov_counts.items()})

    n_isolates = int(matrix_df.shape[0])
    div = compute_diversity_summary(df, total_isolates=n_isolates)
    prev_df = compute_gene_prevalence(df, total_isolates=n_isolates)
    rich_df = compute_isolate_gene_richness(df)

    # KPI Row
    det_class = classify_amr_determinants(df)
    cat_summary = det_class["determinant_category"].value_counts().to_dict() if not det_class.empty else {}
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Selected Isolates", div["total_isolates"])
    k2.metric("AMR Detections", div["total_detections"])
    k3.metric("Unique Determinants", div["unique_genes"])
    k4.metric("Acquired Genes", int(cat_summary.get("Acquired antimicrobial resistance gene", 0)))
    k5.metric("Point Mutations", int(cat_summary.get("Point mutation or resistance-associated allele", 0)))
    st.caption(
        f"Breakdown of {div['unique_genes']} unique determinants: "
        f"{cat_summary.get('Acquired antimicrobial resistance gene', 0)} acquired, "
        f"{cat_summary.get('Point mutation or resistance-associated allele', 0)} point mutations/alleles, "
        f"{cat_summary.get('Intrinsic resistance-associated gene', 0)} intrinsic (plus-scope), "
        f"{cat_summary.get('Unclassified', 0)} unclassified."
    )

    # Diversity Plots
    st.subheader("Gene Prevalence & Diversity")
    c1, c2 = st.columns(2)
    with c1:
        top20 = prev_df.head(20).rename(columns={"prevalence_pct": "count"})
        st.plotly_chart(
            build_horizontal_bar_chart(
                top20, "gene_symbol", "Top 20 AMR Genes by Isolate Prevalence (%)"
            ).update_layout(xaxis_title="Isolate Prevalence (%)"),
            use_container_width=True,
        )
    with c2:
        rich_hist = (
            rich_df["gene_richness"]
            .value_counts()
            .sort_index()
            .rename_axis("gene_richness")
            .reset_index(name="count")
        )
        rich_hist["gene_richness"] = rich_hist["gene_richness"].astype(str)
        st.plotly_chart(
            build_horizontal_bar_chart(
                rich_hist.tail(20),
                "gene_richness",
                "Isolate Gene Richness Distribution (Unique Genes / Isolate)",
                color="#14B8A6",
            ).update_layout(xaxis_title="Isolate Count", yaxis_title="Unique AMR Genes"),
            use_container_width=True,
        )

    c3, c4 = st.columns(2)
    with c3:
        fam_top = top_counts(df, "gene_family", top_n=15)
        st.plotly_chart(
            build_horizontal_bar_chart(
                fam_top, "gene_family", "Top 15 AMR Gene Families", color="#3B82F6"
            ),
            use_container_width=True,
        )
    with c4:
        cls_top = top_counts(df, "drug_class", top_n=15)
        st.plotly_chart(
            build_horizontal_bar_chart(
                cls_top, "drug_class", "Antimicrobial Drug-Class Distribution", color="#0EA5E9"
            ),
            use_container_width=True,
        )

    # Core / Accessory Classification
    st.subheader("Operational Core & Accessory Gene Profiles")
    st.caption(
        "These thresholds are operational definitions for this cohort analysis, "
        "not universal biological definitions."
    )
    t1, t2 = st.columns(2)
    with t1:
        core_th = st.slider("Core Threshold (%)", min_value=50.0, max_value=100.0, value=95.0, step=1.0)
    with t2:
        inter_th = st.slider("Intermediate Threshold (%)", min_value=1.0, max_value=49.0, value=10.0, step=1.0)

    core_acc = classify_core_accessory(
        prev_df, core_threshold=core_th, intermediate_threshold=inter_th
    )
    cat_counts = core_acc["gene_category"].value_counts().reset_index()
    cat_counts.columns = ["gene_category", "count"]
    cc1, cc2 = st.columns([1, 2])
    with cc1:
        st.plotly_chart(
            build_donut_chart(cat_counts, "gene_category", "Operational Gene Categories"),
            use_container_width=True,
        )
    with cc2:
        st.dataframe(core_acc, use_container_width=True, hide_index=True)

    # Co-occurrence Network
    st.subheader("Sample-Level Gene Co-occurrence Network")
    st.info(
        "Statistical co-occurrence does not establish biological interaction, "
        "physical plasmid linkage, or causality."
    )
    n1, n2, n3, n4 = st.columns(4)
    with n1:
        min_prev = st.slider("Min Gene Prevalence (%)", 1.0, 25.0, 5.0, 1.0)
    with n2:
        min_sh = st.slider("Min Shared Isolates", 2, 50, 5, 1)
    with n3:
        min_jac = st.slider("Min Jaccard", 0.0, 1.0, 0.0, 0.05)
    with n4:
        alpha = st.selectbox("BH FDR Alpha", options=[0.05, 0.01, 0.10, 1.0], index=0)

    net = compute_matrix_cooccurrence(
        matrix_df,
        prev_df,
        min_prevalence_pct=min_prev,
        min_shared_isolates=min_sh,
        min_jaccard=min_jac,
        alpha=alpha,
        run_fisher=True,
    )
    ns = net["summary"]
    ts = net.get("testing_stats", {})
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Nodes", ns["num_nodes"])
    m2.metric("Edges (Filtered)", ns["num_edges"])
    m3.metric("Density", ns["density"])
    m4.metric("Components", ns["connected_components"])
    if ts:
        st.caption(
            f"Complete-family BH correction: {ts.get('total_hypotheses_tested', 0)} pairs tested, "
            f"{ts.get('significant_before_display_filters', 0)} significant (q <= {alpha}) before display filters, "
            f"{ts.get('retained_after_fdr_and_display_filters', ns['num_edges'])} retained after min_shared >= {min_sh}."
        )

    if ns["num_nodes"] > 0:
        st.plotly_chart(
            build_network_graph_figure(net["graph"], title="E. coli Cohort Co-occurrence Network"),
            use_container_width=True,
        )

    # Metadata & Sensitivity Analysis
    st.subheader("Exploratory Sensitivity & Metadata Checks")
    sens = run_sensitivity_analyses(df, matrix_df)
    s1, s2 = st.columns(2)
    with s1:
        st.markdown("**Prevalence Cutoff Sensitivity (1%, 5%, 10%)**")
        st.dataframe(sens["prevalence_cutoffs"], use_container_width=True, hide_index=True)
        st.markdown("**Reference DB Version Sensitivity**")
        st.dataframe(sens["refgene_db_versions"], use_container_width=True, hide_index=True)
    with s2:
        st.markdown("**Shared-Isolate Threshold Sensitivity**")
        st.dataframe(sens["shared_isolate_cutoffs"], use_container_width=True, hide_index=True)
        country_prev = compute_metadata_prevalence(df, "country", min_group_isolates=15, top_n_genes=5)
        if not country_prev.empty:
            st.markdown("**Top Gene Prevalence in Countries with >=15 Isolates**")
            st.dataframe(country_prev.head(15), use_container_width=True, hide_index=True)

    # Downloads
    st.subheader("Download Analysis Tables")
    d1, d2, d3, d4 = st.columns(4)
    with d1:
        st.download_button(
            "Gene Prevalence (TSV)",
            data=prev_df.to_csv(sep="\t", index=False).encode("utf-8"),
            file_name="ecoli_v2_gene_prevalence.tsv",
            mime="text/tab-separated-values",
        )
    with d2:
        st.download_button(
            "Core/Accessory (TSV)",
            data=core_acc.to_csv(sep="\t", index=False).encode("utf-8"),
            file_name="ecoli_v2_core_accessory_genes.tsv",
            mime="text/tab-separated-values",
        )
    with d3:
        st.download_button(
            "Network Edges (TSV)",
            data=net["edges"].to_csv(sep="\t", index=False).encode("utf-8"),
            file_name="ecoli_v2_cooccurrence_edges.tsv",
            mime="text/tab-separated-values",
        )
    with d4:
        st.download_button(
            "Network Nodes (TSV)",
            data=net["nodes"].to_csv(sep="\t", index=False).encode("utf-8"),
            file_name="ecoli_v2_network_nodes.tsv",
            mime="text/tab-separated-values",
        )

    # Phase 2.2: Biological Interpretation & Robustness Subsection
    st.divider()
    st.subheader("Phase 2.2: Acquired AMR Diversity, Stratified Networks & Robustness")
    st.caption(
        "Separates acquired AMR genes from intrinsic plus-scope determinants and "
        "point mutations, with complete-family BH correction and sensitivity checks."
    )

    all_ids = sorted(df["sample_id"].dropna().astype(str).unique().tolist())
    acq = analyze_acquired_diversity(df, det_class, all_isolate_ids=all_ids)
    acq_sum = acq["summary"]
    class_df = analyze_antimicrobial_classes(acq["acquired_df"], total_isolates=len(all_ids))

    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Unique Acquired Genes", acq_sum["unique_acquired_genes"])
    a2.metric("Acquired Gene Families", acq_sum["unique_acquired_families"])
    a3.metric("Isolates w/ >=1 Acquired Gene", acq_sum["isolates_with_acquired_gene"])
    a4.metric("Median Acquired Richness", acq_sum["richness_stats"].get("median", 0))

    b1, b2 = st.columns(2)
    with b1:
        if not acq["gene_prevalence"].empty:
            top_acq = acq["gene_prevalence"].head(15).rename(columns={"prevalence_pct": "count"})
            st.plotly_chart(
                build_horizontal_bar_chart(
                    top_acq, "gene_symbol", "Top 15 Acquired AMR Genes (%)"
                ).update_layout(xaxis_title="Isolate Prevalence (%)"),
                use_container_width=True,
            )
    with b2:
        if not class_df.empty:
            top_cls = class_df.head(12).rename(columns={"isolate_prevalence_pct": "count"})
            st.plotly_chart(
                build_horizontal_bar_chart(
                    top_cls,
                    "drug_class",
                    "Acquired AMR Classes (% Isolates)",
                    color="#14B8A6",
                ).update_layout(xaxis_title="Isolates Carrying >=1 Gene (%)"),
                use_container_width=True,
            )

    strat = build_stratified_networks(matrix_df, det_class, prev_df)
    st.markdown("**Separate Co-occurrence Networks (A: Acquired, B: Acquired+Intrinsic, C: Mutations)**")
    st.dataframe(strat["summary_table"], use_container_width=True, hide_index=True)

    ver_sens = analyze_reference_version_sensitivity(df, det_class)
    st.markdown("**Reference-Version Sensitivity**")
    st.dataframe(ver_sens, use_container_width=True, hide_index=True)

    acq_cols = [
        c
        for c in matrix_df.columns
        if c in set(det_class.loc[det_class["determinant_category"] == "Acquired antimicrobial resistance gene", "gene_symbol"])
    ]
    if acq_cols:
        thresh_df, grid_edges = run_acquired_threshold_sensitivity(
            matrix_df[acq_cols], acq["gene_prevalence"]
        )
        net_a = strat["networks"]["Network A: Acquired AMR Genes Only"]
        robust_df = identify_robust_acquired_associations(
            net_a["edges"], acq["gene_prevalence"], grid_edges, top_n=15
        )
        r1, r2 = st.columns(2)
        with r1:
            st.markdown("**Acquired Network Threshold Sensitivity**")
            st.dataframe(thresh_df, use_container_width=True, hide_index=True)
        with r2:
            st.markdown("**Top Acquired Associations & Sensitivity Persistence**")
            st.dataframe(robust_df, use_container_width=True, hide_index=True)

    st.warning(
        "Interpretation Caution: Genotypic detections do not confirm phenotypic resistance, "
        "and co-occurrence across isolates does not establish plasmid localization, physical "
        "genetic linkage, or causality."
    )

    # Phase 2.3: Population Structure, Metadata Bias & Epidemiological Robustness
    st.divider()
    st.subheader("Phase 2.3: Population Structure, Metadata Bias & Stratified Robustness")
    st.caption(
        "Exploratory audit of geographic, temporal, and isolation-source coverage, "
        "metadata missingness, and stratified stability of acquired-gene associations."
    )

    p23_dir = Path("data/processed/ecoli_500_v2/analysis/phase2_3")
    if (p23_dir / "metadata_completeness.tsv").is_file():
        comp_df = pd.read_csv(p23_dir / "metadata_completeness.tsv", sep="\t")
        geo_sum_df = pd.read_csv(p23_dir / "geographic_summary.tsv", sep="\t")
        time_sum_df = pd.read_csv(p23_dir / "temporal_summary.tsv", sep="\t")
        src_sum_df = pd.read_csv(p23_dir / "isolation_source_summary.tsv", sep="\t")
        strat_assoc_df = pd.read_csv(p23_dir / "stratified_associations.tsv", sep="\t")
    else:
        p23_res = run_phase2_3_pipeline()
        comp_df = p23_res["metadata_audit"]["field_completeness"]
        geo_sum_df = p23_res["geographic_summary"]
        time_sum_df = p23_res["temporal_summary"]
        src_sum_df = p23_res["source_summary"]
        strat_assoc_df = p23_res["stratified_associations"]

    m_col1, m_col2 = st.columns(2)
    with m_col1:
        st.markdown("**Metadata Completeness (N = 500 Isolates)**")
        st.dataframe(comp_df, use_container_width=True, hide_index=True)
    with m_col2:
        st.markdown("**Conservative Isolation-Source Categories**")
        st.dataframe(src_sum_df, use_container_width=True, hide_index=True)

    g_col1, g_col2 = st.columns(2)
    with g_col1:
        st.markdown("**Geographic Coverage (Eligible Comparison >= 15 Isolates)**")
        st.dataframe(geo_sum_df.head(15), use_container_width=True, hide_index=True)
    with g_col2:
        st.markdown("**Temporal Bin Coverage (1980–2026)**")
        st.dataframe(time_sum_df, use_container_width=True, hide_index=True)

    if not strat_assoc_df.empty:
        st.markdown("**Stratified Co-occurrence Robustness (Strata with n >= 50 Isolates)**")
        st.dataframe(strat_assoc_df, use_container_width=True, hide_index=True)

    st.info(
        "Epidemiological Scope Notice: Country and temporal differences reflect NCBI "
        "surveillance and research submission biases rather than population-representative "
        "rates, transmission, or causality."
    )
