"""CSV, Excel (XLSX), and A4 PDF export utilities for ResistAI."""

from __future__ import annotations

import io
import textwrap
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import openpyxl
from openpyxl.styles import Font, PatternFill
import pandas as pd


def dataframe_to_csv_bytes(df: pd.DataFrame | None) -> bytes:
    """Serialize a DataFrame to UTF-8 CSV bytes without an index column."""
    if df is None:
        return b""
    return df.to_csv(index=False).encode("utf-8")


def resistance_profile_summary_to_csv_bytes(
    summary: dict[str, pd.DataFrame],
) -> bytes:
    """Combine resistance profile category tables into a single downloadable CSV."""
    frames: list[pd.DataFrame] = []
    category_keys = {
        "by_drug_class": ("drug_class", "Drug Class"),
        "by_mechanism": ("resistance_mechanism", "Resistance Mechanism"),
        "by_gene_family": ("gene_family", "Gene Family"),
        "by_detection_method": ("detection_method", "Detection Method"),
    }

    for key, (col_name, label) in category_keys.items():
        table = summary.get(key)
        if table is not None and not table.empty and col_name in table.columns:
            part = pd.DataFrame(
                {
                    "category_type": label,
                    "category_value": table[col_name],
                    "detection_count": table["count"],
                }
            )
            frames.append(part)

    if not frames:
        return b"category_type,category_value,detection_count\n"
    combined = pd.concat(frames, ignore_index=True)
    return combined.to_csv(index=False).encode("utf-8")


def _sanitize_sheet_name(name: str) -> str:
    invalid = set('[]:*?/\\')
    clean = "".join(ch for ch in name if ch not in invalid).strip()
    return (clean or "Sheet")[:31]


def _write_df_to_sheet(ws: Any, df: pd.DataFrame) -> None:
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    headers = [str(c) for c in df.columns]
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    for row in df.itertuples(index=False, name=None):
        safe_row = ["" if pd.isna(v) else v for v in row]
        ws.append(safe_row)

    ws.freeze_panes = "A2"
    for col_idx, col_name in enumerate(headers, start=1):
        max_len = len(col_name)
        for row_idx in range(2, min(ws.max_row + 1, 102)):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        col_letter = openpyxl.utils.get_column_letter(col_idx)
        ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 48)


def export_report_to_xlsx_bytes(bundle: dict[str, Any]) -> bytes:
    """Export a generated report bundle into an in-memory XLSX workbook."""
    if not isinstance(bundle, dict) or "reproducibility" not in bundle:
        raise ValueError("Invalid report bundle: missing 'reproducibility' metadata.")

    repro = bundle["reproducibility"]
    wb = openpyxl.Workbook()
    # Replace default sheet with Dataset Summary
    ws_summary = wb.active
    ws_summary.title = "Dataset Summary"

    summary_rows = [
        ("Report Type", bundle.get("report_type", "Unavailable")),
        ("Dataset ID", repro.get("dataset_id", "Unavailable")),
        ("Dataset Name", repro.get("dataset_name", "Unavailable")),
        ("Provenance", repro.get("provenance", "Unavailable")),
        ("Source", repro.get("source", "Unavailable")),
        ("Source Filename", repro.get("source_filename", "Unavailable")),
        ("Records", repro.get("record_count", 0)),
        ("Samples", repro.get("sample_count", 0)),
        ("Generated At", repro.get("generated_at", "Unavailable")),
        ("Disclaimer", bundle.get("disclaimer", "")),
    ]
    for idx, bullet in enumerate(bundle.get("summary_bullets", []), start=1):
        summary_rows.append((f"Summary {idx}", bullet))
    for idx, lim in enumerate(bundle.get("limitations", []), start=1):
        summary_rows.append((f"Limitation {idx}", lim))

    _write_df_to_sheet(
        ws_summary,
        pd.DataFrame(summary_rows, columns=["Field", "Value"]),
    )

    # Relevant analytical sheets
    tables: dict[str, pd.DataFrame] = bundle.get("tables", {})
    for sheet_label, tbl in tables.items():
        if tbl is None or tbl.empty:
            continue
        ws = wb.create_sheet(title=_sanitize_sheet_name(sheet_label))
        _write_df_to_sheet(ws, tbl)

    # Reproducibility & Environment Metadata sheet
    ws_meta = wb.create_sheet(title="Metadata")
    meta_rows: list[tuple[str, Any]] = [
        ("ResistAI Version", repro.get("resistai_version", "Unavailable")),
        ("Tool Version", repro.get("tool_version", "Unavailable")),
        ("Random Seed", repro.get("random_seed", "N/A")),
        ("Filters Applied", str(repro.get("filters_applied", {}))),
        ("Threshold Settings", str(repro.get("threshold_settings", {}))),
        ("Statistical Methods", "; ".join(repro.get("statistical_methods", []))),
        ("Data Dependency Note", repro.get("data_dependency_note", "")),
    ]
    for lib, ver in repro.get("environment_versions", {}).items():
        meta_rows.append((f"Library: {lib}", ver))
    for idx, ref in enumerate(bundle.get("references", []), start=1):
        meta_rows.append((f"Reference {idx}", ref))

    _write_df_to_sheet(ws_meta, pd.DataFrame(meta_rows, columns=["Key", "Value"]))

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _new_a4_page(title: str, subtitle: str = "") -> tuple[plt.Figure, plt.Axes]:
    fig = plt.figure(figsize=(8.27, 11.69))  # A4 portrait in inches
    fig.patch.set_facecolor("#FFFFFF")
    ax = fig.add_axes([0.07, 0.07, 0.86, 0.84])
    ax.axis("off")

    fig.text(
        0.07,
        0.955,
        "ResistAI — Antimicrobial Resistance Intelligence Platform",
        fontsize=10,
        fontweight="bold",
        color="#0F766E",
    )
    fig.text(0.07, 0.93, title, fontsize=15, fontweight="bold", color="#0F172A")
    if subtitle:
        fig.text(0.07, 0.908, subtitle, fontsize=9.5, color="#475569")
    return fig, ax


