"""Evaluation metrics and diagnostic curve plotting for ResistAI ML benchmarks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)


def compute_classification_metrics(
    y_true: np.ndarray,
    y_prob_uncal: np.ndarray,
    y_prob_cal: np.ndarray | None = None,
    *,
    threshold: float = 0.5,
) -> dict[str, Any]:
    """Compute comprehensive binary AMR classification metrics on held-out test data."""
    y_true = np.asarray(y_true, dtype=int)
    y_prob_uncal = np.asarray(y_prob_uncal, dtype=float)
    probs_for_pred = np.asarray(y_prob_cal, dtype=float) if y_prob_cal is not None else y_prob_uncal
    y_pred = (probs_for_pred >= threshold).astype(int)

    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    specificity = float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0
    sensitivity = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0

    has_both_classes = len(np.unique(y_true)) == 2
    roc_auc = float(roc_auc_score(y_true, probs_for_pred)) if has_both_classes else None
    pr_auc = float(average_precision_score(y_true, probs_for_pred)) if has_both_classes else None

    return {
        "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
        "pr_auc": round(pr_auc, 4) if pr_auc is not None else None,
        "sensitivity": round(sensitivity, 4),
        "specificity": round(specificity, 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_true, y_pred)), 4),
        "brier_uncalibrated": round(float(brier_score_loss(y_true, y_prob_uncal)), 4),
        "brier_calibrated": round(float(brier_score_loss(y_true, y_prob_cal)), 4)
        if y_prob_cal is not None
        else None,
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
    }


def save_diagnostic_plots(
    *,
    y_true: np.ndarray,
    y_prob_uncal: np.ndarray,
    y_prob_cal: np.ndarray | None,
    metrics: dict[str, Any],
    title_prefix: str,
    slug: str,
    output_root: Path,
) -> dict[str, str]:
    """Save ROC, PR, calibration, and confusion matrix plots for a benchmark run."""
    saved: dict[str, str] = {}
    y_true = np.asarray(y_true, dtype=int)
    probs = y_prob_cal if y_prob_cal is not None else y_prob_uncal

    # 1. Confusion Matrix
    cm_dir = output_root / "confusion_matrices"
    cm_dir.mkdir(parents=True, exist_ok=True)
    cm = np.array([[metrics["tn"], metrics["fp"]], [metrics["fn"], metrics["tp"]]])
    fig, ax = plt.subplots(figsize=(4.5, 4.0))
    ax.imshow(cm, cmap="Blues")
    for (r, c), val in np.ndenumerate(cm):
        ax.text(c, r, str(val), ha="center", va="center", fontsize=11, fontweight="bold")
    ax.set_xticks([0, 1], labels=["Pred S (0)", "Pred R (1)"])
    ax.set_yticks([0, 1], labels=["True S (0)", "True R (1)"])
    ax.set_title(f"{title_prefix}\nConfusion Matrix")
    fig.tight_layout()
    cm_path = cm_dir / f"{slug}_cm.png"
    fig.savefig(cm_path, dpi=150)
    plt.close(fig)
    saved["confusion_matrix"] = str(cm_path)

    if len(np.unique(y_true)) < 2:
        return saved

    # 2. ROC Curve
    roc_dir = output_root / "roc_curves"
    roc_dir.mkdir(parents=True, exist_ok=True)
    fpr, tpr, _ = roc_curve(y_true, probs)
    fig, ax = plt.subplots(figsize=(5.0, 4.2))
    ax.plot(fpr, tpr, color="#0891B2", lw=2, label=f"ROC-AUC = {metrics['roc_auc']}")
    ax.plot([0, 1], [0, 1], "--", color="#94A3B8")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    ax.set_title(f"{title_prefix} — ROC Curve")
    ax.legend(loc="lower right")
    fig.tight_layout()
    roc_path = roc_dir / f"{slug}_roc.png"
    fig.savefig(roc_path, dpi=150)
    plt.close(fig)
    saved["roc_curve"] = str(roc_path)

    # 3. PR Curve
    pr_dir = output_root / "precision_recall_curves"
    pr_dir.mkdir(parents=True, exist_ok=True)
    prec, rec, _ = precision_recall_curve(y_true, probs)
    fig, ax = plt.subplots(figsize=(5.0, 4.2))
    ax.plot(rec, prec, color="#0D9488", lw=2, label=f"PR-AUC = {metrics['pr_auc']}")
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_title(f"{title_prefix} — Precision-Recall Curve")
    ax.legend(loc="lower left")
    fig.tight_layout()
    pr_path = pr_dir / f"{slug}_pr.png"
    fig.savefig(pr_path, dpi=150)
    plt.close(fig)
    saved["pr_curve"] = str(pr_path)

    # 4. Calibration Curve
    cal_dir = output_root / "calibration_plots"
    cal_dir.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(5.0, 4.2))
    frac_u, mean_u = calibration_curve(y_true, y_prob_uncal, n_bins=8, strategy="uniform")
    ax.plot(mean_u, frac_u, "s-", color="#6366F1", label=f"Uncalibrated (Brier={metrics['brier_uncalibrated']})")
    if y_prob_cal is not None:
        frac_c, mean_c = calibration_curve(y_true, y_prob_cal, n_bins=8, strategy="uniform")
        ax.plot(mean_c, frac_c, "o-", color="#0891B2", label=f"Calibrated (Brier={metrics['brier_calibrated']})")
    ax.plot([0, 1], [0, 1], "--", color="#94A3B8")
    ax.set_xlabel("Mean Predicted Probability")
    ax.set_ylabel("Fraction of Positives (R)")
    ax.set_title(f"{title_prefix} — Calibration")
    ax.legend(loc="upper left")
    fig.tight_layout()
    cal_path = cal_dir / f"{slug}_cal.png"
    fig.savefig(cal_path, dpi=150)
    plt.close(fig)
    saved["calibration_plot"] = str(cal_path)

    return saved
