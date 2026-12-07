"""Research report assembly and reproducibility metadata for ResistAI."""

from __future__ import annotations

import platform
from datetime import datetime, timezone
from typing import Any

import importlib
import matplotlib
import networkx as nx
import numpy as np
import pandas as pd
import scipy

from src.analytics.cooccurrence import build_cooccurrence_network
from src.analytics.resistance_profile import summarize_resistance_profiles
from src.analytics.species_compare import compare_species
from src.analytics.summary import (
    assess_dataset_eligibility,
    compute_overview_metrics,
    filter_amr_records,
    top_counts,
)
from src.analytics.surveillance import summarize_surveillance
from src.schema import Provenance

RESISTAI_VERSION = "0.5.0"

REPORT_TYPES: tuple[str, ...] = (
    "Dataset Summary Report",
    "Gene Exploration Report",
    "Resistance Profile Report",
    "Species Comparison Report",
    "Gene Co-occurrence Network Report",
    "Genomic Surveillance Report",
)

CORE_REFERENCES: list[str] = [
    "Feldgarden M, et al. (2019). Validating the AMRFinder tool and resistance gene database. Antimicrob Agents Chemother, 63(11):e00483-19. PMID: 31427293.",
    "Feldgarden M, et al. (2021). AMRFinderPlus and the Reference Gene Catalog. Sci Rep, 11(1):12728. doi:10.1038/s41598-021-91456-0.",
    "Alcock BP, et al. (2023). CARD 2023: expanded curation, support for machine learning, and resistome prediction. Nucleic Acids Res, 51(D1):D690-D699. doi:10.1093/nar/gkac920.",
]

STATISTICAL_REFERENCES: list[str] = [
    "Jaccard P (1912). The distribution of the flora in the alpine zone. New Phytologist, 11(2):37-50. doi:10.1111/j.1469-8137.1912.tb05611.x.",
    "Yule GU (1912). On the methods of measuring association between two attributes. J R Stat Soc, 75(6):579-652.",
    "Fisher RA (1922). On the interpretation of chi2 from contingency tables, and the calculation of P. J R Stat Soc, 85(1):87-94.",
    "Benjamini Y, Hochberg Y (1995). Controlling the false discovery rate: a practical and powerful approach to multiple testing. J R Stat Soc B, 57(1):289-300.",
    "Hagberg AA, Schult DA, Swart PJ (2008). Exploring network structure, dynamics, and function using NetworkX. SciPy Proceedings, 11-15.",
]


def _opt_pkg_version(module_name: str) -> str:
    try:
        mod = importlib.import_module(module_name)
        return str(getattr(mod, "__version__", "Unavailable"))
    except ImportError:
        return "Unavailable"


def get_environment_versions() -> dict[str, str]:
    """Return verified runtime library versions from the active Python environment."""
    return {
        "python": platform.python_version(),
        "streamlit": _opt_pkg_version("streamlit"),
        "pandas": getattr(pd, "__version__", "Unavailable"),
        "numpy": getattr(np, "__version__", "Unavailable"),
        "plotly": _opt_pkg_version("plotly"),
        "networkx": getattr(nx, "__version__", "Unavailable"),
        "scipy": getattr(scipy, "__version__", "Unavailable"),
        "matplotlib": getattr(matplotlib, "__version__", "Unavailable"),
        "openpyxl": _opt_pkg_version("openpyxl"),
        "biopython": _opt_pkg_version("Bio"),
    }


