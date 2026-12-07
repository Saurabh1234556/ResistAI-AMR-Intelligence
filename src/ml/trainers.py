"""Modular ML model trainers with BioProject-grouped CV tuning and calibration."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.svm import SVC
from xgboost import XGBClassifier

from src.ml.preprocessing import build_preprocessing_pipeline

MODEL_NAMES: tuple[str, ...] = (
    "LogisticRegression",
    "RandomForest",
    "XGBoost",
    "SVM",
)


def _build_estimator_and_grid(
    model_name: str,
    *,
    pos_weight: float,
    seed: int,
) -> tuple[Pipeline, dict[str, list[Any]]]:
    if model_name == "LogisticRegression":
        prep = build_preprocessing_pipeline(scale=True)
        clf = LogisticRegression(
            class_weight="balanced",
            max_iter=1000,
            solver="liblinear",
            random_state=seed,
        )
        grid = {"model__C": [0.1, 1.0, 10.0]}
    elif model_name == "RandomForest":
        prep = build_preprocessing_pipeline(scale=False)
        clf = RandomForestClassifier(
            n_estimators=150,
            class_weight="balanced_subsample",
            n_jobs=2,
            random_state=seed,
        )
        grid = {"model__max_depth": [12, None], "model__min_samples_leaf": [1, 3]}
    elif model_name == "XGBoost":
        prep = build_preprocessing_pipeline(scale=False)
        clf = XGBClassifier(
            n_estimators=150,
            scale_pos_weight=pos_weight,
            eval_metric="logloss",
            n_jobs=2,
            random_state=seed,
        )
        grid = {"model__max_depth": [4, 6], "model__learning_rate": [0.05, 0.1]}
    elif model_name == "SVM":
        prep = build_preprocessing_pipeline(scale=True)
        clf = SVC(
            kernel="rbf",
            class_weight="balanced",
            probability=True,
            cache_size=1000,
            random_state=seed,
        )
        grid = {"model__C": [1.0, 5.0]}
    else:
        raise ValueError(f"Unsupported model '{model_name}'. Expected one of {MODEL_NAMES}.")

    pipe = Pipeline([("prep", prep), ("model", clf)])
    return pipe, grid


def train_with_grouped_cv_and_calibration(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    groups_train: pd.Series | None,
    X_test: pd.DataFrame | None = None,
    *,
    model_name: str,
    inner_splits: int = 3,
    seed: int = 42,
) -> dict[str, Any]:
    """Tune hyperparameters and fit calibration strictly on training data.

    Never touches ``X_test`` during preprocessing, tuning, or calibration.
    When ``X_test`` is ``None``, no test predictions are computed.
    """
    y_arr = y_train.to_numpy(dtype=int)
    pos = int((y_arr == 1).sum())
    neg = int((y_arr == 0).sum())
    pos_weight = float(neg / pos) if pos > 0 else 1.0

    pipe, param_grid = _build_estimator_and_grid(model_name, pos_weight=pos_weight, seed=seed)

    use_groups = (
        groups_train is not None
        and groups_train.notna().all()
        and groups_train.nunique() >= inner_splits
    )
    if use_groups:
        cv = StratifiedGroupKFold(n_splits=inner_splits, shuffle=True, random_state=seed)
        cv_arg = list(cv.split(X_train, y_arr, groups_train))
    else:
        cv = StratifiedKFold(n_splits=inner_splits, shuffle=True, random_state=seed)
        cv_arg = list(cv.split(X_train, y_arr))

    search = GridSearchCV(
        estimator=pipe,
        param_grid=param_grid,
        scoring="average_precision",
        cv=cv_arg,
        n_jobs=1,
        refit=True,
    )
    search.fit(X_train, y_arr)
    best_model = search.best_estimator_
    y_prob_uncal = best_model.predict_proba(X_test)[:, 1] if X_test is not None else None

    # Post-hoc Platt/sigmoid calibration fitted strictly on training data via CV
    cal_cv = cv_arg if len(cv_arg) >= 2 else 3
    calibrator = CalibratedClassifierCV(
        estimator=Pipeline(
            [
                ("prep", build_preprocessing_pipeline(scale=(model_name in {"LogisticRegression", "SVM"}))),
                ("model", best_model.named_steps["model"]),
            ]
        ),
        method="sigmoid",
        cv=cal_cv,
    )
    calibrator.fit(X_train, y_arr)
    y_prob_cal = calibrator.predict_proba(X_test)[:, 1] if X_test is not None else None

    return {
        "uncalibrated_model": best_model,
        "calibrated_model": calibrator,
        "best_params": search.best_params_,
        "inner_cv_pr_auc": round(float(search.best_score_), 4),
        "y_prob_uncal": y_prob_uncal,
        "y_prob_cal": y_prob_cal,
        "grouping_controlled_inner_cv": bool(use_groups),
    }
