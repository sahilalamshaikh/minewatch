from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np


class ProcessingConfigurationError(ValueError):
    pass


def temporal_windows(
    start_date: date,
    end_date: date,
    *,
    window_months: int = 12,
) -> list[tuple[date, date]]:
    if window_months not in (3, 6, 12):
        raise ProcessingConfigurationError("window_months must be 3, 6 or 12")
    if end_date < start_date:
        raise ProcessingConfigurationError("end_date cannot precede start_date")
    windows: list[tuple[date, date]] = []
    year = start_date.year
    while year <= end_date.year:
        first_month = start_date.month if year == start_date.year else 1
        last_month = end_date.month if year == end_date.year else 12
        for month in range(first_month, last_month + 1, window_months):
            stop_month = min(month + window_months - 1, 12)
            if year == end_date.year:
                stop_month = min(stop_month, last_month)
            window_start = date(year, month, 1)
            window_end = date(year, stop_month, 28)
            while True:
                try:
                    return_end = date(year, stop_month, window_end.day)
                    import calendar
                    return_end = date(year, stop_month, calendar.monthrange(year, stop_month)[1])
                    break
                except ValueError:
                    window_end = date(year, stop_month, window_end.day - 1)
            if window_start <= end_date and window_end >= start_date:
                windows.append((max(window_start, start_date), min(return_end, end_date)))
        year += 1
    return windows


def baseline_disturbance_mask(
    ndvi_change: np.ndarray,
    bsi_change: np.ndarray,
    vv_change: np.ndarray | None = None,
    vh_change: np.ndarray | None = None,
    *,
    ndvi_reduction: float = -0.10,
    bsi_increase: float = 0.10,
    radar_change_db: float = 2.0,
    require_radar: bool = False,
) -> np.ndarray:
    if ndvi_reduction >= 0 or bsi_increase <= 0:
        raise ProcessingConfigurationError("NDVI and BSI thresholds are incompatible")
    optical = (
        np.isfinite(ndvi_change)
        & np.isfinite(bsi_change)
        & (ndvi_change <= ndvi_reduction)
        & (bsi_change >= bsi_increase)
    )
    if not require_radar:
        return optical
    if vv_change is None or vh_change is None:
        raise ProcessingConfigurationError("VV and VH changes are required when require_radar=true")
    radar = (
        np.isfinite(vv_change)
        & np.isfinite(vh_change)
        & ((np.abs(vv_change) >= radar_change_db) | (np.abs(vh_change) >= radar_change_db))
    )
    return optical & radar


def threshold_sensitivity(
    ndvi_change: np.ndarray,
    bsi_change: np.ndarray,
    *,
    ndvi_values: list[float] = [-0.05, -0.10, -0.15, -0.20],
    bsi_values: list[float] = [0.05, 0.10, 0.15, 0.20],
) -> dict[str, Any]:
    rows = []
    for ndvi_threshold in ndvi_values:
        for bsi_threshold in bsi_values:
            mask = baseline_disturbance_mask(
                ndvi_change,
                bsi_change,
                ndvi_reduction=ndvi_threshold,
                bsi_increase=bsi_threshold,
            )
            rows.append(
                {
                    "ndvi_reduction": ndvi_threshold,
                    "bsi_increase": bsi_threshold,
                    "candidate_pixels": int(np.count_nonzero(mask)),
                    "candidate_fraction": float(np.mean(mask)),
                }
            )
    return {"method": "ndvi_bsi_threshold_sensitivity", "rows": rows}


def load_processing_config(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Processing configuration not found: {path}")
    with path.open(encoding="utf-8") as file:
        return json.load(file)