def collect_reproducibility_metadata(
    df: pd.DataFrame | None,
    metadata: dict[str, Any],
    report_type: str,
    *,
    filters: dict[str, Any] | None = None,
    statistical_methods: list[str] | None = None,
    threshold_settings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a structured reproducibility summary for every generated report."""
    dataset_id = str(metadata.get("dataset_id") or "Unavailable")
    provenance = str(metadata.get("provenance") or "Unavailable")
    source_file = str(
        metadata.get("original_filename")
        or metadata.get("file_path")
        or (df["source_file"].iloc[0] if df is not None and not df.empty and "source_file" in df.columns else "Unavailable")
    )
    record_count = int(len(df)) if df is not None else 0
    sample_count = (
        int(df["sample_id"].dropna().nunique())
        if df is not None and not df.empty and "sample_id" in df.columns
        else 0
    )
    random_seed = (
        "42"
        if dataset_id == "synthetic_amr_cohort" or provenance == Provenance.SYNTHETIC.value
        else "N/A"
    )

    return {
        "resistai_version": RESISTAI_VERSION,
        "dataset_id": dataset_id,
        "dataset_name": str(metadata.get("dataset_name") or dataset_id),
        "provenance": provenance,
        "source": str(metadata.get("source") or "Unavailable"),
        "source_filename": source_file,
        "tool_version": str(metadata.get("tool_version") or "Unavailable"),
        "record_count": record_count,
        "sample_count": sample_count,
        "analysis_type": report_type,
        "filters_applied": filters or {"status": "None"},
        "statistical_methods": statistical_methods or ["Descriptive frequency aggregation"],
        "threshold_settings": threshold_settings or {"status": "Default"},
        "random_seed": random_seed,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "environment_versions": get_environment_versions(),
        "data_dependency_note": (
            "All reported metrics depend strictly on the supplied input dataset, "
            "upstream detection parameters, and annotation completeness."
        ),
    }


def generate_report_bundle(
    df: pd.DataFrame | None,
    metadata: dict[str, Any],
    report_type: str,
    *,
    validation: Any = None,
    filters: dict[str, Any] | None = None,
    network_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble a complete, provenance-tagged report bundle for UI, PDF, and XLSX export."""
    if report_type not in REPORT_TYPES:
        raise ValueError(
            f"Unsupported report type '{report_type}'. Expected one of: {', '.join(REPORT_TYPES)}."
        )

    filters = filters or {}
    network_params = network_params or {}
    provenance = str(metadata.get("provenance") or Provenance.PUBLISHED.value)

    if df is None or df.empty:
        repro = collect_reproducibility_metadata(df, metadata, report_type, filters=filters)
        return {
            "report_type": report_type,
            "is_empty": True,
            "eligible": False,
            "reproducibility": repro,
            "metrics": compute_overview_metrics(df),
            "tables": {},
            "charts_data": {},
            "summary_bullets": ["The selected dataset contains 0 records."],
            "methodology": ["No analytical calculations were executed on an empty dataset."],
            "limitations": [
                "Dataset is empty; no records available for analysis.",
                repro["data_dependency_note"],
            ],
            "disclaimer": (
                "Genotypic AMR detections do not confirm phenotypic antibiotic resistance "
                "or clinical treatment efficacy."
            ),
            "references": CORE_REFERENCES,
        }

    metrics = compute_overview_metrics(df)
    elig = assess_dataset_eligibility(df)
    tables: dict[str, pd.DataFrame] = {}
    charts_data: dict[str, pd.DataFrame] = {}
    summary_bullets: list[str] = [
        f"Dataset contains {metrics['total_records']} detection record(s) across {metrics['unique_genes']} unique gene(s) and {metrics['unique_contigs']} contig(s).",
        f"Data provenance: {provenance}.",
    ]
    if metrics["has_multi_sample"]:
        summary_bullets.append(
            f"Multi-sample dataset covering {metrics['unique_samples']} unique sample identifier(s)."
        )
    else:
        summary_bullets.append(
            "Single-fixture or single-sample dataset; sample-level prevalence is omitted."
        )

    methods: list[str] = []
    thresholds: dict[str, Any] = {"status": "Default"}
    limitations: list[str] = []
    if metadata.get("limitations"):
        limitations.append(str(metadata["limitations"]))
    if provenance == Provenance.SYNTHETIC.value:
        limitations.append(
            "SYNTHETIC DATA: Records were artificially generated (seed=42) for software testing and demonstration only."
        )
    if validation is not None and getattr(validation, "warnings", None):
        limitations.append(
            f"Validation reported {len(validation.warnings)} warning(s) without discarding records."
        )

    references = list(CORE_REFERENCES)
    eligible = True

    if report_type == "Dataset Summary Report":
        methods = [
            "Canonical schema normalization via ResistAI parsers.",
            "Descriptive counts of genes, contigs, drug classes, and alignment identity/coverage.",
        ]
        top_genes = top_counts(df, "gene_symbol", top_n=15)
        top_classes = top_counts(df, "drug_class", top_n=15)
        tables["Gene Summary"] = top_genes
        tables["Resistance Profiles"] = top_classes
        tables["Normalized Records"] = df.copy()
        charts_data["top_genes"] = top_genes
        charts_data["top_classes"] = top_classes

    elif report_type == "Gene Exploration Report":
        search_gene = str(filters.get("search_gene", ""))
        filtered = filter_amr_records(
            df,
            search_gene=search_gene,
            drug_classes=filters.get("drug_classes"),
            gene_families=filters.get("gene_families"),
        )
        methods = [
            "Case-insensitive substring matching and multi-attribute filtering on canonical AMR records."
        ]
        gene_summary = top_counts(filtered, "gene_symbol", top_n=25)
        tables["Gene Summary"] = gene_summary
        tables["Normalized Records"] = filtered
        charts_data["top_genes"] = gene_summary
        summary_bullets.append(
            f"Filtered view returned {len(filtered)} record(s) across {filtered['gene_symbol'].nunique() if not filtered.empty else 0} unique gene(s)."
        )

    elif report_type == "Resistance Profile Report":
        prof = summarize_resistance_profiles(
            df,
            drug_classes=filters.get("drug_classes"),
            mechanisms=filters.get("mechanisms"),
            gene_families=filters.get("gene_families"),
        )
        methods = [
            "Aggregation of genotypic detections by antimicrobial drug class, resistance mechanism, gene family, and detection method."
        ]
        for label, key in (
            ("Drug Class Summary", "by_drug_class"),
            ("Mechanism Summary", "by_mechanism"),
            ("Gene Family Summary", "by_gene_family"),
            ("Detection Method Summary", "by_detection_method"),
        ):
            if not prof[key].empty:
                tables[label] = prof[key]
        tables["Normalized Records"] = prof["filtered"]
        charts_data["top_classes"] = prof["by_drug_class"]
        charts_data["top_families"] = prof["by_gene_family"]

    elif report_type == "Species Comparison Report":
        sp_res = compare_species(
            df,
            species_list=filters.get("species_list"),
            drug_classes=filters.get("drug_classes"),
        )
        eligible = bool(sp_res["eligible"])
        if not eligible:
            limitations.append(sp_res["reason"])
            summary_bullets.append(f"Species comparison ineligible: {sp_res['reason']}")
        else:
            methods = [
                "Cross-species grouping of detection records, unique genes, gene families, and drug classes.",
                "Sample-aware gene prevalence (%) computed only when multiple unique sample IDs exist.",
            ]
            tables["Species Comparison"] = sp_res["species_summary"]
            tables["Gene Summary"] = sp_res["top_genes_by_species"]
            tables["Normalized Records"] = sp_res["filtered"]
            charts_data["species_summary"] = sp_res["species_summary"]

    elif report_type == "Gene Co-occurrence Network Report":
        co_elig = elig["gene_cooccurrence"]
        eligible = bool(co_elig["eligible"])
        if not eligible:
            limitations.append(co_elig["reason"])
            summary_bullets.append(f"Co-occurrence network ineligible: {co_elig['reason']}")
        else:
            min_shared = int(network_params.get("min_shared_samples", 2))
            min_jaccard = float(network_params.get("min_jaccard", 0.2))
            min_abs_phi = float(network_params.get("min_abs_phi", 0.0))
            method = str(network_params.get("association_method", "Jaccard"))
            max_genes = int(network_params.get("max_genes", 40))
            run_fisher = bool(network_params.get("run_fisher", True))

            thresholds = {
                "min_shared_samples": min_shared,
                "min_jaccard": min_jaccard,
                "min_abs_phi": min_abs_phi,
                "association_method": method,
                "max_genes": max_genes,
                "fisher_exact_and_bh_fdr": run_fisher,
            }
            methods = [
                "Binary sample-by-gene presence/absence matrix (intra-sample duplicates collapsed).",
                "Pairwise Jaccard similarity and phi correlation (zero-variance genes excluded from phi).",
            ]
            if run_fisher:
                methods.append(
                    "Two-sided Fisher's exact test with Benjamini-Hochberg FDR (q-value) adjustment."
                )
            references.extend(STATISTICAL_REFERENCES)

            net = build_cooccurrence_network(
                df,
                min_shared_samples=min_shared,
                min_jaccard=min_jaccard,
                min_abs_phi=min_abs_phi,
                association_method=method,
                max_genes=max_genes,
                run_fisher=run_fisher,
            )
            ns = net["summary"]
            summary_bullets.append(
                f"Network built from {ns['num_samples']} samples: {ns['num_genes']} nodes, "
                f"{ns['num_edges']} edges, density={ns['density']}, components={ns['connected_components']}."
            )
            tables["Network Nodes"] = net["nodes"]
            tables["Network Edges"] = net["edges"]
            charts_data["network_nodes"] = net["nodes"]
            limitations.append(
                "Co-occurrence reflects statistical association across samples only; it does not establish biological interaction or physical linkage."
            )

    elif report_type == "Genomic Surveillance Report":
        temp_ok = elig["temporal_surveillance"]["eligible"]
        geo_ok = elig["geographic_surveillance"]["eligible"]
        eligible = temp_ok or geo_ok
        if not eligible:
            limitations.append(
                "Surveillance report unavailable: neither collection_year nor location metadata is populated."
            )
            summary_bullets.append(limitations[-1])
        else:
            surv = summarize_surveillance(
                df,
                species_list=filters.get("species_list"),
                years=filters.get("years"),
                locations=filters.get("locations"),
                drug_classes=filters.get("drug_classes"),
            )
            methods = [
                "Exploratory aggregation of unique sample counts and detection-record counts across collection years, locations, and species."
            ]
            if not surv["by_year"].empty:
                tables["Surveillance By Year"] = surv["by_year"]
                charts_data["by_year"] = surv["by_year"]
            if not surv["by_location"].empty:
                tables["Surveillance By Location"] = surv["by_location"]
                charts_data["by_location"] = surv["by_location"]
            if not surv["by_species"].empty:
                tables["Surveillance By Species"] = surv["by_species"]
            tables["Normalized Records"] = surv["filtered"]
            limitations.append(
                "Exploratory metadata summary only; does not imply population representativeness or outbreak prediction."
            )

    repro = collect_reproducibility_metadata(
        df,
        metadata,
        report_type,
        filters=filters,
        statistical_methods=methods or ["Descriptive aggregation"],
        threshold_settings=thresholds,
    )

    return {
        "report_type": report_type,
        "is_empty": False,
        "eligible": eligible,
        "reproducibility": repro,
        "metrics": metrics,
        "tables": tables,
        "charts_data": charts_data,
        "summary_bullets": summary_bullets,
        "methodology": methods,
        "limitations": limitations or [repro["data_dependency_note"]],
        "disclaimer": (
            "Scientific Disclaimer: Genotypic AMR gene detections reflect sequence homology "
            "or curated mutations in the supplied dataset. They do not confirm phenotypic "
            "antimicrobial susceptibility or guide clinical treatment."
        ),
        "references": references,
    }
