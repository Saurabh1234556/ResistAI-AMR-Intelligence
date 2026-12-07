"""ML dataset matching, assembly, and manifest generation."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.acquisition.cohort_selection import _parse_amr_genotype_tokens, select_ecoli_cohort
from src.acquisition.provenance import compute_sha256
from src.acquisition.source_importer import import_reference_gene_catalog
from src.analytics.gene_diversity import classify_amr_determinants
from src.ml.ast_harmonization import harmonize_ncbi_ast_strings
from src.ml.config import MLDataConfig
from src.ml.features import build_ml_feature_blocks
from src.ml.splitting import create_reproducible_splits
from src.ml.validation import validate_ml_dataset
from src.reporting.report_generator import get_environment_versions
from src.schema import Provenance


def match_datasets_by_identifiers(
    left_df: pd.DataFrame,
    right_df: pd.DataFrame,
    *,
    left_id_col: str,
    right_id_col: str,
) -> dict[str, Any]:
    """Match two tables using exact identifiers only (never approximate name matching)."""
    l_series = left_df[left_id_col].dropna().astype(str).str.strip()
    r_series = right_df[right_id_col].dropna().astype(str).str.strip()

    l_dups = int(l_series.duplicated().sum())
    r_dups = int(r_series.duplicated().sum())

    l_set = set(l_series) - {"", "NA", "NULL"}
    r_set = set(r_series) - {"", "NA", "NULL"}
    exact_matches = l_set & r_set

    return {
        "left_id_col": left_id_col,
        "right_id_col": right_id_col,
        "left_unique_ids": len(l_set),
        "right_unique_ids": len(r_set),
        "exact_matches": len(exact_matches),
        "left_unmatched": len(l_set - r_set),
        "right_unmatched": len(r_set - l_set),
        "left_duplicates": l_dups,
        "right_duplicates": r_dups,
        "matched_ids": exact_matches,
    }


def build_ncbi_ast_ml_dataset(
    *,
    raw_metadata_path: str | Path = "data/external/ncbi_pathogen_detection/raw/PDG000000004.6500.amr.metadata.full.tsv",
    catalog_path: str | Path = "data/external/ncbi_pathogen_detection/raw/ReferenceGeneCatalog.txt",
    exclude_cohort_isolates_path: str | Path = "data/processed/ecoli_500_v2/isolates.tsv",
    config: MLDataConfig | None = None,
) -> dict[str, Any]:
    """Build the ML-ready genotype + harmonized AST dataset from non-overlapping NCBI E. coli isolates."""
    cfg = config or MLDataConfig()
    out_dir = Path(cfg.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    raw_path = Path(raw_metadata_path)
    cat_path = Path(catalog_path)
    excl_path = Path(exclude_cohort_isolates_path)

    use_cols = [
        "target_acc",
        "asm_acc",
        "biosample_acc",
        "bioproject_acc",
        "scientific_name",
        "collection_date",
        "geo_loc_name",
        "isolation_source",
        "amrfinder_version",
        "refgene_db_version",
        "AMR_genotypes",
        "AST_phenotypes",
        "number_drugs_tested",
    ]
    raw_df = pd.read_csv(raw_path, sep="\t", usecols=use_cols, dtype=str, keep_default_na=False)
    cat_df = import_reference_gene_catalog(cat_path)
    excl_df = pd.read_csv(excl_path, sep="\t", dtype=str, keep_default_na=False)

    # Filter confirmed E. coli with both AMR_genotypes and AST_phenotypes
    is_ecoli = raw_df["scientific_name"].astype(str).str.strip() == "Escherichia coli"
    has_geno = raw_df["AMR_genotypes"].apply(lambda v: len(_parse_amr_genotype_tokens(v)) > 0)
    has_ast = (raw_df["AST_phenotypes"].isin(["", "NULL"]) == False) | (
        pd.to_numeric(raw_df["number_drugs_tested"], errors="coerce").fillna(0) > 0
    )
    cand_df = raw_df.loc[is_ecoli & has_geno & has_ast].copy()

    # Exact identifier overlap check against ecoli_500_v2
    overlap_target = match_datasets_by_identifiers(
        cand_df, excl_df, left_id_col="target_acc", right_id_col="sample_id"
    )
    overlap_bio = match_datasets_by_identifiers(
        cand_df, excl_df, left_id_col="biosample_acc", right_id_col="biosample_accession"
    )
    overlap_asm = match_datasets_by_identifiers(
        cand_df, excl_df, left_id_col="asm_acc", right_id_col="assembly_accession"
    )

    excl_ids = overlap_target["matched_ids"]
    non_ov = cand_df.loc[~cand_df["target_acc"].isin(excl_ids)].drop_duplicates(
        subset=["target_acc"], keep="first"
    ).copy()

    # Harmonize AST phenotypes
    ast_df, ast_stats = harmonize_ncbi_ast_strings(
        non_ov,
        source_dataset_id="ncbi_pd_ecoli_ast_PDG000000004.6500",
        intermediate_policy=cfg.intermediate_policy,
    )

    # Retain isolates that have at least 1 usable binary R/S label
    usable_ast = ast_df[ast_df["binary_label"].notna()]
    usable_iso_ids = set(usable_ast["isolate_id"].astype(str))
    ml_raw = non_ov[non_ov["target_acc"].isin(usable_iso_ids)].copy()

    # Normalize isolates & AMR detections via existing cohort_selection logic (no cap)
    cohort = select_ecoli_cohort(
        ml_raw,
        cat_df,
        target_count=len(ml_raw),
        seed=cfg.random_seed,
        cohort_id="ncbi_ecoli_ml_ast",
    )
    isolates_df = cohort["isolates_df"]
    # Preserve bioproject_acc for group-aware CV splitting
    bp_map = dict(zip(ml_raw["target_acc"], ml_raw["bioproject_acc"]))
    isolates_df["bioproject_acc"] = isolates_df["sample_id"].map(bp_map)

    detections_df = cohort["detections_df"]
    det_class_df = classify_amr_determinants(detections_df, cat_df)

    # Build separated feature blocks
    blocks, feature_manifest = build_ml_feature_blocks(detections_df, isolates_df, det_class_df)
    genomic_X = pd.concat(
        [blocks["acq"], blocks["mut"], blocks["int"], blocks["fam"], blocks["cls"]],
        axis=1,
    )

    # Filter ast_df to aligned isolates for final ML label table
    ast_aligned = ast_df[ast_df["isolate_id"].isin(set(genomic_X.index))].copy()

    # Validate ML dataset
    val_report = validate_ml_dataset(
        genomic_X,
        ast_aligned,
        provenance=Provenance.NCBI_SURVEILLANCE.value,
    )

    # Verify group-aware splitting on top antibiotic (ciprofloxacin)
    cip = usable_ast[usable_ast["normalized_antibiotic"] == "ciprofloxacin"].drop_duplicates("isolate_id")
    cip_aligned = cip[cip["isolate_id"].isin(set(genomic_X.index))].set_index("isolate_id")
    X_cip = genomic_X.loc[cip_aligned.index]
    y_cip = cip_aligned["binary_label"].astype(int)
    grp_cip = isolates_df.set_index("sample_id").loc[cip_aligned.index, "bioproject_acc"]
    split_check = create_reproducible_splits(
        X_cip, y_cip, groups=grp_cip, n_splits=cfg.cv_splits, seed=cfg.random_seed
    )

    # Save required outputs
    matching_rows = [
        {
            "comparison": "Candidate Genotype+AST vs ecoli_500_v2 (target_acc)",
            "candidate_unique": overlap_target["left_unique_ids"],
            "ecoli_500_v2_unique": overlap_target["right_unique_ids"],
            "exact_overlap": overlap_target["exact_matches"],
            "retained_non_overlapping": len(non_ov),
            "retained_with_usable_ris_ast": len(isolates_df),
        },
        {
            "comparison": "Candidate Genotype+AST vs ecoli_500_v2 (biosample_acc)",
            "candidate_unique": overlap_bio["left_unique_ids"],
            "ecoli_500_v2_unique": overlap_bio["right_unique_ids"],
            "exact_overlap": overlap_bio["exact_matches"],
            "retained_non_overlapping": len(non_ov),
            "retained_with_usable_ris_ast": len(isolates_df),
        },
        {
            "comparison": "Candidate Genotype+AST vs ecoli_500_v2 (asm_acc)",
            "candidate_unique": overlap_asm["left_unique_ids"],
            "ecoli_500_v2_unique": overlap_asm["right_unique_ids"],
            "exact_overlap": overlap_asm["exact_matches"],
            "retained_non_overlapping": len(non_ov),
            "retained_with_usable_ris_ast": len(isolates_df),
        },
    ]
    pd.DataFrame(matching_rows).to_csv(out_dir / "matching_summary.tsv", sep="\t", index=False)

    # Missingness summary
    miss_rows = [
        {
            "table": "isolates_metadata",
            "column": col,
            "missing_count": int(isolates_df[col].isna().sum()),
            "missing_pct": round(float(isolates_df[col].isna().mean() * 100.0), 2),
        }
        for col in isolates_df.columns
    ]
    pd.DataFrame(miss_rows).to_csv(out_dir / "missingness_summary.tsv", sep="\t", index=False)

    # Class distribution per antibiotic
    cls_rows = []
    for abx, grp in ast_aligned.groupby("normalized_antibiotic"):
        vc = grp["ast_interpretation"].value_counts()
        r_cnt = int(vc.get("Resistant", 0))
        s_cnt = int(vc.get("Susceptible", 0))
        i_cnt = int(vc.get("Intermediate", 0))
        nd_cnt = int(vc.get("Not Determined", 0))
        conf_cnt = int(vc.get("Conflicting", 0))
        rs_tot = r_cnt + s_cnt
        cls_rows.append(
            {
                "antibiotic": abx,
                "total_records": int(len(grp)),
                "usable_rs_total": rs_tot,
                "resistant_R": r_cnt,
                "susceptible_S": s_cnt,
                "resistant_pct_of_rs": round(r_cnt / rs_tot * 100.0, 2) if rs_tot > 0 else 0.0,
                "intermediate_I_excluded": i_cnt,
                "nd_excluded": nd_cnt,
                "conflicting_excluded": conf_cnt,
            }
        )
    class_dist_df = pd.DataFrame(cls_rows).sort_values("usable_rs_total", ascending=False).reset_index(drop=True)
    class_dist_df.to_csv(out_dir / "class_distribution.tsv", sep="\t", index=False)

    # Save compressed feature matrix & harmonized labels for Phase 3.2 ML benchmarking
    genomic_X.to_csv(out_dir / "genomic_features.csv.gz", compression="gzip")
    blocks["meta"].to_csv(out_dir / "metadata_features.tsv", sep="\t")
    isolates_df.to_csv(out_dir / "ml_isolates.tsv", sep="\t", index=False, na_rep="NA")
    ast_aligned.to_csv(out_dir / "harmonized_ast_labels.tsv.gz", sep="\t", index=False, compression="gzip")

    dataset_manifest = {
        "dataset_id": "ncbi_ecoli_ml_ast_v1",
        "provenance": Provenance.NCBI_SURVEILLANCE.value,
        "source_snapshot": "PDG000000004.6500",
        "source_checksums": {
            raw_path.name: compute_sha256(raw_path),
            cat_path.name: compute_sha256(cat_path),
        },
        "total_ecoli_genotype_ast_candidates": int(len(cand_df)),
        "excluded_overlap_with_ecoli_500_v2": int(len(excl_ids)),
        "non_overlapping_candidates": int(len(non_ov)),
        "usable_ml_isolates_with_ris": int(len(isolates_df)),
        "unique_bioprojects": int(isolates_df["bioproject_acc"].dropna().nunique()),
        "genomic_feature_dimensions": [int(genomic_X.shape[0]), int(genomic_X.shape[1])],
        "split_verification_ciprofloxacin": {
            "strategy": split_check["strategy"],
            "grouping_controlled": split_check["grouping_controlled"],
            "n_splits": split_check["n_splits"],
            "n_samples": int(len(X_cip)),
        },
        "software_versions": get_environment_versions(),
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    (out_dir / "dataset_manifest.json").write_text(json.dumps(dataset_manifest, indent=2), encoding="utf-8")
    (out_dir / "ast_harmonization_report.json").write_text(json.dumps(ast_stats, indent=2), encoding="utf-8")
    (out_dir / "feature_manifest.json").write_text(json.dumps(feature_manifest, indent=2), encoding="utf-8")
    (out_dir / "dataset_validation_report.json").write_text(json.dumps(val_report, indent=2), encoding="utf-8")

    return {
        "dataset_manifest": dataset_manifest,
        "ast_harmonization_report": ast_stats,
        "feature_manifest": feature_manifest,
        "validation_report": val_report,
        "class_distribution": class_dist_df,
    }
