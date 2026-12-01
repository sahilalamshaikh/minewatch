from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Iterable

import geopandas as gpd
import pandas as pd


REFERENCE_CLASSES = {
    "mining_disturbance": 1,
    "non_mining_disturbance": 2,
    "stable": 3,
    "uncertain": 4,
}


@dataclass(frozen=True)
class ReferenceObservation:
    geometry: object
    class_name: str
    observation_date: date
    source: str
    confidence: str
    reviewer: str
    evidence: str


def load_reference_observations(path: str | Path) -> gpd.GeoDataFrame:
    frame = gpd.read_file(path)
    required = {
        "sample_id",
        "spatial_partition",
        "class_name",
        "observation_date",
        "source",
        "confidence",
        "reviewer",
        "evidence",
        "verification_status",
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Reference dataset missing fields: {sorted(missing)}")
    if frame.crs is None:
        raise ValueError("Reference dataset CRS is required")

    frame["class_name"] = frame["class_name"].astype(str)
    unknown = sorted(set(frame["class_name"]) - set(REFERENCE_CLASSES))
    if unknown:
        raise ValueError(f"Unknown reference classes: {unknown}")

    frame = frame[frame["class_name"] != "uncertain"].copy()
    frame["observation_date"] = pd.to_datetime(frame["observation_date"], errors="raise").dt.date
    frame["confidence"] = frame["confidence"].astype(str).str.lower()
    if not set(frame["confidence"]).issubset({"low", "medium", "high"}):
        raise ValueError("Reference confidence must be low, medium or high")
    if frame.geometry.is_empty.any() or not frame.geometry.is_valid.all():
        raise ValueError("Reference dataset contains empty or invalid geometry")
    if frame["sample_id"].isna().any() or frame["sample_id"].duplicated().any():
        raise ValueError("Reference sample_id values are required and unique")
    if not set(frame["verification_status"].str.lower()).issubset(
        {"unverified", "reviewed", "independently_verified"}
    ):
        raise ValueError("Unknown reference verification status")
    frame = frame[
        frame["verification_status"].str.lower() == "independently_verified"
    ].copy()
    return frame
