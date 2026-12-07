"""Model artifact serialization and reproducible loading."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib


def save_model_artifact(
    model: Any,
    metadata: dict[str, Any],
    artifact_dir: str | Path,
    slug: str,
) -> tuple[Path, Path]:
    """Serialize a trained model pipeline alongside its JSON metadata."""
    out = Path(artifact_dir)
    out.mkdir(parents=True, exist_ok=True)
    model_path = out / f"{slug}.joblib"
    meta_path = out / f"{slug}_metadata.json"

    joblib.dump(model, model_path)
    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return model_path, meta_path


def load_model_artifact(model_path: str | Path) -> tuple[Any, dict[str, Any] | None]:
    """Load a serialized model pipeline and optional JSON sidecar metadata."""
    mpath = Path(model_path)
    if not mpath.is_file():
        raise FileNotFoundError(f"Model artifact not found: {mpath}")
    model = joblib.load(mpath)
    meta_path = mpath.with_name(f"{mpath.stem}_metadata.json")
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else None
    return model, meta
