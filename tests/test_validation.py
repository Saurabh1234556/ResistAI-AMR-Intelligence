"""Pytest suite for Stage 2 structured data validation."""

import pandas as pd

from src.schema import CANONICAL_COLUMNS, Provenance, normalize_dataframe
from src.validation import validate_amr_dataframe


def _make_valid_df() -> pd.DataFrame:
    raw = pd.DataFrame(
        [
            {
                "sample_id": "S1",
                "species": "Escherichia coli",
                "contig": "ctg1",
                "start": 100,
                "stop": 900,
                "strand": "+",
                "gene_symbol": "blaTEM-1",
                "drug_class": "BETA-LACTAM",
                "identity_pct": 99.5,
                "coverage_pct": 100.0,
                "collection_year": 2024,
                "location": "Site A",
            }
        ]
    )
    return normalize_dataframe(
        raw,
        source_tool="AMRFinderPlus",
        source_file="valid.tsv",
        provenance=Provenance.PUBLISHED,
    )


def test_valid_dataframe_passes_validation() -> None:
    df = _make_valid_df()
    res = validate_amr_dataframe(df, expected_provenance=Provenance.PUBLISHED)
    assert res.is_valid
    assert len(res.errors) == 0
    assert res.total_records == 1


def test_empty_dataset_fails_validation() -> None:
    empty_df = pd.DataFrame(columns=list(CANONICAL_COLUMNS))
    res = validate_amr_dataframe(empty_df)
    assert not res.is_valid
    assert any(e.code == "EMPTY_DATASET" for e in res.errors)


def test_missing_columns_and_unexpected_dtypes() -> None:
    bad = pd.DataFrame({"sample_id": ["S1"], "identity_pct": ["not_a_number"]})
    res = validate_amr_dataframe(bad)
    assert not res.is_valid
    codes = {e.code for e in res.errors}
    assert "MISSING_CANONICAL_COLUMNS" in codes
    assert "UNEXPECTED_DTYPE" in codes


def test_invalid_percentages_coordinates_and_missing_ids() -> None:
    df = _make_valid_df()
    extra = df.copy()
    extra.loc[0, "sample_id"] = pd.NA
    extra.loc[0, "gene_symbol"] = pd.NA
    extra.loc[0, "identity_pct"] = 105.0
    extra.loc[0, "coverage_pct"] = -2.0
    extra.loc[0, "start"] = 950
    extra.loc[0, "stop"] = 100
    combined = pd.concat([df, extra], ignore_index=True)

    res = validate_amr_dataframe(combined)
    assert not res.is_valid
    err_map = {e.code: e for e in res.errors if e.column is None or e.code != "INVALID_PERCENTAGE"}
    assert err_map["MISSING_SAMPLE_ID"].affected_count == 1
    assert err_map["MISSING_GENE_SYMBOL"].affected_count == 1
    assert err_map["INVALID_COORDINATES"].affected_count == 1
    pct_errors = [e for e in res.errors if e.code == "INVALID_PERCENTAGE"]
    assert len(pct_errors) == 2
    assert all(e.affected_count == 1 for e in pct_errors)


def test_duplicate_records_warn_without_dropping_rows() -> None:
    df = _make_valid_df()
    dup_df = pd.concat([df, df.copy()], ignore_index=True)
    res = validate_amr_dataframe(dup_df)
    assert res.is_valid
    assert res.total_records == 2
    dup_warnings = [w for w in res.warnings if w.code == "DUPLICATE_RECORDS"]
    assert len(dup_warnings) == 1
    assert dup_warnings[0].affected_count == 1


def test_provenance_consistency_and_mismatch() -> None:
    df = _make_valid_df()
    res_mismatch = validate_amr_dataframe(df, expected_provenance=Provenance.SYNTHETIC)
    assert not res_mismatch.is_valid
    assert any(e.code == "PROVENANCE_MISMATCH" for e in res_mismatch.errors)

    df_other = df.copy()
    df_other["data_source_type"] = Provenance.SYNTHETIC.value
    mixed = pd.concat([df, df_other], ignore_index=True)
    res_mixed = validate_amr_dataframe(mixed)
    assert res_mixed.is_valid
    assert any(w.code == "MIXED_PROVENANCE" for w in res_mixed.warnings)
