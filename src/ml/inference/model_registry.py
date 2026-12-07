"""Versioned model registry and Phase 3.2.1 model packaging for ResistAI inference."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from src.ml.benchmark import select_outer_bioproject_split
from src.ml.config import MLDataConfig
from src.ml.explainability.shap_explainer import _stratified_subsample
from src.ml.inference.prediction_schema import ModelRegistryEntry
from src.ml.preprocessing import build_preprocessing_pipeline, select_feature_block
from src.ml.trainers import train_with_grouped_cv_and_calibration

DEFAULT_MODELS_DIR = Path("data/processed/ml_experiments/phase3_4_models")
DEFAULT_REGISTRY_PATH = DEFAULT_MODELS_DIR / "registry.json"


def compute_file_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest for a local artifact file."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class ModelRegistry:
    """Validated, versioned registry of trained ResistAI AMR inference models."""

    def __init__(self, entries: dict[str, ModelRegistryEntry], registry_path: Path | None = None) -> None:
        self._entries = entries
        self.registry_path = registry_path

    @classmethod
    def load(cls, registry_path: str | Path = DEFAULT_REGISTRY_PATH) -> "ModelRegistry":
        path = Path(registry_path)
        if not path.is_file():
            raise FileNotFoundError(f"Model registry not found: {path}")
        raw = json.loads(path.read_text(encoding="utf-8"))
        models_raw = raw.get("models", {})
        entries = {
            abx: ModelRegistryEntry.model_validate(payload)
            for abx, payload in models_raw.items()
        }
        return cls(entries=entries, registry_path=path)

    def list_antibiotics(self, *, include_exploratory: bool = True) -> list[str]:
        if include_exploratory:
            return list(self._entries.keys())
        return [
            abx for abx, e in self._entries.items() if e.validation_tier == "primary"
        ]

    def list_entries(self, *, include_exploratory: bool = True) -> list[ModelRegistryEntry]:
        return [
            e
            for e in self._entries.values()
            if include_exploratory or e.validation_tier == "primary"
        ]

    def get_entry(self, antibiotic: str) -> ModelRegistryEntry:
        """Return exact registry entry for an antibiotic; never substitutes another."""
        key = str(antibiotic).strip().lower()
        for abx, entry in self._entries.items():
            if abx.lower() == key:
                return entry
        supported = ", ".join(self._entries.keys())
        raise KeyError(
            f"Unsupported antibiotic '{antibiotic}'. Supported models: {supported}."
        )


def build_and_package_phase3_4_models(
    *,
    ml_data_dir: str | Path = "data/processed/ml_datasets",
    phase3_2_1_dir: str | Path = "data/processed/ml_experiments/phase3_2_1",
    output_dir: str | Path = DEFAULT_MODELS_DIR,
    model_version: str = "3.2.1-v1",
    config: MLDataConfig | None = None,
) -> ModelRegistry:
    """Package Phase 3.2.1 validated models, backgrounds, and registry.json for inference."""
    cfg = config or MLDataConfig()
    data_root = Path(ml_data_dir)
    p321_root = Path(phase3_2_1_dir)
    out_root = Path(output_dir)
    bg_dir = out_root / "backgrounds"
    out_root.mkdir(parents=True, exist_ok=True)
    bg_dir.mkdir(parents=True, exist_ok=True)

    revised_df = pd.read_csv(p321_root / "revised_benchmark_results.tsv", sep="\t")
    X_all = pd.read_csv(data_root / "genomic_features.csv.gz", index_col=0)
    iso_df = pd.read_csv(
        data_root / "ml_isolates.tsv",
        sep="\t",
        usecols=["sample_id", "bioproject_acc"],
        dtype=str,
        keep_default_na=False,
    ).set_index("sample_id")
    ast_df = pd.read_csv(
        data_root / "harmonized_ast_labels.tsv.gz",
        sep="\t",
        usecols=["isolate_id", "normalized_antibiotic", "binary_label"],
    )
    dm = json.loads((data_root / "dataset_manifest.json").read_text(encoding="utf-8"))
    dataset_version = str(dm.get("created_at_utc", "ml_datasets_v1"))

    entries: dict[str, ModelRegistryEntry] = {}

    for _, row in revised_df.iterrows():
        abx = str(row["antibiotic"])
        tier = str(row["validation_tier"])
        block_id = str(row["selected_feature_block"])
        model_name = str(row["selected_model"])
        use_cal = bool(row["calibration_improved_or_neutral"])
        slug = f"{abx.replace(' ', '_')}_{block_id}_{model_name}"

        usable = ast_df[
            (ast_df["normalized_antibiotic"] == abx) & (ast_df["binary_label"].notna())
        ].drop_duplicates("isolate_id")
        usable = usable[usable["isolate_id"].isin(X_all.index)].set_index("isolate_id")
        y_abx = usable["binary_label"].astype(int)
        g_abx = iso_df.loc[usable.index, "bioproject_acc"]

        outer = select_outer_bioproject_split(
            X_all.loc[usable.index],
            y_abx,
            g_abx,
            n_splits=cfg.cv_splits,
            seed=cfg.random_seed,
            min_test_bioprojects=2,
        )
        X_block = select_feature_block(X_all.loc[usable.index], block_id)
        X_tr = X_block.iloc[outer["train_idx"]]
        y_tr = y_abx.iloc[outer["train_idx"]]
        g_tr = g_abx.iloc[outer["train_idx"]]

        fit_res = train_with_grouped_cv_and_calibration(
            X_tr,
            y_tr,
            g_tr,
            X_test=None,
            model_name=model_name,
            inner_splits=3,
            seed=cfg.random_seed,
        )

        # Save small 200-row training background sample for on-demand SHAP
        bg_df = _stratified_subsample(X_tr, y_tr, max_samples=200, seed=cfg.random_seed)
        bg_path = bg_dir / f"{slug}_bg.csv.gz"
        bg_df.to_csv(bg_path, compression="gzip")

        cal_status = (
            "sigmoid_calibrated (training-only CV)"
            if use_cal
            else f"uncalibrated_preferred (calibration degraded Brier {row['brier_uncalibrated']} -> {row['brier_calibrated']})"
        )

        limitations = [
            "Research/surveillance prediction only; not clinically validated for patient treatment.",
            "Training dataset is dominated by three NCBI BioProjects (PRJNA292663, PRJNA809394, PRJNA966974).",
        ]
        if tier == "exploratory_only":
            limitations.append(
                "EXPLORATORY ONLY: Severe class imbalance (1.62% resistant; 104 R / 6,325 S) and high cross-fold variance."
            )
        if not use_cal:
            limitations.append(
                "Outputs uncalibrated model probabilities because post-hoc sigmoid calibration degraded outer-test Brier score."
            )

        required_features = list(X_block.columns)
        bundle_meta: dict[str, Any] = {
            "antibiotic": abx,
            "validation_tier": tier,
            "model_algorithm": model_name,
            "feature_block": block_id,
            "required_features": required_features,
            "model_version": model_version,
            "use_calibrated_probabilities": use_cal,
            "calibration_status": cal_status,
            "default_threshold": 0.5,
            "random_seed": cfg.random_seed,
        }
        artifact_path = out_root / f"{slug}.joblib"
        joblib.dump(
            {
                "uncalibrated_model": fit_res["uncalibrated_model"],
                "calibrated_model": fit_res["calibrated_model"],
                "metadata": bundle_meta,
            },
            artifact_path,
        )
        sha256 = compute_file_sha256(artifact_path)

        eval_meta = {
            "inner_cv_pr_auc": float(row["inner_cv_pr_auc"]),
            "holdout_roc_auc": float(row["roc_auc"]),
            "holdout_pr_auc": float(row["pr_auc"]),
            "holdout_f1": float(row["f1"]),
            "brier_uncalibrated": float(row["brier_uncalibrated"]),
            "brier_calibrated": float(row["brier_calibrated"]),
            "outer_5fold_pr_auc_mean": float(row["outer_5fold_pr_auc_mean"]),
            "outer_5fold_pr_auc_sd": float(row["outer_5fold_pr_auc_sd"]),
            "test_bioprojects": int(row["test_bioprojects"]),
            "train_n": int(row["train_n"]),
            "test_n": int(row["test_n"]),
            "best_params": json.loads(str(row["best_params"])),
        }

        prep = build_preprocessing_pipeline(scale=(model_name in {"LogisticRegression", "SVM"}))
        entries[abx] = ModelRegistryEntry(
            antibiotic=abx,
            validation_tier=tier,
            model_algorithm=model_name,
            feature_block=block_id,
            model_artifact_path=str(artifact_path),
            background_artifact_path=str(bg_path),
            required_features=required_features,
            n_features=len(required_features),
            preprocessing_config={
                "steps": [name for name, _ in prep.steps],
                "scaling_applied": model_name in {"LogisticRegression", "SVM"},
            },
            training_dataset_version=dataset_version,
            training_evaluation_metadata=eval_meta,
            calibration_status=cal_status,
            use_calibrated_probabilities=use_cal,
            default_threshold=0.5,
            model_version=model_version,
            artifact_sha256=sha256,
            known_limitations=limitations,
        )

    reg_path = out_root / "registry.json"
    reg_payload = {
        "registry_version": "3.4.0",
        "authoritative_selection_source": str(p321_root / "revised_benchmark_results.tsv"),
        "models": {abx: entry.model_dump() for abx, entry in entries.items()},
    }
    reg_path.write_text(json.dumps(reg_payload, indent=2), encoding="utf-8")
    return ModelRegistry(entries=entries, registry_path=reg_path)
