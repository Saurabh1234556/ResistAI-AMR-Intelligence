"""Phase 2.3: Population structure, metadata bias, and epidemiological robustness audit."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.analytics.biological_interpretation import ACQUIRED_CAT, filter_detections_by_category
from src.analytics.cooccurrence import compute_cooccurrence_edges
from src.reporting.report_generator import get_environment_versions

_MISSING_SOURCE_TOKENS = {"", "na", "null", "none", "not provided", "not collected", "missing", "unknown"}

_CLINICAL_TERMS = {
    "human", "clinical", "urine", "blood", "blood culture", "stool",
    "rectal swab", "wound", "sputum", "abscess", "csf", "throat",
}
_FOOD_TERMS = {
    "chicken thighs", "ground turkey", "ground beef", "pork", "beef",
    "retail meat", "turkey", "meat",
}
_ANIMAL_TERMS = {
    "cattle manure", "cattle", "animal-swine-market swine", "swine",
    "pig", "chicken", "avian", "bovine", "calf", "cow", "dog", "cat",
}
_ENV_TERMS = {
    "water", "wastewater", "sewage", "soil", "sediment", "river", "effluent",
}


def wilson_ci(successes: int, total: int, z: float = 1.959964) -> tuple[float, float]:
    """Compute 95% Wilson score confidence interval (in %) for a proportion."""
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    denom = 1.0 + (z ** 2) / total
    center = (p + (z ** 2) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z ** 2) / (4.0 * total)) / total)) / denom
    return (round(max(0.0, center - half) * 100.0, 2), round(min(1.0, center + half) * 100.0, 2))


def normalize_isolation_source(raw_val: Any) -> str:
    """Conservatively normalize isolation_source without guessing ambiguous labels."""
    if raw_val is None or pd.isna(raw_val):
        return "Missing / Not Provided"
    s = str(raw_val).strip()
    low = s.lower()
    if low in _MISSING_SOURCE_TOKENS:
        return "Missing / Not Provided"
    if low in _CLINICAL_TERMS or low.startswith("human "):
        return "Human / Clinical Specimen"
    if low in _FOOD_TERMS:
        return "Food / Retail Meat"
    if low in _ANIMAL_TERMS:
        return "Animal / Livestock"
    if low in _ENV_TERMS:
        return "Environmental / Water"
    return "Ambiguous / Other"


def assign_time_bin(year_val: Any) -> str:
    """Assign an isolate collection year to a transparent observed time bin."""
    if year_val is None or pd.isna(year_val):
        return "Missing"
    try:
        yr = int(float(year_val))
    except (TypeError, ValueError):
        return "Missing"
    if yr <= 2015:
        return "1980-2015"
    if yr <= 2018:
        return "2016-2018"
    if yr <= 2021:
        return "2019-2021"
    return "2022-2026"


def audit_isolate_metadata(isolates_df: pd.DataFrame) -> dict[str, Any]:
    """Audit completeness, missingness combinations, and distributions of isolates.tsv."""
    n = len(isolates_df)
    if n == 0:
        return {"total_isolates": 0, "field_completeness": pd.DataFrame(), "missing_patterns": pd.DataFrame()}

    fields = [
        "collection_year",
        "country",
        "location",
        "isolation_source",
        "assembly_accession",
        "biosample_accession",
        "amrfinderplus_version",
        "refgene_db_version",
    ]

    comp_rows = []
    for col in fields:
        if col not in isolates_df.columns:
            pop = 0
        else:
            s = isolates_df[col].replace({"NA": pd.NA, "NULL": pd.NA, "": pd.NA})
            pop = int(s.notna().sum())
        miss = n - pop
        comp_rows.append(
            {
                "field": col,
                "populated_count": pop,
                "missing_count": miss,
                "populated_pct": round(pop / n * 100.0, 2),
                "missing_pct": round(miss / n * 100.0, 2),
            }
        )

    # Missingness pattern combinations across 4 key metadata columns
    key_cols = ["collection_year", "country", "isolation_source", "assembly_accession"]
    flags = pd.DataFrame(index=isolates_df.index)
    for col in key_cols:
        s = isolates_df[col].replace({"NA": pd.NA, "NULL": pd.NA, "": pd.NA})
        flags[col] = s.notna().map({True: "Present", False: "Missing"})

    patterns = (
        flags.groupby(key_cols)
        .size()
        .reset_index(name="isolate_count")
        .sort_values("isolate_count", ascending=False)
        .reset_index(drop=True)
    )
    patterns["pct_of_cohort"] = (patterns["isolate_count"] / n * 100.0).round(2)

    return {
        "total_isolates": n,
        "field_completeness": pd.DataFrame(comp_rows),
        "missing_patterns": patterns,
    }


def _stratified_acquired_summary(
    isolates_df: pd.DataFrame,
    acq_df: pd.DataFrame,
    group_col: str,
    *,
    min_group_size: int = 15,
    top_genes: list[str] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute per-stratum isolate counts, acquired richness, and top-gene prevalence with 95% CI."""
    if isolates_df.empty or group_col not in isolates_df.columns:
        return pd.DataFrame(), pd.DataFrame()

    iso_clean = isolates_df.copy()
    iso_clean[group_col] = iso_clean[group_col].replace({"NA": pd.NA, "NULL": pd.NA, "": pd.NA}).fillna("Missing")

    acq_counts = (
        acq_df.drop_duplicates(["sample_id", "gene_symbol"])
        .groupby("sample_id")
        .size()
        .rename("acquired_gene_count")
    )
    iso_clean["acquired_gene_count"] = iso_clean["sample_id"].map(acq_counts).fillna(0).astype(int)
    iso_clean["has_acquired_gene"] = (iso_clean["acquired_gene_count"] > 0).astype(int)

    summary = (
        iso_clean.groupby(group_col)
        .agg(
            isolate_count=("sample_id", "nunique"),
            isolates_with_acquired=("has_acquired_gene", "sum"),
            median_acquired_richness=("acquired_gene_count", "median"),
            mean_acquired_richness=("acquired_gene_count", "mean"),
        )
        .reset_index()
    )
    summary["mean_acquired_richness"] = summary["mean_acquired_richness"].round(2)
    summary["pct_with_acquired"] = (
        summary["isolates_with_acquired"] / summary["isolate_count"] * 100.0
    ).round(2)
    summary["eligible_for_comparison"] = (
        (summary["isolate_count"] >= min_group_size) & (summary[group_col] != "Missing")
    )
    summary = summary.sort_values("isolate_count", ascending=False).reset_index(drop=True)

    # Top acquired gene prevalence in eligible strata only
    eligible_groups = summary.loc[summary["eligible_for_comparison"], group_col].tolist()
    if not eligible_groups or acq_df.empty:
        return summary, pd.DataFrame()

    if top_genes is None:
        top_genes = (
            acq_df.drop_duplicates(["sample_id", "gene_symbol"])["gene_symbol"]
            .value_counts()
            .head(8)
            .index.tolist()
        )

    iso_map = dict(zip(iso_clean["sample_id"], iso_clean[group_col]))
    acq_sub = acq_df[acq_df["gene_symbol"].isin(top_genes)].drop_duplicates(["sample_id", "gene_symbol"]).copy()
    acq_sub[group_col] = acq_sub["sample_id"].map(iso_map)
    acq_sub = acq_sub[acq_sub[group_col].isin(eligible_groups)]

    group_denoms = dict(zip(summary[group_col], summary["isolate_count"]))
    prev_rows = []
    for grp_val in eligible_groups:
        denom = int(group_denoms[grp_val])
        grp_acq = acq_sub[acq_sub[group_col] == grp_val]
        counts = grp_acq["gene_symbol"].value_counts().to_dict()
        for g in top_genes:
            cnt = int(counts.get(g, 0))
            ci_lo, ci_hi = wilson_ci(cnt, denom)
            prev_rows.append(
                {
                    group_col: grp_val,
                    "gene_symbol": g,
                    "isolate_count": cnt,
                    "denominator_isolates": denom,
                    "prevalence_pct": round(cnt / denom * 100.0, 2),
                    "ci95_low_pct": ci_lo,
                    "ci95_high_pct": ci_hi,
                }
            )

    return summary, pd.DataFrame(prev_rows)


