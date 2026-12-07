"""Leakage-safe feature block selection and sklearn preprocessing pipelines."""

from __future__ import annotations

from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.ml.features import assert_no_phenotype_leakage

FEATURE_BLOCK_EXPERIMENTS: dict[str, tuple[str, ...]] = {
    "E1": ("acq__",),
    "E2": ("mut__",),
    "E3": ("acq__", "mut__"),
    "E4": ("acq__", "mut__", "int__", "fam__", "cls__"),
    "E5": ("fam__",),
    "E6": ("acq__", "int__"),
}

EXPERIMENT_DESCRIPTIONS: dict[str, str] = {
    "E1": "Acquired AMR genes only",
    "E2": "Point mutations only",
    "E3": "Acquired genes + point mutations",
    "E4": "All genomic feature blocks (acq + mut + int + fam + cls)",
    "E5": "Gene-family features only",
    "E6": "Acquired genes + intrinsic determinants",
}


def select_feature_block(
    X: "pd.DataFrame",
    experiment_id: str,
) -> "pd.DataFrame":
    """Select only columns belonging to the requested genomic experiment block."""
    if experiment_id not in FEATURE_BLOCK_EXPERIMENTS:
        raise ValueError(
            f"Unknown experiment_id '{experiment_id}'. Expected one of: {', '.join(FEATURE_BLOCK_EXPERIMENTS)}."
        )
    prefixes = FEATURE_BLOCK_EXPERIMENTS[experiment_id]
    cols = [c for c in X.columns if any(str(c).startswith(p) for p in prefixes)]
    if not cols:
        raise ValueError(f"No features found for experiment '{experiment_id}' ({prefixes}).")
    assert_no_phenotype_leakage(cols)
    return X.loc[:, cols].copy()


def build_preprocessing_pipeline(*, scale: bool = False) -> Pipeline:
    """Create a scikit-learn preprocessing pipeline fitted exclusively on training folds."""
    steps: list[tuple[str, object]] = [
        ("imputer", SimpleImputer(strategy="constant", fill_value=0)),
    ]
    if scale:
        steps.append(("scaler", StandardScaler()))
    return Pipeline(steps)
