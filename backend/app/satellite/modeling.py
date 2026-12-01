from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any, Iterable

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import GroupKFold


EXPERIMENT_FEATURES = {
    "sentinel2": ["ndvi", "bsi", "ndvi_change", "bsi_change", "blue", "red", "nir", "swir1", "swir2"],
    "sentinel1": ["vv", "vh", "vv_vh_ratio", "vv_change", "vh_change"],
    "combined": [
        "ndvi",
        "bsi",
        "ndvi_change",
        "bsi_change",
        "vv",
        "vh",
        "vv_vh_ratio",
        "vv_change",
        "vh_change",
        "quality",
    ],
}


def validate_feature_matrix(features: np.ndarray, groups: np.ndarray, labels: np.ndarray) -> None:
    features = np.asarray(features)
    labels = np.asarray(labels)
    groups = np.asarray(groups)
    if features.ndim != 2:
        raise ValueError("Feature matrix must be two-dimensional")
    if len(features) != len(labels) or len(features) != len(groups):
        raise ValueError("Features, labels and spatial groups must have equal lengths")
    if len(features) < 2:
        raise ValueError("At least two reference observations are required")
    if len(np.unique(groups)) < 2:
        raise ValueError("Spatially disjoint validation requires at least two groups")
    if not np.isfinite(features).all():
        raise ValueError("Feature matrix contains NaN or infinite values")
    if len(np.unique(labels)) < 2:
        raise ValueError("At least two reference classes are required")


def spatial_partition(groups: np.ndarray, n_splits: int = 5) -> Iterable[tuple[np.ndarray, np.ndarray]]:
    groups = np.asarray(groups)
    unique_groups = np.unique(groups)
    if len(unique_groups) < 2:
        raise ValueError("Spatial partition requires at least two unique groups")
    effective_splits = min(n_splits, len(unique_groups))
    for train, test in GroupKFold(n_splits=effective_splits).split(
        np.zeros((len(groups), 1)),
        groups=groups,
    ):
        yield train, test


def create_model(model_name: str, *, seed: int = 42) -> Any:
    if model_name == "logistic_regression":
        return LogisticRegression(max_iter=1000, class_weight="balanced", random_state=seed)
    if model_name == "random_forest":
        return RandomForestClassifier(
            n_estimators=300,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=seed,
            n_jobs=-1,
        )
    if model_name == "gradient_boosting":
        return GradientBoostingClassifier(random_state=seed)
    raise ValueError(f"Unsupported model: {model_name}")


def evaluate_predictions(
    labels: np.ndarray,
    predictions: np.ndarray,
    *,
    positive_class: int = 1,
) -> dict[str, Any]:
    binary_labels = np.asarray(labels) == positive_class
    binary_predictions = np.asarray(predictions) == positive_class
    cm = confusion_matrix(binary_labels, binary_predictions, labels=[False, True])
    return {
        "precision": float(precision_score(binary_labels, binary_predictions, zero_division=0)),
        "recall": float(recall_score(binary_labels, binary_predictions, zero_division=0)),
        "f1": float(f1_score(binary_labels, binary_predictions, zero_division=0)),
        "iou": (
            float(cm[1, 1] / max(1, cm[1, 1] + cm[0, 1] + cm[1, 0]))
            if cm.size == 4
            else None
        ),
        "confusion_matrix": cm.tolist(),
        "sample_count": int(len(labels)),
        "positive_class": positive_class,
    }


def save_model(path: str | Path, model: Any, config: dict[str, Any]) -> dict[str, Any]:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as file:
        pickle.dump(model, file)
    metadata = {
        "model_format": "pickle",
        "model_path": str(path),
        "config": config,
    }
    config_path = path.with_suffix(".json")
    config_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata
