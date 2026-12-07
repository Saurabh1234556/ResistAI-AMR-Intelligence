"""AST phenotype harmonization preserving raw experimental measurements."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

_ANTIBIOTIC_ALIASES: dict[str, str] = {
    "amoxicillin/clavulanic acid": "amoxicillin-clavulanic acid",
    "amoxicillin-clavulanate": "amoxicillin-clavulanic acid",
    "co-amoxiclav": "amoxicillin-clavulanic acid",
    "trimethoprim/sulfamethoxazole": "trimethoprim-sulfamethoxazole",
    "tmp-smx": "trimethoprim-sulfamethoxazole",
    "cotrimoxazole": "trimethoprim-sulfamethoxazole",
    "piperacillin/tazobactam": "piperacillin-tazobactam",
    "ampicillin/sulbactam": "ampicillin-sulbactam",
}

_MIC_PATTERN = re.compile(r"^\s*(<=|>=|<|>|=)?\s*(\d+(?:\.\d+)?)\s*$")

_VALID_AST_MAP: dict[str, str] = {
    "R": "Resistant",
    "RESISTANT": "Resistant",
    "S": "Susceptible",
    "SUSCEPTIBLE": "Susceptible",
    "I": "Intermediate",
    "INTERMEDIATE": "Intermediate",
    "SDD": "Susceptible-Dose Dependent",
    "ND": "Not Determined",
    "NOT DETERMINED": "Not Determined",
    "NS": "Non-Susceptible",
}

HARMONIZED_AST_COLUMNS: tuple[str, ...] = (
    "isolate_id",
    "source_dataset_id",
    "original_antibiotic_name",
    "normalized_antibiotic",
    "original_ast_result",
    "ast_interpretation",
    "original_mic_value",
    "mic_operator",
    "mic_numeric",
    "disk_diffusion_mm",
    "testing_standard",
    "standard_version",
    "source_laboratory",
    "label_status",
    "binary_label",
)


def normalize_antibiotic_name(raw_name: Any) -> str:
    """Normalize antibiotic name consistently without altering drug identity."""
    if raw_name is None or pd.isna(raw_name):
        return ""
    cleaned = re.sub(r"\s+", " ", str(raw_name).strip().lower())
    return _ANTIBIOTIC_ALIASES.get(cleaned, cleaned)


def parse_mic_value(raw_mic: Any) -> tuple[str | None, float | None, bool]:
    """Parse an MIC string (e.g. '<=0.25', '>32', '4') into (operator, numeric, is_valid).

    Never invents clinical breakpoints or converts missing MICs to Susceptible.
    """
    if raw_mic is None or pd.isna(raw_mic):
        return (None, None, True)
    s = str(raw_mic).strip()
    if not s or s.upper() in {"NA", "NULL", "NONE", "ND"}:
        return (None, None, True)
    m = _MIC_PATTERN.match(s)
    if not m:
        return (None, None, False)
    op = m.group(1) or "="
    val = float(m.group(2))
    if val <= 0:
        return (op, val, False)
    return (op, val, True)


def interpret_ast_result(raw_result: Any) -> str:
    """Map raw AST result to standard interpretation without collapsing I into S."""
    if raw_result is None or pd.isna(raw_result):
        return "Missing"
    s = str(raw_result).strip().upper()
    if not s or s in {"NA", "NULL", "NONE"}:
        return "Missing"
    return _VALID_AST_MAP.get(s, "Unresolved")


def harmonize_ncbi_ast_strings(
    isolates_df: pd.DataFrame,
    *,
    source_dataset_id: str = "ncbi_pd_ecoli_ast",
    intermediate_policy: str = "exclude",
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Expand and harmonize NCBI ``AST_phenotypes`` strings into long AST records.

    Detects and flags repeated/conflicting (isolate_id, antibiotic) records and
    never merges Intermediate (I) into Susceptible (S) silently.
    """
    if intermediate_policy not in {"exclude", "keep_as_separate_class"}:
        raise ValueError("intermediate_policy must be 'exclude' or 'keep_as_separate_class'.")

    rows: list[dict[str, Any]] = []
    stats = {
        "total_isolates_scanned": int(len(isolates_df)),
        "isolates_with_ast_string": 0,
        "raw_token_count": 0,
        "conflicting_isolate_drug_pairs": 0,
        "duplicate_identical_isolate_drug_pairs": 0,
        "nd_or_missing_records": 0,
        "intermediate_records": 0,
        "usable_binary_rs_records": 0,
        "intermediate_policy": intermediate_policy,
    }

    for _, iso_row in isolates_df.iterrows():
        iso_id = str(iso_row.get("target_acc") or iso_row.get("sample_id") or "").strip()
        ast_str = str(iso_row.get("AST_phenotypes") or "").strip()
        if not ast_str or ast_str.upper() in {"NULL", "NA"}:
            continue
        stats["isolates_with_ast_string"] += 1

        # Group tokens by normalized antibiotic to detect duplicates/conflicts
        per_drug: dict[str, list[tuple[str, str]]] = {}
        for tok in ast_str.split(","):
            if "=" not in tok:
                continue
            raw_abx, raw_res = tok.rsplit("=", 1)
            raw_abx = raw_abx.strip()
            raw_res = raw_res.strip()
            norm_abx = normalize_antibiotic_name(raw_abx)
            if not norm_abx:
                continue
            stats["raw_token_count"] += 1
            per_drug.setdefault(norm_abx, []).append((raw_abx, raw_res))

        for norm_abx, entries in per_drug.items():
            raw_abx = entries[0][0]
            interp_set = {interpret_ast_result(r) for _, r in entries}
            raw_joined = "; ".join(r for _, r in entries)

            if len(entries) > 1 and len(interp_set) > 1:
                stats["conflicting_isolate_drug_pairs"] += 1
                rows.append(
                    {
                        "isolate_id": iso_id,
                        "source_dataset_id": source_dataset_id,
                        "original_antibiotic_name": raw_abx,
                        "normalized_antibiotic": norm_abx,
                        "original_ast_result": raw_joined,
                        "ast_interpretation": "Conflicting",
                        "original_mic_value": pd.NA,
                        "mic_operator": pd.NA,
                        "mic_numeric": pd.NA,
                        "disk_diffusion_mm": pd.NA,
                        "testing_standard": pd.NA,
                        "standard_version": pd.NA,
                        "source_laboratory": pd.NA,
                        "label_status": "Excluded: Conflicting duplicate AST calls",
                        "binary_label": pd.NA,
                    }
                )
                continue

            if len(entries) > 1:
                stats["duplicate_identical_isolate_drug_pairs"] += 1

            interp = next(iter(interp_set))
            if interp in {"Not Determined", "Missing", "Unresolved"}:
                stats["nd_or_missing_records"] += 1
                status = f"Excluded: {interp}"
                binary = pd.NA
            elif interp == "Intermediate":
                stats["intermediate_records"] += 1
                status = (
                    "Excluded: Intermediate (not merged into S)"
                    if intermediate_policy == "exclude"
                    else "Retained: Intermediate"
                )
                binary = pd.NA
            elif interp == "Resistant":
                stats["usable_binary_rs_records"] += 1
                status = "Usable (Binary R=1)"
                binary = 1
            elif interp == "Susceptible":
                stats["usable_binary_rs_records"] += 1
                status = "Usable (Binary S=0)"
                binary = 0
            else:
                status = f"Excluded: {interp}"
                binary = pd.NA

            rows.append(
                {
                    "isolate_id": iso_id,
                    "source_dataset_id": source_dataset_id,
                    "original_antibiotic_name": raw_abx,
                    "normalized_antibiotic": norm_abx,
                    "original_ast_result": raw_joined,
                    "ast_interpretation": interp,
                    "original_mic_value": pd.NA,
                    "mic_operator": pd.NA,
                    "mic_numeric": pd.NA,
                    "disk_diffusion_mm": pd.NA,
                    "testing_standard": pd.NA,
                    "standard_version": pd.NA,
                    "source_laboratory": pd.NA,
                    "label_status": status,
                    "binary_label": binary,
                }
            )

    out_df = pd.DataFrame(rows, columns=list(HARMONIZED_AST_COLUMNS))
    out_df["binary_label"] = pd.to_numeric(out_df["binary_label"], errors="coerce").astype("Int64")
    return out_df, stats


def harmonize_tabular_ast_records(
    df: pd.DataFrame,
    *,
    source_dataset_id: str = "external_ast",
    intermediate_policy: str = "exclude",
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Harmonize row-level AST records containing MIC, disk diffusion, and standards.

    If ``ast_result`` is missing and only MIC is present without an explicit
    breakpoint standard, the record is flagged as ``Unresolved`` rather than
    applying universal MIC breakpoints.
    """
    if df is None or df.empty:
        return pd.DataFrame(columns=list(HARMONIZED_AST_COLUMNS)), {
            "total_rows": 0,
            "invalid_mic_count": 0,
            "unresolved_count": 0,
            "usable_binary_rs_records": 0,
        }

    rows: list[dict[str, Any]] = []
    invalid_mic = 0
    unresolved = 0
    usable = 0

    for _, r in df.iterrows():
        iso_id = str(r.get("isolate_id") or r.get("biosample_acc") or r.get("sample_id") or "").strip()
        raw_abx = r.get("antibiotic") or r.get("original_antibiotic_name")
        norm_abx = normalize_antibiotic_name(raw_abx)
        raw_res = r.get("ast_result") or r.get("resistance_phenotype")
        interp = interpret_ast_result(raw_res)
        op, mic_num, mic_ok = parse_mic_value(r.get("mic") or r.get("original_mic_value"))
        if not mic_ok:
            invalid_mic += 1

        std = r.get("testing_standard")
        if interp == "Missing" and mic_num is not None:
            interp = "Unresolved"

        if interp == "Resistant":
            binary = 1
            status = "Usable (Binary R=1)"
            usable += 1
        elif interp == "Susceptible":
            binary = 0
            status = "Usable (Binary S=0)"
            usable += 1
        elif interp == "Intermediate":
            binary = pd.NA
            status = (
                "Excluded: Intermediate (not merged into S)"
                if intermediate_policy == "exclude"
                else "Retained: Intermediate"
            )
        else:
            binary = pd.NA
            unresolved += 1
            status = f"Excluded: {interp} (no universal MIC breakpoint applied)"

        rows.append(
            {
                "isolate_id": iso_id,
                "source_dataset_id": source_dataset_id,
                "original_antibiotic_name": raw_abx,
                "normalized_antibiotic": norm_abx,
                "original_ast_result": raw_res if pd.notna(raw_res) else pd.NA,
                "ast_interpretation": interp,
                "original_mic_value": r.get("mic") or r.get("original_mic_value") or pd.NA,
                "mic_operator": op if op is not None else pd.NA,
                "mic_numeric": mic_num if mic_num is not None else pd.NA,
                "disk_diffusion_mm": pd.to_numeric(r.get("disk_diffusion_mm"), errors="coerce"),
                "testing_standard": std if pd.notna(std) else pd.NA,
                "standard_version": r.get("standard_version", pd.NA),
                "source_laboratory": r.get("source_laboratory", pd.NA),
                "label_status": status,
                "binary_label": binary,
            }
        )

    out_df = pd.DataFrame(rows, columns=list(HARMONIZED_AST_COLUMNS))
    out_df["binary_label"] = pd.to_numeric(out_df["binary_label"], errors="coerce").astype("Int64")
    return out_df, {
        "total_rows": int(len(out_df)),
        "invalid_mic_count": invalid_mic,
        "unresolved_count": unresolved,
        "usable_binary_rs_records": usable,
    }
