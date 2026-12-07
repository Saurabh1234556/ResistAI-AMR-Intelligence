"""Pytest suite for NCBI Pathogen Detection acquisition, cohort selection, and validation."""

import json
from pathlib import Path

import pandas as pd
import pytest

from src.acquisition.cohort_selection import select_ecoli_cohort
from src.acquisition.ncbi_client import verify_snapshot_completeness
from src.acquisition.provenance import (
    build_source_manifest_entry,
    compute_sha256,
    verify_sha256,
    write_source_manifest,
)
from src.acquisition.source_importer import (
    import_microbigge_tsv,
    import_ncbi_amr_metadata,
    import_separate_isolates_and_elements,
)
from src.acquisition.validation import validate_ecoli_cohort
from src.schema import ParserError, Provenance


def _sample_ncbi_df() -> pd.DataFrame:
    """Small synthetic fixture mimicking NCBI amr.metadata.tsv for unit tests only."""
    return pd.DataFrame(
        [
            {
                "target_acc": "PDT000001.1",
                "asm_acc": "GCA_000001.1",
                "biosample_acc": "SAMN000001",
                "scientific_name": "Escherichia coli",
                "collection_date": "2020-05-01",
                "geo_loc_name": "USA: CA",
                "isolation_source": "clinical",
                "amrfinder_version": "4.2.7",
                "refgene_db_version": "2026-03-24.1",
                "AMR_genotypes": "blaEC,sul1,tet(A)",
                "stress_genotypes": "ariR",
                "virulence_genotypes": "astA",
            },
            {
                "target_acc": "PDT000001.1",  # duplicate isolate ID
                "asm_acc": "GCA_000001.1",
                "biosample_acc": "SAMN000001",
                "scientific_name": "Escherichia coli",
                "collection_date": "2020-05-01",
                "geo_loc_name": "USA: CA",
                "isolation_source": "clinical",
                "amrfinder_version": "4.2.7",
                "refgene_db_version": "2026-03-24.1",
                "AMR_genotypes": "blaEC",
                "stress_genotypes": "",
                "virulence_genotypes": "",
            },
            {
                "target_acc": "PDT000002.1",
                "asm_acc": "GCA_000002.1",
                "biosample_acc": "SAMN000002",
                "scientific_name": "Shigella sonnei",  # non-E. coli excluded
                "collection_date": "2021-01-10",
                "geo_loc_name": "UK",
                "isolation_source": "clinical",
                "amrfinder_version": "4.2.7",
                "refgene_db_version": "2026-03-24.1",
                "AMR_genotypes": "blaTEM-1",
                "stress_genotypes": "",
                "virulence_genotypes": "",
            },
            {
                "target_acc": "PDT000003.1",
                "asm_acc": "NULL",  # missing optional metadata
                "biosample_acc": "SAMN000003",
                "scientific_name": "Escherichia coli",
                "collection_date": "NULL",
                "geo_loc_name": "NULL",
                "isolation_source": "NULL",
                "amrfinder_version": "4.2.7",
                "refgene_db_version": "2026-03-24.1",
                "AMR_genotypes": "blaEC,blaEC,aadA1=PARTIAL",  # intra-isolate duplicate
                "stress_genotypes": "merA",
                "virulence_genotypes": "fdeC",
            },
            {
                "target_acc": "PDT000004.1",
                "asm_acc": "GCA_000004.1",
                "biosample_acc": "SAMN000004",
                "scientific_name": "Escherichia coli",
                "collection_date": "2019",
                "geo_loc_name": "India",
                "isolation_source": "water",
                "amrfinder_version": "4.2.7",
                "refgene_db_version": "2026-03-24.1",
                "AMR_genotypes": "NULL",  # no AMR genotypes -> excluded
                "stress_genotypes": "ariR",
                "virulence_genotypes": "",
            },
        ]
    )


def test_raw_import_sha256_and_source_manifest(tmp_path: Path) -> None:
    tsv_path = tmp_path / "sample.tsv"
    _sample_ncbi_df().to_csv(tsv_path, sep="\t", index=False)

    df = import_ncbi_amr_metadata(tsv_path)
    assert len(df) == 5

    sha = compute_sha256(tsv_path)
    assert len(sha) == 64
    assert verify_sha256(tsv_path, sha) is True

    entry = build_source_manifest_entry(
        resource_name="Test NCBI Slice",
        source_url="https://ftp.ncbi.nlm.nih.gov/pathogen/",
        file_path=tsv_path,
        file_format="TSV",
        download_method="Unit test fixture",
        query_and_filters="scientific_name=Escherichia coli",
        snapshot_id="PDG_TEST",
        source_record_count=len(df),
    )
    manifest_path = write_source_manifest([entry], tmp_path / "source_manifest.json")
    loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert loaded["sources"][0]["sha256"] == sha

    # Separate MicroBIGG-E & Isolates import
    mb_path = tmp_path / "microbigge.tsv"
    pd.DataFrame(
        [{"biosample_acc": "SAMN000001", "Element symbol": "blaEC", "Type": "AMR"}]
    ).to_csv(mb_path, sep="\t", index=False)
    assert len(import_microbigge_tsv(mb_path)) == 1
    iso_df, elem_df = import_separate_isolates_and_elements(tsv_path, mb_path)
    assert len(iso_df) == 5 and len(elem_df) == 1

    with pytest.raises(ParserError):
        import_ncbi_amr_metadata(tmp_path / "missing.tsv")


