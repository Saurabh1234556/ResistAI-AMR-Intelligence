"""Explainable AI (XAI) package for ResistAI AMR predictive models."""

from src.ml.explainability.biological_mapping import (
    FEATURE_CATEGORY_LABELS,
    annotate_features_with_catalog,
    classify_feature_category,
    load_reference_gene_catalog,
)
from src.ml.explainability.feature_importance import (
    compute_global_importance,
    summarize_category_contributions,
)
from src.ml.explainability.local_explanations import explain_representative_isolates
from src.ml.explainability.shap_explainer import compute_shap_explanations
from src.ml.explainability.stability import evaluate_cross_fold_stability
from src.ml.explainability.xai_report import run_phase3_3_xai

__all__ = [
    "FEATURE_CATEGORY_LABELS",
    "annotate_features_with_catalog",
    "classify_feature_category",
    "compute_global_importance",
    "compute_shap_explanations",
    "evaluate_cross_fold_stability",
    "explain_representative_isolates",
    "load_reference_gene_catalog",
    "run_phase3_3_xai",
    "summarize_category_contributions",
]
