from __future__ import annotations

from datetime import date
from typing import Iterable

from shapely.geometry import base


def geometry_intersection(aoi: base.BaseGeometry, footprint: base.BaseGeometry) -> dict:
    if aoi.is_empty or footprint.is_empty:
        return {
            "intersects": False,
            "intersection_area_km2": 0.0,
            "footprint_fraction": 0.0,
        }
    intersection = aoi.intersection(footprint)
    if intersection.is_empty:
        return {
            "intersects": False,
            "intersection_area_km2": 0.0,
            "footprint_fraction": 0.0,
        }
    return {
        "intersects": True,
        "intersection_area_km2": intersection.area / 1_000_000,
        "footprint_fraction": (
            intersection.area / footprint.area
            if footprint.area > 0
            else 0.0
        ),
    }


def intersecting_acquisitions(
    aoi: base.BaseGeometry,
    acquisitions: Iterable[dict],
) -> list[dict]:
    matches = []
    for acquisition in acquisitions:
        footprint = acquisition.get("_footprint_geometry")
        if footprint is None:
            continue
        assessment = geometry_intersection(aoi, footprint)
        if assessment["intersects"]:
            matches.append({
                **acquisition,
                "intersection": assessment,
            })
    return matches


def temporal_pairs(
    optical_dates: Iterable[date],
    radar_dates: Iterable[date],
    *,
    tolerance_days: int,
) -> list[dict]:
    pairs = []
    for optical in optical_dates:
        nearby = [
            radar
            for radar in radar_dates
            if abs((radar - optical).days) <= tolerance_days
        ]
        for radar in nearby:
            pairs.append({
                "sentinel2_date": optical.isoformat(),
                "sentinel1_rtc_date": radar.isoformat(),
                "separation_days": abs((radar - optical).days),
            })
    return pairs
