"""Pytest suite for Phase 3.1: ML data engineering, AST harmonization, features, and splitting."""

import json
from pathlib import Path

import pandas as pd
import pytest

from src.ml.ast_harmonization import (
    harmonize_ncbi_ast_strings,
    harmonize_tabular_ast_records,
    normalize_antibiotic_name,
    parse_mic_value,
)
from src.ml.dataset_manager import match_datasets_by_identifiers
from src.ml.features import assert_no_phenotype_leakage, build_ml_feature_blocks
from src.ml.splitting import create_reproducible_splits, detect_split_leakage
from src.ml.validation import validate_ml_dataset
from src.schema import Provenance


def test_ast_normalization_mic_parsing_and_conflicts() -> None:
    assert normalize_antibiotic_name("  Amoxicillin/Clavulanic Acid ") == "amoxicillin-clavulanic acid"
    assert normalize_antibiotic_name("TMP-SMX") == "trimethoprim-sulfamethoxazole"

    assert parse_mic_value("<=0.25") == ("<=", 0.25, True)
    assert parse_mic_value("> 32") == (">", 32.0, True)
    assert parse_mic_value("4") == ("=", 4.0, True)
    assert parse_mic_value("-2") == (None, None, False)
    assert parse_mic_value("not_a_number") == (None, None, False)
    assert parse_mic_value(pd.NA) == (None, None, True)

    raw_iso = pd.DataFrame(
        [
            {"target_acc": "I1", "AST_phenotypes": "ampicillin=R,ciprofloxacin=I,gentamicin=ND,meropenem=R,meropenem=S"},
            {"target_acc": "I2", "AST_phenotypes": "ampicillin=S"},
        ]
    )
    ast_df, stats = harmonize_ncbi_ast_strings(raw_iso, intermediate_policy="exclude")
    assert stats["conflicting_isolate_drug_pairs"] == 1
    assert stats["intermediate_records"] == 1
    assert stats["nd_or_missing_records"] == 1
    assert stats["usable_binary_rs_records"] == 2

    # Intermediate must NOT be merged into S
    i_row = ast_df[ast_df["normalized_antibiotic"] == "ciprofloxacin"].iloc[0]
    assert i_row["ast_interpretation"] == "Intermediate"
    assert pd.isna(i_row["binary_label"])

    # Tabular AST with MIC but no phenotype must remain Unresolved (no universal breakpoints)
    tab = pd.DataFrame([{"isolate_id": "I1", "antibiotic": "ampicillin", "mic": "<=4"}])
    tab_h, tab_stats = harmonize_tabular_ast_records(tab)
    assert tab_h.loc[0, "ast_interpretation"] == "Unresolved"
    assert pd.isna(tab_h.loc[0, "binary_label"])
    assert tab_stats["unresolved_count"] == 1