def evaluate_stratified_associations(
    isolates_df: pd.DataFrame,
    acq_matrix: pd.DataFrame,
    *,
    strata_col: str,
    min_stratum_size: int = 50,
    min_stratum_prevalence_pct: float = 5.0,
    pairs: list[tuple[str, str]] | None = None,
) -> pd.DataFrame:
    """Evaluate acquired-gene pair associations with complete-family BH correction per stratum."""
    if isolates_df.empty or acq_matrix.empty:
        return pd.DataFrame()

    if pairs is None:
        pairs = [
            ("mph(A)", "mrx(A)"),
            ("aph(3'')-Ib", "aph(6)-Id"),
            ("aadA5", "dfrA17"),
            ("aph(3'')-Ib", "sul2"),
        ]

    iso = isolates_df.copy()
    iso[strata_col] = iso[strata_col].replace({"NA": pd.NA, "NULL": pd.NA, "": pd.NA}).fillna("Missing")
    counts = iso[strata_col].value_counts()
    large_strata = [s for s, cnt in counts.items() if cnt >= min_stratum_size and s != "Missing"]

    rows = []
    for stratum in large_strata:
        s_ids = iso.loc[iso[strata_col] == stratum, "sample_id"].astype(str).tolist()
        sub_mat = acq_matrix.loc[acq_matrix.index.isin(s_ids)]
        n = int(len(sub_mat))
        if n < 2:
            continue

        # Complete eligible hypothesis family within this stratum (>= min_stratum_prevalence_pct)
        gene_prev = (sub_mat > 0).sum(axis=0) / n * 100.0
        elig_genes = list(gene_prev[gene_prev >= min_stratum_prevalence_pct].index)
        # Ensure target pair genes are included if present in stratum
        for ga, gb in pairs:
            for g in (ga, gb):
                if g in sub_mat.columns and g not in elig_genes and (sub_mat[g] > 0).sum() > 0:
                    elig_genes.append(g)

        if len(elig_genes) < 2:
            continue

        all_edges = compute_cooccurrence_edges(
            sub_mat[elig_genes],
            min_shared_samples=0,
            min_jaccard=0.0,
            run_fisher=True,
            fdr_alpha=0.05,
        )
        tstats = all_edges.attrs.get("testing_stats", {})
        tested_pairs = int(tstats.get("total_hypotheses_tested", len(all_edges)))

        edge_lookup: dict[tuple[str, str], pd.Series] = {}
        for _, erow in all_edges.iterrows():
            key = tuple(sorted((str(erow["gene_a"]), str(erow["gene_b"]))))
            edge_lookup[key] = erow

        for ga, gb in pairs:
            key = tuple(sorted((ga, gb)))
            erow = edge_lookup.get(key)
            if erow is None:
                continue
            xa = (sub_mat[ga].to_numpy() > 0).astype(int)
            xb = (sub_mat[gb].to_numpy() > 0).astype(int)
            a = int(((xa == 1) & (xb == 1)).sum())
            b = int(((xa == 1) & (xb == 0)).sum())
            c = int(((xa == 0) & (xb == 1)).sum())
            d = int(((xa == 0) & (xb == 0)).sum())
            rows.append(
                {
                    "stratum_type": strata_col,
                    "stratum_value": stratum,
                    "n_isolates": n,
                    "stratum_eligible_genes": len(elig_genes),
                    "stratum_tested_pairs": tested_pairs,
                    "gene_a": ga,
                    "gene_b": gb,
                    "shared_isolates": a,
                    "gene_a_only": b,
                    "gene_b_only": c,
                    "neither": d,
                    "jaccard": float(erow["jaccard"]),
                    "phi": None if pd.isna(erow["phi"]) else float(erow["phi"]),
                    "fisher_p_value": float(erow["p_value"]),
                    "bh_q_value": float(erow["q_value"]),
                }
            )
    return pd.DataFrame(rows)


