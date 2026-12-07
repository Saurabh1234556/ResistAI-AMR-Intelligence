"""Lightweight JSON-based experiment tracking for ResistAI ML benchmarks."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.reporting.report_generator import get_environment_versions


class ExperimentTracker:
    """Append-only JSON experiment log recording runs, splits, and checksums."""

    def __init__(self, manifest_path: str | Path) -> None:
        self.manifest_path = Path(manifest_path)
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        self.runs: list[dict[str, Any]] = []

    def log_run(
        self,
        *,
        experiment_id: str,
        antibiotic: str,
        feature_block: str,
        model_name: str,
        hyperparameters: dict[str, Any],
        random_seed: int,
        split_summary: dict[str, Any],
        metrics: dict[str, Any],
        dataset_checksum: str,
        feature_count: int,
    ) -> dict[str, Any]:
        record = {
            "experiment_id": experiment_id,
            "antibiotic": antibiotic,
            "feature_block": feature_block,
            "model_name": model_name,
            "hyperparameters": hyperparameters,
            "random_seed": random_seed,
            "split_summary": split_summary,
            "metrics": metrics,
            "dataset_checksum": dataset_checksum,
            "feature_count": feature_count,
            "software_versions": get_environment_versions(),
            "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        self.runs.append(record)
        return record

    def save(self) -> Path:
        payload = {
            "tracker_version": "1.0",
            "total_runs": len(self.runs),
            "runs": self.runs,
        }
        self.manifest_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return self.manifest_path