def test_feature_blocks_separation_and_leakage_guards() -> None:
    iso = pd.DataFrame(
        [
            {"sample_id": "S1", "collection_year": 2020, "country": "USA"},
            {"sample_id": "S2", "collection_year": 2021, "country": "UK"},
        ]
    )
    det = pd.DataFrame(
        [
            {"sample_id": "S1", "gene_symbol": "sul2", "gene_family": "sul2", "drug_class": "SULFONAMIDE"},
            {"sample_id": "S1", "gene_symbol": "gyrA_S83L", "gene_family": "gyrA", "drug_class": "QUINOLONE"},
            {"sample_id": "S2", "gene_symbol": "acrF", "gene_family": "acrF", "drug_class": "EFFLUX"},
        ]
    )
    cls_df = pd.DataFrame(
        [
            {"gene_symbol": "sul2", "determinant_category": "Acquired antimicrobial resistance gene"},
            {"gene_symbol": "gyrA_S83L", "determinant_category": "Point mutation or resistance-associated allele"},
            {"gene_symbol": "acrF", "determinant_category": "Intrinsic resistance-associated gene"},
        ]
    )
    blocks, manifest = build_ml_feature_blocks(det, iso, cls_df)
    assert list(blocks["acq"].columns) == ["acq__sul2"]
    assert list(blocks["mut"].columns) == ["mut__gyrA_S83L"]
    assert list(blocks["int"].columns) == ["int__acrF"]
    assert "meta__collection_year" in blocks["meta"].columns
    assert manifest["blocks"]["acq"]["n_features"] == 1

    with pytest.raises(ValueError, match="phenotype leakage"):
        assert_no_phenotype_leakage(["acq__sul2", "AST_phenotypes"])

    # Duplicate sample_id in isolates_df rejected
    dup_iso = pd.concat([iso, iso.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="Duplicate sample_id"):
        build_ml_feature_blocks(det, dup_iso, cls_df)


def test_dataset_matching_and_group_splitting_leakage() -> None:
    left = pd.DataFrame({"target_acc": ["A", "B", "C", "A"]})
    right = pd.DataFrame({"sample_id": ["B", "D"]})
    m = match_datasets_by_identifiers(left, right, left_id_col="target_acc", right_id_col="sample_id")
    assert m["exact_matches"] == 1
    assert m["left_duplicates"] == 1

    X = pd.DataFrame({"f1": [1, 0, 1, 0, 1, 0, 1, 0, 1, 0]}, index=[f"S{i}" for i in range(10)])
    y = pd.Series([1, 0, 1, 0, 1, 0, 1, 0, 1, 0], index=X.index)
    groups = pd.Series(["G1", "G1", "G2", "G2", "G3", "G3", "G4", "G4", "G5", "G5"], index=X.index)

    s1 = create_reproducible_splits(X, y, groups=groups, n_splits=5, seed=42)
    s2 = create_reproducible_splits(X, y, groups=groups, n_splits=5, seed=42)
    assert s1["grouping_controlled"] is True
    assert (s1["folds"][0][1] == s2["folds"][0][1]).all()

    # Without groups -> explicitly grouping_controlled=False
    s_nogrp = create_reproducible_splits(X, y, groups=None, n_splits=5, seed=42)
    assert s_nogrp["grouping_controlled"] is False

    leak = detect_split_leakage(["S1", "S2"], ["S2", "S3"], train_groups=["G1"], test_groups=["G1"])
    assert leak["has_leakage"] is True
    assert leak["isolate_overlap_count"] == 1
    assert leak["group_overlap_count"] == 1


def test_ml_dataset_validation_empty_and_alignment() -> None:
    empty_res = validate_ml_dataset(pd.DataFrame(), pd.DataFrame(), provenance="")
    assert empty_res["is_valid"] is False
    codes = {e["code"] for e in empty_res["errors"]}
    assert {"MISSING_PROVENANCE", "EMPTY_FEATURES", "EMPTY_AST_LABELS"}.issubset(codes)

    X = pd.DataFrame({"acq__sul2": [1, 0]}, index=["S1", "S2"])
    ast = pd.DataFrame(
        [
            {"isolate_id": "S999", "normalized_antibiotic": "ampicillin", "ast_interpretation": "Resistant", "binary_label": 1, "original_mic_value": "bad_mic"}
        ]
    )
    res = validate_ml_dataset(X, ast, provenance=Provenance.NCBI_SURVEILLANCE.value)
    assert res["is_valid"] is False
    err_codes = {e["code"] for e in res["errors"]}
    assert {"FEATURE_LABEL_MISALIGNMENT", "INVALID_MIC_VALUE"}.issubset(err_codes)


def test_generated_phase3_1_ml_dataset_artifacts() -> None:
    ml_dir = Path("data/processed/ml_datasets")
    for fname in (
        "dataset_manifest.json",
        "ast_harmonization_report.json",
        "feature_manifest.json",
        "dataset_validation_report.json",
        "matching_summary.tsv",
        "missingness_summary.tsv",
        "class_distribution.tsv",
        "genomic_features.csv.gz",
        "harmonized_ast_labels.tsv.gz",
    ):
        assert (ml_dir / fname).is_file(), f"Missing ML artifact: {fname}"

    dm = json.loads((ml_dir / "dataset_manifest.json").read_text(encoding="utf-8"))
    assert dm["excluded_overlap_with_ecoli_500_v2"] == 12
    assert dm["usable_ml_isolates_with_ris"] > 8000
    vr = json.loads((ml_dir / "dataset_validation_report.json").read_text(encoding="utf-8"))
    assert vr["is_valid"] is True
