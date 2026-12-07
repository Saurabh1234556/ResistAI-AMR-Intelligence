"""Group-aware, stratified splitting and data-leakage detection for ResistAI ML."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold


def detect_split_leakage(
    train_ids: list[str] | set[str],
    test_ids: list[str] | set[str],
    *,
    train_groups: list[str] | set[str] | None = None,
    test_groups: list[str] | set[str] | None = None,
) -> dict[str, Any]:
    """Check for isolate ID or group overlap between training and test partitions."""
    t_set = set(map(str, train_ids))
    v_set = set(map(str, test_ids))
    id_overlap = sorted(t_set & v_set)

    group_overlap: list[str] = []
    if train_groups is not None and test_groups is not None:
        tg = {str(g) for g in train_groups if pd.notna(g) and str(g) != ""}
        vg = {str(g) for g in test_groups if pd.notna(g) and str(g) != ""}
        group_overlap = sorted(tg & vg)

    return {
        "has_leakage": len(id_overlap) > 0 or len(group_overlap) > 0,
        "isolate_overlap_count": len(id_overlap),
        "group_overlap_count": len(group_overlap),
        "sample_overlapping_ids": id_overlap[:10],
        "sample_overlapping_groups": group_overlap[:10],
    }


def create_reproducible_splits(
    X: pd.DataFrame,
    y: pd.Series,
    *,
    groups: pd.Series | None = None,
    n_splits: int = 5,
    seed: int = 42,
) -> dict[str, Any]:
    """Create reproducible CV splits using StratifiedGroupKFold when groups are valid.

    Explicitly reports ``grouping_controlled=False`` when grouping identifiers
    are unavailable, rather than claiming study/phylogenetic control.
    """
    if len(X) != len(y):
        raise ValueError(f"Feature/label length mismatch: {len(X)} != {len(y)}.")
    if len(X) < n_splits:
        raise ValueError(f"Insufficient samples ({len(X)}) for {n_splits}-fold splitting.")

    use_groups = (
        groups is not None
        and groups.notna().all()
        and groups.nunique() >= n_splits
    )

    if use_groups:
        splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
        folds = list(splitter.split(X, y, groups))
        strategy = "StratifiedGroupKFold"
    else:
        splitter = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)
        folds = list(splitter.split(X, y))
        strategy = "StratifiedKFold (no group control)"

    # Verify zero leakage on every fold
    for fold_idx, (tr_idx, te_idx) in enumerate(folds):
        tr_ids = X.index[tr_idx].tolist()
        te_ids = X.index[te_idx].tolist()
        tr_grp = groups.iloc[tr_idx].tolist() if use_groups and groups is not None else None
        te_grp = groups.iloc[te_idx].tolist() if use_groups and groups is not None else None
        leak = detect_split_leakage(tr_ids, te_ids, train_groups=tr_grp, test_groups=te_grp)
        if leak["has_leakage"]:
            raise RuntimeError(f"Leakage detected in fold {fold_idx}: {leak}")

    return {
        "strategy": strategy,
        "grouping_controlled": bool(use_groups),
        "n_splits": n_splits,
        "seed": seed,
        "folds": [(np.asarray(tr), np.asarray(te)) for tr, te in folds],
    }