def _add_page_footer(fig: plt.Figure, page_num: int, total_pages: int, repro: dict[str, Any]) -> None:
    footer = (
        f"ResistAI v{repro.get('resistai_version', '0.5.0')}  |  "
        f"Provenance: {repro.get('provenance', 'Unavailable')}  |  "
        f"Generated: {repro.get('generated_at', '')}  |  "
        f"Page {page_num} of {total_pages}"
    )
    fig.text(0.07, 0.03, footer, fontsize=8, color="#64748B")


def _render_wrapped_lines(
    ax: plt.Axes,
    y: float,
    heading: str,
    lines: list[str],
    width: int = 92,
) -> float:
    ax.text(0.0, y, heading, fontsize=11.5, fontweight="bold", color="#0F172A", va="top")
    y -= 0.028
    for line in lines:
        for wrapped in textwrap.wrap(str(line), width=width) or [""]:
            ax.text(0.01, y, f"• {wrapped}" if wrapped == textwrap.wrap(str(line), width=width)[0] else f"  {wrapped}",
                    fontsize=9, color="#1E293B", va="top")
            y -= 0.021
    return y - 0.015


def _render_table_pages(
    pages: list[plt.Figure],
    title: str,
    df: pd.DataFrame,
    max_rows_per_page: int = 20,
    max_cols: int = 7,
) -> None:
    if df is None or df.empty:
        return
    sub = df.iloc[:, :max_cols].copy()
    total_rows = len(sub)
    for start in range(0, min(total_rows, 80), max_rows_per_page):
        chunk = sub.iloc[start : start + max_rows_per_page]
        fig, ax = _new_a4_page(
            title,
            f"Showing rows {start + 1}–{start + len(chunk)} of {total_rows} (up to {max_cols} columns)",
        )
        cell_text = [
            [textwrap.shorten(str("" if pd.isna(v) else v), width=22, placeholder="...") for v in r]
            for r in chunk.itertuples(index=False, name=None)
        ]
        col_labels = [
            textwrap.shorten(str(c), width=18, placeholder="..") for c in chunk.columns
        ]
        tbl = ax.table(
            cellText=cell_text,
            colLabels=col_labels,
            loc="upper center",
            cellLoc="left",
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(7.5)
        tbl.scale(1.0, 1.35)
        for (r, _c), cell in tbl.get_celld().items():
            if r == 0:
                cell.set_facecolor("#0F172A")
                cell.set_text_props(color="#FFFFFF", fontweight="bold")
            else:
                cell.set_facecolor("#F8FAFC" if r % 2 == 0 else "#FFFFFF")
            cell.set_edgecolor("#CBD5E1")
        pages.append(fig)


def export_report_to_pdf_bytes(bundle: dict[str, Any]) -> bytes:
    """Render a multi-page A4 PDF research report using Matplotlib PdfPages."""
    if not isinstance(bundle, dict) or "reproducibility" not in bundle:
        raise ValueError("Invalid report bundle: missing 'reproducibility' metadata.")

    repro = bundle["reproducibility"]
    pages: list[plt.Figure] = []

    # Page 1: Cover, Reproducibility Metadata, Executive Summary, Limitations
    fig1, ax1 = _new_a4_page(
        str(bundle.get("report_type", "ResistAI Research Report")),
        f"Dataset: {repro.get('dataset_name', 'Unavailable')} ({repro.get('dataset_id', 'Unavailable')})",
    )
    y = 0.98
    meta_lines = [
        f"Provenance: {repro.get('provenance', 'Unavailable')} | Source: {repro.get('source', 'Unavailable')}",
        f"Source File: {repro.get('source_filename', 'Unavailable')} | Tool Version: {repro.get('tool_version', 'Unavailable')}",
        f"Records: {repro.get('record_count', 0)} | Unique Samples: {repro.get('sample_count', 0)} | Random Seed: {repro.get('random_seed', 'N/A')}",
        f"Generated At: {repro.get('generated_at', 'Unavailable')} | ResistAI v{repro.get('resistai_version', '0.5.0')}",
    ]
    y = _render_wrapped_lines(ax1, y, "1. Dataset & Reproducibility Summary", meta_lines)
    y = _render_wrapped_lines(ax1, y, "2. Key Findings & Summary", bundle.get("summary_bullets", []))
    y = _render_wrapped_lines(ax1, y, "3. Analytical Methodology", bundle.get("methodology", []))
    y = _render_wrapped_lines(ax1, y, "4. Limitations & Scientific Disclaimer", [
        *bundle.get("limitations", []),
        bundle.get("disclaimer", ""),
    ])
    pages.append(fig1)

    # Embedded chart page when chart data is available
    charts_data: dict[str, pd.DataFrame] = bundle.get("charts_data", {})
    chart_specs = [
        ("top_genes", "gene_symbol", "count", "Top Detected Resistance Genes", "#0891B2"),
        ("top_classes", "drug_class", "count", "Antimicrobial Drug-Class Distribution", "#0D9488"),
        ("by_location", "location", "sample_count", "Sample Counts by Location", "#2563EB"),
    ]
    for key, label_col, val_col, chart_title, color in chart_specs:
        cdf = charts_data.get(key)
        if cdf is not None and not cdf.empty and label_col in cdf.columns and val_col in cdf.columns:
            fig_c, ax_c = _new_a4_page(chart_title, f"Dataset: {repro.get('dataset_name', '')}")
            ax_c.axis("on")
            plot_df = cdf.head(15).sort_values(val_col, ascending=True)
            ax_c.barh(plot_df[label_col].astype(str), plot_df[val_col], color=color)
            ax_c.set_xlabel("Count", fontsize=9)
            ax_c.tick_params(axis="both", labelsize=8.5)
            ax_c.grid(axis="x", linestyle="--", alpha=0.35)
            ax_c.set_position([0.26, 0.14, 0.67, 0.70])
            pages.append(fig_c)
            break  # Embed primary relevant chart cleanly without bloating PDF

    # Paginated summary tables (skip huge raw Normalized Records beyond top preview)
    for tbl_name, tbl_df in bundle.get("tables", {}).items():
        if tbl_name == "Normalized Records":
            continue
        _render_table_pages(pages, f"Table: {tbl_name}", tbl_df)

    # Final Page: References & Software Versions
    fig_ref, ax_ref = _new_a4_page(
        "References & Software Environment",
        "Bibliographic citations and verified runtime package versions",
    )
    yr = 0.98
    yr = _render_wrapped_lines(ax_ref, yr, "5. Scientific References", bundle.get("references", []))
    env_lines = [f"{k}: {v}" for k, v in repro.get("environment_versions", {}).items()]
    _render_wrapped_lines(ax_ref, yr, "6. Software Environment Versions", env_lines)
    pages.append(fig_ref)

    total_pages = len(pages)
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        for idx, fig in enumerate(pages, start=1):
            _add_page_footer(fig, idx, total_pages, repro)
            pdf.savefig(fig, dpi=150)
            plt.close(fig)

    return buf.getvalue()
