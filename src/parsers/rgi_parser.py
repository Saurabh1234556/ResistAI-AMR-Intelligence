"""Independent parsers for CARD Resistance Gene Identifier (RGI) TSV and JSON outputs.

These parsers implement clean-room support for RGI output schemas without copying
or redistributing RGI code or CARD databases.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import IO, Any

import pandas as pd

from src.schema import (
    ParserError,
    Provenance,
    normalize_dataframe,
    validate_required_columns,
)

# Reconciles ConvertRGIJsonToTSV.py headers with docs/rgi_main.rst variants.
_RGI_TSV_COLUMN_ALIASES: dict[str, str] = {
    "ORF_ID": "protein_id",
    "Contig": "contig",
    "Start": "start",
    "Stop": "stop",
    "Orientation": "strand",
    "Cut_Off": "confidence_tier",
    "Pass_Bitscore": "pass_bit_score",
    "Pass_bit-score": "pass_bit_score",
    "Best_Hit_Bitscore": "bit_score",
    "Best_Hit_bit-score": "bit_score",
    "Best_Hit_ARO": "gene_symbol",
    "Best_Identities": "identity_pct",
    "ARO": "reference_accession",
    "Model_type": "detection_method",
    "SNPs_in_Best_Hit_ARO": "mutations",
    "Drug Class": "drug_class",
    "Resistance Mechanism": "resistance_mechanism",
    "AMR Gene Family": "gene_family",
    "Percentage Length of Reference Sequence": "coverage_pct",
    "Antibiotic": "antibiotic",
}

RGI_TSV_REQUIRED_CANONICAL: tuple[str, ...] = (
    "contig",
    "gene_symbol",
    "confidence_tier",
    "drug_class",
)


def parse_rgi_tsv(
    source: str | Path | IO[str] | IO[bytes],
    *,
    provenance: Provenance | str = Provenance.UPLOADED,
    sample_id: str | None = None,
    species: str | None = None,
    source_name: str | None = None,
) -> pd.DataFrame:
    """Parse a CARD RGI ``main`` tab-delimited output file (.txt/.tsv)."""
    filename = source_name or (str(source) if isinstance(source, (str, Path)) else None)

    try:
        raw = pd.read_csv(source, sep="\t", dtype=str, keep_default_na=False)
    except pd.errors.EmptyDataError as exc:
        raise ParserError("CARD RGI TSV file is empty.") from exc
    except Exception as exc:
        raise ParserError(f"Failed to read CARD RGI TSV: {exc}") from exc

    if raw.empty and len(raw.columns) <= 1:
        raise ParserError("CARD RGI TSV contains no valid tabular columns.")

    raw.columns = [str(c).strip() for c in raw.columns]
    renamed = raw.rename(columns=_RGI_TSV_COLUMN_ALIASES)

    validate_required_columns(
        renamed.columns,
        RGI_TSV_REQUIRED_CANONICAL,
        "CARD RGI main TSV",
    )

    renamed["element_type"] = "AMR"
    renamed["gene_name"] = renamed["gene_symbol"]
    if species is not None:
        renamed["species"] = species

    return normalize_dataframe(
        renamed,
        source_tool="CARD RGI (main TSV)",
        source_file=filename,
        provenance=provenance,
        default_sample_id=sample_id,
    )


def _extract_aro_categories(aro_cat: Any) -> dict[str, str]:
    """Aggregate ARO_category dictionary entries by category_aro_class_name."""
    buckets: dict[str, list[str]] = {
        "Drug Class": [],
        "Antibiotic": [],
        "Resistance Mechanism": [],
        "AMR Gene Family": [],
    }
    if not isinstance(aro_cat, dict):
        return {k: "" for k in buckets}

    for entry in aro_cat.values():
        if not isinstance(entry, dict):
            continue
        cls_name = entry.get("category_aro_class_name", "")
        val = entry.get("category_aro_name", "")
        if cls_name in buckets and val and val not in buckets[cls_name]:
            buckets[cls_name].append(val)

    return {k: "; ".join(v) for k, v in buckets.items()}


def _load_json_payload(source: str | Path | IO[str] | IO[bytes]) -> Any:
    """Read and decode JSON from a path or file-like stream."""
    try:
        if isinstance(source, (str, Path)):
            with open(source, "r", encoding="utf-8") as fh:
                return json.load(fh)
        raw_content = source.read()
        if isinstance(raw_content, bytes):
            raw_content = raw_content.decode("utf-8")
        if not raw_content or not str(raw_content).strip():
            raise ParserError("CARD RGI JSON file is empty.")
        return json.loads(raw_content)
    except ParserError:
        raise
    except json.JSONDecodeError as exc:
        raise ParserError(f"Malformed CARD RGI JSON: {exc}") from exc
    except Exception as exc:
        raise ParserError(f"Failed to read CARD RGI JSON: {exc}") from exc


def parse_rgi_json(
    source: str | Path | IO[str] | IO[bytes],
    *,
    provenance: Provenance | str = Provenance.UPLOADED,
    sample_id: str | None = None,
    species: str | None = None,
    source_name: str | None = None,
) -> pd.DataFrame:
    """Parse a CARD RGI ``main`` JSON output file into the canonical schema."""
    filename = source_name or (str(source) if isinstance(source, (str, Path)) else None)
    payload = _load_json_payload(source)

    if not isinstance(payload, dict):
        raise ParserError("CARD RGI JSON top-level structure must be a JSON object.")

    rows: list[dict[str, Any]] = []
    for orf_key, hsps in payload.items():
        if orf_key == "_metadata":
            continue
        if not isinstance(hsps, dict):
            raise ParserError(
                f"Malformed CARD RGI JSON entry for ORF '{orf_key}': expected object."
            )
        for hsp_key, hsp in hsps.items():
            if not isinstance(hsp, dict) or "ARO_name" not in hsp:
                raise ParserError(
                    f"Malformed CARD RGI HSP '{hsp_key}' under '{orf_key}': missing ARO_name."
                )
            cats = _extract_aro_categories(hsp.get("ARO_category"))
            orf_from = str(hsp.get("orf_from") or orf_key)
            contig = orf_from.rsplit("_", 1)[0] if "_" in orf_from else orf_from

            snp_list = hsp.get("SNP") or {}
            mutations = ""
            if isinstance(snp_list, dict) and snp_list:
                mutations = "; ".join(str(v) for v in snp_list.values())
            elif isinstance(snp_list, list) and snp_list:
                mutations = "; ".join(str(v) for v in snp_list)

            rows.append(
                {
                    "protein_id": orf_from,
                    "contig": contig,
                    "start": hsp.get("orf_start"),
                    "stop": hsp.get("orf_end"),
                    "strand": hsp.get("orf_strand"),
                    "gene_symbol": hsp.get("ARO_name"),
                    "gene_name": hsp.get("model_name") or hsp.get("ARO_name"),
                    "gene_family": cats["AMR Gene Family"],
                    "element_type": "AMR",
                    "drug_class": cats["Drug Class"],
                    "antibiotic": cats["Antibiotic"],
                    "resistance_mechanism": cats["Resistance Mechanism"],
                    "detection_method": hsp.get("model_type"),
                    "confidence_tier": hsp.get("type_match"),
                    "identity_pct": hsp.get("perc_identity"),
                    "bit_score": hsp.get("bit_score"),
                    "pass_bit_score": hsp.get("pass_bitscore"),
                    "mutations": mutations,
                    "reference_accession": hsp.get("ARO_accession"),
                    "species": species,
                }
            )

    if not rows:
        raise ParserError("CARD RGI JSON contains zero AMR hit records.")

    return normalize_dataframe(
        pd.DataFrame(rows),
        source_tool="CARD RGI (main JSON)",
        source_file=filename,
        provenance=provenance,
        default_sample_id=sample_id,
    )