def _save_phase2_3_figures(
    fig_dir: Path,
    geo_sum: pd.DataFrame,
    time_sum: pd.DataFrame,
    src_sum: pd.DataFrame,
) -> list[Path]:
    fig_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    if not geo_sum.empty:
        top_g = geo_sum.head(12).sort_values("isolate_count", ascending=True)
        fig, ax = plt.subplots(figsize=(8.2, 5.0))
        ax.barh(top_g["country"], top_g["isolate_count"], color="#0891B2")
        ax.set_xlabel("Isolate Count (N = 500 total)")
        ax.set_title("Geographic Distribution of Selected NCBI E. coli Isolates (Top 12)")
        ax.grid(axis="x", linestyle="--", alpha=0.35)
        fig.tight_layout()
        for ext in ("png", "svg"):
            p = fig_dir / f"geographic_isolate_distribution.{ext}"
            fig.savefig(p, dpi=180)
            saved.append(p)
        plt.close(fig)

    if not time_sum.empty:
        order = ["1980-2015", "2016-2018", "2019-2021", "2022-2026", "Missing"]
        tplot = time_sum.set_index("time_bin").reindex([o for o in order if o in set(time_sum["time_bin"])]).reset_index()
        fig, ax = plt.subplots(figsize=(7.5, 4.5))
        ax.bar(tplot["time_bin"], tplot["isolate_count"], color="#0D9488", label="Total Isolates")
        ax.bar(tplot["time_bin"], tplot["isolates_with_acquired"], color="#38BDF8", alpha=0.85, label="With >=1 Acquired AMR Gene")
        ax.set_ylabel("Isolate Count")
        ax.set_title("Collection-Year Bin Distribution & Acquired AMR Presence")
        ax.legend()
        ax.grid(axis="y", linestyle="--", alpha=0.35)
        fig.tight_layout()
        for ext in ("png", "svg"):
            p = fig_dir / f"temporal_bin_distribution.{ext}"
            fig.savefig(p, dpi=180)
            saved.append(p)
        plt.close(fig)

    if not src_sum.empty:
        splot = src_sum.sort_values("isolate_count", ascending=True)
        fig, ax = plt.subplots(figsize=(7.8, 4.4))
        ax.barh(splot["normalized_source_category"], splot["isolate_count"], color="#3B82F6")
        ax.set_xlabel("Isolate Count")
        ax.set_title("Conservative Isolation-Source Categories (N = 500)")
        ax.grid(axis="x", linestyle="--", alpha=0.35)
        fig.tight_layout()
        for ext in ("png", "svg"):
            p = fig_dir / f"isolation_source_distribution.{ext}"
            fig.savefig(p, dpi=180)
            saved.append(p)
        plt.close(fig)

    return saved


