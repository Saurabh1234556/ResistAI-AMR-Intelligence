"""Configuration for ResistAI ML dataset engineering pipelines."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class MLDataConfig:
    """Reproducible configuration for ML dataset construction and splitting."""

    random_seed: int = 42
    test_size: float = 0.2
    cv_splits: int = 5
    intermediate_policy: str = "exclude"  # "exclude" or "keep_as_separate_class"
    min_positive_samples: int = 50
    min_negative_samples: int = 50
    target_antibiotics: tuple[str, ...] = (
        "ciprofloxacin",
        "ampicillin",
        "gentamicin",
        "trimethoprim-sulfamethoxazole",
        "tetracycline",
        "ceftriaxone",
        "amoxicillin-clavulanic acid",
        "meropenem",
    )
    output_dir: Path = field(default_factory=lambda: Path("data/processed/ml_datasets"))
