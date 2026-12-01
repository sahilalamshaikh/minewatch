from datetime import date

from shapely.geometry import box

from app.geospatial.intersection import (
    geometry_intersection,
    intersecting_acquisitions,
    temporal_pairs,
)


def test_geometry_intersection_is_explicit():
    aoi = box(0, 0, 10, 10)
    intersection = geometry_intersection(aoi, box(5, 5, 15, 15))
    assert intersection["intersects"] is True
    assert intersection["footprint_fraction"] == 0.25

    no_overlap = geometry_intersection(aoi, box(20, 20, 30, 30))
    assert no_overlap["intersects"] is False


def test_acquisition_intersection_filters_non_overlapping_footprints():
    aoi = box(0, 0, 10, 10)
    acquisitions = [
        {"item_id": "near", "_footprint_geometry": box(5, 5, 15, 15)},
        {"item_id": "far", "_footprint_geometry": box(20, 20, 30, 30)},
    ]
    matches = intersecting_acquisitions(aoi, acquisitions)
    assert [item["item_id"] for item in matches] == ["near"]


def test_temporal_pairs_respect_tolerance():
    pairs = temporal_pairs(
        [date(2024, 1, 10)],
        [date(2024, 1, 8), date(2024, 1, 20)],
        tolerance_days=3,
    )
    assert pairs == [{
        "sentinel2_date": "2024-01-10",
        "sentinel1_rtc_date": "2024-01-08",
        "separation_days": 2,
    }]
