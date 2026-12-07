"""SHA-256 integrity verification and source manifest generation."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def compute_sha256(file_path: str | Path) -> str:
    """Compute the SHA-256 hex digest of a local file."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Cannot compute SHA-256; file not found: {path}")

    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_sha256(file_path: str | Path, expected_sha256: str) -> bool:
    """Return True when the file's SHA-256 matches ``expected_sha256``."""
    return compute_sha256(file_path).lower() == expected_sha256.strip().lower()


def build_source_manifest_entry(
    *,
    resource_name: str,
    source_url: str,
    file_path: str | Path,
    file_format: str,
    download_method: str,
    query_and_filters: str,
    snapshot_id: str | None = None,
    amrfinderplus_version: str | None = None,
    refgene_db_version: str | None = None,
    source_record_count: int | None = None,
    missing_metadata_notes: str = "",
    retrieved_at_utc: str | None = None,
) -> dict[str, Any]:
    """Build a machine-readable provenance entry for a raw source file."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Raw source file not found: {path}")

    return {
        "source_organization": "NCBI",
        "resource_name": resource_name,
        "source_url": source_url,
        "retrieved_at_utc": retrieved_at_utc
        or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "original_filename": path.name,
        "file_size_bytes": int(path.stat().st_size),
        "sha256": compute_sha256(path),
        "original_file_format": file_format,
        "download_method": download_method,
        "query_and_filters": query_and_filters,
        "ncbi_snapshot_id": snapshot_id or "Unavailable",
        "amrfinderplus_version": amrfinderplus_version or "Unavailable",
        "refgene_db_version": refgene_db_version or "Unavailable",
        "source_record_count": source_record_count,
        "missing_metadata_notes": missing_metadata_notes,
    }


def write_source_manifest(
    entries: list[dict[str, Any]],
    manifest_path: str | Path,
) -> Path:
    """Write the raw source manifest JSON to disk."""
    out = Path(manifest_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "manifest_version": "1.0",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": entries,
    }
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    return out