def run_phase2_3_pipeline(
    cohort_dir: str | Path = "data/processed/ecoli_500_v2",
) -> dict[str, Any]:
    """Run Phase 2.3 metadata, geographic, temporal, and stratified robustness audit."""
    from src.data_loader import load_ncbi_ecoli_cohort

    root = Path(cohort_dir)
    out_dir = root / "analysis" / "phase2_3"
    out_dir.mkdir(parents=True, exist_ok=True)

    isolates_df = pd.read_csv(root / "isolates.tsv", sep="\t", dtype=str, keep_default_na=False)
    df, _ = load_ncbi_ecoli_cohort(
        detections_path=root / "amr_detections.tsv",
        isolates_path=root / "isolates.tsv",
    )
    det_class = pd.read_csv(root / "analysis" / "determinant_classification.tsv", sep="\t")
    acq_matrix = pd.read_csv(root / "analysis" / "acquired_gene_matrix.csv", index_col=0)
    manifest = json.loads((root / "cohort_manifest.json").read_text(encoding="utf-8"))

    acq_df = filter_detections_by_category(df, det_class, (ACQUIRED_CAT,))

    # 1. Metadata audit
    meta_audit = audit_isolate_metadata(isolates_df)

    # Add conservative time_bin & normalized_source_category
    iso_enriched = isolates_df.copy()
    iso_enriched["time_bin"] = iso_enriched["collection_year"].replace({"NA": pd.NA, "": pd.NA}).apply(assign_time_bin)
    iso_enriched["normalized_source_category"] = iso_enriched["isolation_source"].apply(normalize_isolation_source)

    # 2. Geographic summary & stratified prevalence (min_group_size = 15)
    geo_sum, geo_prev = _stratified_acquired_summary(iso_enriched, acq_df, "country", min_group_size=15)

    # 3. Temporal summary & stratified prevalence (min_group_size = 15)
    time_sum, time_prev = _stratified_acquired_summary(iso_enriched, acq_df, "time_bin", min_group_size=15)

    # 4. Isolation-source summary & mapping table
    src_sum, src_prev = _stratified_acquired_summary(iso_enriched, acq_df, "normalized_source_category", min_group_size=15)
    src_mapping = (
        iso_enriched.groupby(["isolation_source", "normalized_source_category"])
        .size()
        .reset_index(name="isolate_count")
        .sort_values("isolate_count", ascending=False)
        .reset_index(drop=True)
    )

    # 5. Stratified co-occurrence robustness (strata with n >= 50)
    strat_assoc = pd.concat(
        [
            evaluate_stratified_associations(iso_enriched, acq_matrix, strata_col="country", min_stratum_size=50),
            evaluate_stratified_associations(iso_enriched, acq_matrix, strata_col="time_bin", min_stratum_size=50),
            evaluate_stratified_associations(iso_enriched, acq_matrix, strata_col="normalized_source_category", min_stratum_size=50),
        ],
        ignore_index=True,
    )

    # Save TSV/JSON artifacts
    meta_audit["field_completeness"].to_csv(out_dir / "metadata_completeness.tsv", sep="\t", index=False)
    meta_audit["missing_patterns"].to_csv(out_dir / "missingness_patterns.tsv", sep="\t", index=False)
    geo_sum.to_csv(out_dir / "geographic_summary.tsv", sep="\t", index=False)
    geo_prev.to_csv(out_dir / "geographic_gene_prevalence.tsv", sep="\t", index=False)
    time_sum.to_csv(out_dir / "temporal_summary.tsv", sep="\t", index=False)
    time_prev.to_csv(out_dir / "temporal_gene_prevalence.tsv", sep="\t", index=False)
    src_sum.to_csv(out_dir / "isolation_source_summary.tsv", sep="\t", index=False)
    src_prev.to_csv(out_dir / "isolation_source_gene_prevalence.tsv", sep="\t", index=False)
    src_mapping.to_csv(out_dir / "isolation_source_mapping.tsv", sep="\t", index=False)
    strat_assoc.to_csv(out_dir / "stratified_associations.tsv", sep="\t", index=False)

    figures = _save_phase2_3_figures(out_dir / "figures", geo_sum, time_sum, src_sum)

    audit_json = {
        "phase": "2.3",
        "cohort_id": manifest.get("cohort_id", "ecoli_500_v2"),
        "source_snapshot": manifest.get("source_snapshot"),
        "source_file_checksums": manifest.get("source_file_checksums"),
        "selection_method": manifest.get("selection_method"),
        "random_seed": manifest.get("random_seed"),
        "total_isolates": meta_audit["total_isolates"],
        "min_group_size_prevalence": 15,
        "min_stratum_size_cooccurrence": 50,
        "field_completeness": meta_audit["field_completeness"].to_dict(orient="records"),
        "software_versions": get_environment_versions(),
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    with open(out_dir / "metadata_audit.json", "w", encoding="utf-8") as fh:
        json.dump(audit_json, fh, indent=2)

    return {
        "metadata_audit": meta_audit,
        "geographic_summary": geo_sum,
        "geographic_prevalence": geo_prev,
        "temporal_summary": time_sum,
        "temporal_prevalence": time_prev,
        "source_summary": src_sum,
        "source_prevalence": src_prev,
        "source_mapping": src_mapping,
        "stratified_associations": strat_assoc,
        "figures": [str(p) for p in figures],
        "config": audit_json,
    }
