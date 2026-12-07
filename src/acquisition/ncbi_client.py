"""Public HTTPS/FTP client for documented NCBI Pathogen Detection snapshots."""

from __future__ import annotations

import urllib.request
from pathlib import Path
from typing import Any

from src.acquisition.provenance import compute_sha256

NCBI_ECOLI_AMR_URL = (
    "https://ftp.ncbi.nlm.nih.gov/pathogen/Results/"
    "Escherichia_coli_Shigella/latest_snps/AMR/PDG000000004.6500.amr.metadata.tsv"
)
NCBI_REFGENE_CATALOG_URL = (
    "https://ftp.ncbi.nlm.nih.gov/pathogen/Antimicrobial_resistance/"
    "AMRFinderPlus/database/latest/ReferenceGeneCatalog.txt"
)


def verify_snapshot_completeness(
    file_path: str | Path,
    *,
    expected_size_bytes: int | None = None,
    reject_slice_filename: bool = True,
) -> dict[str, Any]:
    """Verify that a downloaded NCBI TSV snapshot is complete and parseable."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Snapshot file not found: {path}")

    if reject_slice_filename and "slice" in path.name.lower():
        raise ValueError(
            f"Partial slice snapshot rejected for final cohort build: {path.name}"
        )

    actual_size = int(path.stat().st_size)
    if actual_size == 0:
        raise ValueError(f"Snapshot file is empty: {path}")

    if expected_size_bytes is not None and actual_size != expected_size_bytes:
        raise ValueError(
            f"Incomplete snapshot '{path.name}': downloaded {actual_size} bytes "
            f"!= expected {expected_size_bytes} bytes."
        )

    with open(path, "rb") as fh:
        first_line = fh.readline()
        if not first_line or b"\t" not in first_line:
            raise ValueError(f"Snapshot '{path.name}' lacks a valid TSV header.")
        fh.seek(max(0, actual_size - 1))
        last_byte = fh.read(1)
        if last_byte != b"\n":
            raise ValueError(
                f"Snapshot '{path.name}' does not end cleanly with a newline."
            )

    return {
        "file_path": str(path),
        "file_size_bytes": actual_size,
        "expected_size_bytes": expected_size_bytes,
        "sha256": compute_sha256(path),
        "header_valid": True,
        "clean_eof": True,
    }


def download_reference_gene_catalog(
    dest_path: str | Path,
    *,
    url: str = NCBI_REFGENE_CATALOG_URL,
    timeout: int = 30,
) -> Path:
    """Download the public-domain AMRFinderPlus ReferenceGeneCatalog.txt."""
    out = Path(dest_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "ResistAI/0.5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp, open(out, "wb") as fh:
        fh.write(resp.read())
    return out


def download_full_amr_metadata(
    dest_path: str | Path,
    *,
    url: str = NCBI_ECOLI_AMR_URL,
    timeout: int = 120,
) -> dict[str, Any]:
    """Download the complete NCBI Pathogen Detection TSV and verify Content-Length."""
    out = Path(dest_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "ResistAI/0.5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        status = getattr(resp, "status", 200)
        if status != 200:
            raise RuntimeError(f"Unexpected HTTP status {status} for {url}")
        cl_header = resp.headers.get("Content-Length")
        expected_size = int(cl_header) if cl_header and cl_header.isdigit() else None
        with open(out, "wb") as fh:
            while True:
                chunk = resp.read(1_048_576)
                if not chunk:
                    break
                fh.write(chunk)

    return verify_snapshot_completeness(
        out, expected_size_bytes=expected_size, reject_slice_filename=True
    )


def download_amr_metadata_slice(
    dest_path: str | Path,
    *,
    url: str = NCBI_ECOLI_AMR_URL,
    max_bytes: int = 4_194_304,
    timeout: int = 30,
) -> Path:
    """Download a bounded byte-range slice (for testing/inspection only, not final cohorts)."""
    out = Path(dest_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "ResistAI/0.5.0",
            "Range": f"bytes=0-{max_bytes - 1}",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw_bytes = resp.read()

    last_nl = raw_bytes.rfind(b"\n")
    if last_nl != -1:
        raw_bytes = raw_bytes[: last_nl + 1]

    with open(out, "wb") as fh:
        fh.write(raw_bytes)
    return out