def test_cohort_selection_below_500_determinism_and_amr_only() -> None:
    raw_df = _sample_ncbi_df()
    res1 = select_ecoli_cohort(raw_df, target_count=500, seed=42)
    res2 = select_ecoli_cohort(raw_df, target_count=500, seed=42)

    pd.testing.assert_frame_equal(res1["isolates_df"], res2["isolates_df"])
    pd.testing.assert_frame_equal(res1["detections_df"], res2["detections_df"])
    pd.testing.assert_frame_equal(res1["matrix_df"], res2["matrix_df"])

    # Only 2 eligible E. coli isolates (PDT000001.1 and PDT000003.1) -> never fabricated to 500
    assert res1["actual_sample_count"] == 2
    assert res1["exclusion_counts"]["non_ecoli_species"] == 1
    assert res1["exclusion_counts"]["shigella_species"] == 1
    assert res1["exclusion_counts"]["duplicate_isolate_id"] == 1
    assert res1["exclusion_counts"]["missing_amr_genotypes"] == 1

    # Stress & virulence genes must not appear in AMR detections
    genes = set(res1["detections_df"]["gene_symbol"])
    assert {"blaEC", "sul1", "tet(A)", "aadA1"}.issubset(genes)
    assert "ariR" not in genes and "merA" not in genes and "astA" not in genes

    # Binary matrix integrity despite duplicate blaEC in PDT000003.1
    mat = res1["matrix_df"]
    assert mat.shape == (2, 4)
    assert set(mat.to_numpy().ravel()).issubset({0, 1})

    val = validate_ecoli_cohort(
        res1["isolates_df"],
        res1["detections_df"],
        res1["matrix_df"],
        target_count=500,
        raw_record_count=res1["raw_record_count"],
        candidate_count=res1["candidate_isolate_count"],
        excluded_count=res1["excluded_isolate_count"],
    )
    assert val["is_valid"] is True
    assert val["warning_count"] == 1  # DUPLICATE_ISOLATE_GENE


def test_validation_catches_invalid_accessions_orphans_and_provenance() -> None:
    raw_df = _sample_ncbi_df()
    res = select_ecoli_cohort(raw_df, target_count=500, seed=42)
    iso = res["isolates_df"].copy()
    det = res["detections_df"].copy()
    mat = res["matrix_df"].copy()

    iso.loc[0, "assembly_accession"] = "BAD_ACC"
    iso.loc[0, "biosample_accession"] = "BAD_BIO"
    det.loc[0, "gene_symbol"] = pd.NA
    det.loc[0, "provenance"] = Provenance.SYNTHETIC.value
    orphan = det.iloc[[0]].copy()
    orphan["sample_id"] = "ORPHAN_999"
    det_bad = pd.concat([det, orphan], ignore_index=True)

    val = validate_ecoli_cohort(iso, det_bad, mat, target_count=500)
    assert val["is_valid"] is False
    err_codes = {e["code"] for e in val["errors"]}
    assert {
        "INVALID_ASSEMBLY_ACCESSION",
        "INVALID_BIOSAMPLE_ACCESSION",
        "MISSING_GENE_SYMBOL",
        "PROVENANCE_INCONSISTENCY",
        "ORPHAN_DETECTIONS",
    }.issubset(err_codes)


def test_real_processed_ecoli_500_cohort_integrity() -> None:
    cohort_dir = Path("data/processed/ecoli_500")
    iso_df = pd.read_csv(cohort_dir / "isolates.tsv", sep="\t")
    det_df = pd.read_csv(cohort_dir / "amr_detections.tsv", sep="\t")
    mat_df = pd.read_csv(cohort_dir / "isolate_gene_matrix.csv", index_col=0)

    assert len(iso_df) == 500
    assert (iso_df["species"] == "Escherichia coli").all()
    assert mat_df.shape == (500, det_df["gene_symbol"].nunique())

    val = validate_ecoli_cohort(iso_df, det_df, mat_df, target_count=500)
    assert val["is_valid"] is True


def test_real_processed_ecoli_500_v2_cohort_integrity() -> None:
    cohort_dir = Path("data/processed/ecoli_500_v2")
    iso_df = pd.read_csv(cohort_dir / "isolates.tsv", sep="\t")
    det_df = pd.read_csv(cohort_dir / "amr_detections.tsv", sep="\t")
    mat_df = pd.read_csv(cohort_dir / "isolate_gene_matrix.csv", index_col=0)
    manifest = json.loads((cohort_dir / "cohort_manifest.json").read_text(encoding="utf-8"))

    assert len(iso_df) == 500
    assert (iso_df["species"] == "Escherichia coli").all()
    assert not iso_df["species"].astype(str).str.startswith("Shigella").any()
    assert mat_df.shape == (500, det_df["gene_symbol"].nunique())
    assert "PDG000000004.6500.amr.metadata.full.tsv" in manifest["source_file_checksums"]

    val = validate_ecoli_cohort(iso_df, det_df, mat_df, target_count=500)
    assert val["is_valid"] is True


def test_partial_snapshot_rejection_and_completeness_checks(tmp_path: Path) -> None:
    slice_path = tmp_path / "PDG000000004.6500.amr.metadata.slice.tsv"
    _sample_ncbi_df().to_csv(slice_path, sep="\t", index=False)

    with pytest.raises(ValueError, match="Partial slice snapshot rejected"):
        verify_snapshot_completeness(slice_path, reject_slice_filename=True)

    full_path = tmp_path / "PDG000000004.6500.amr.metadata.full.tsv"
    _sample_ncbi_df().to_csv(full_path, sep="\t", index=False)

    with pytest.raises(ValueError, match="Incomplete snapshot"):
        verify_snapshot_completeness(full_path, expected_size_bytes=999999999)

    info = verify_snapshot_completeness(
        full_path, expected_size_bytes=full_path.stat().st_size
    )
    assert info["header_valid"] is True
    assert info["clean_eof"] is True
    assert len(info["sha256"]) == 64
