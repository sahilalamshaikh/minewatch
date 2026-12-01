import numpy as np
import pytest
import geopandas as gpd
from shapely.geometry import Point

from app.geospatial.reference import load_reference_observations

from app.satellite.modeling import (
    create_model,
    evaluate_predictions,
    spatial_partition,
    validate_feature_matrix,
)


def test_feature_matrix_validation_rejects_nan_and_leakage_risk():
    features = np.array([[0.1, np.nan], [0.2, 0.3]])
    with pytest.raises(ValueError, match="NaN"):
        validate_feature_matrix(features, np.array(["a", "b"]), np.array([1, 2]))
    with pytest.raises(ValueError, match="Spatially disjoint"):
        validate_feature_matrix(
            np.array([[0.1, 0.2], [0.2, 0.3]]),
            np.array(["a", "a"]),
            np.array([1, 2]),
        )


def test_spatial_partitions_do_not_mix_groups():
    groups = np.array(["mine-a"] * 4 + ["mine-b"] * 4 + ["mine-c"] * 4)
    partitions = list(spatial_partition(groups, n_splits=3))
    assert len(partitions) == 3
    for train, test in partitions:
        assert set(groups[train]).isdisjoint(set(groups[test]))


def test_supported_baselines_and_metrics():
    for model_name in ("logistic_regression", "random_forest", "gradient_boosting"):
        model = create_model(model_name)
        assert model is not None
    metrics = evaluate_predictions(
        np.array([1, 1, 2, 2]),
        np.array([1, 2, 2, 2]),
    )
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 0.5
    assert metrics["f1"] == 2 * (1 * 0.5) / (1 + 0.5)
    assert metrics["confusion_matrix"] == [[2, 0], [1, 1]]


def test_reference_loader_excludes_uncertain_samples(tmp_path):
    frame = gpd.GeoDataFrame(
        [
            {
                "sample_id": "ref-001",
                "site": "Noamundi",
                "spatial_partition": "mine-a",
                "class_name": "mining_disturbance",
                "observation_date": "2020-01-01",
                "comparison_date": "2019-01-01",
                "evidence_source": "google_earth_historical_imagery",
                "source_imagery_date": "2020-01-01",
                "confidence": "high",
                "reviewer": "reviewer-a",
                "evidence": "independent interpretation",
                "verification_status": "independently_verified",
                "reviewer_notes": "reviewed without field verification",
                "geometry": Point(85.0, 22.0),
            },
            {
                "sample_id": "ref-002",
                "site": "Noamundi",
                "spatial_partition": "mine-b",
                "class_name": "uncertain",
                "observation_date": "2020-01-01",
                "comparison_date": "",
                "evidence_source": "google_earth_historical_imagery",
                "source_imagery_date": "2020-01-01",
                "confidence": "low",
                "reviewer": "reviewer-a",
                "evidence": "insufficient evidence",
                "verification_status": "reviewed",
                "reviewer_notes": "insufficient evidence",
                "geometry": Point(85.1, 22.1),
            },
        ],
        geometry="geometry",
        crs="EPSG:4326",
    )
    path = tmp_path / "reference.geojson"
    frame.to_file(path, driver="GeoJSON")
    loaded = load_reference_observations(path)
    assert len(loaded) == 1
    assert loaded.iloc[0]["class_name"] == "mining_disturbance"


def test_reference_loader_rejects_unverified_definitive_label(tmp_path):
    frame = gpd.GeoDataFrame(
        [
            {
                "sample_id": "ref-003",
                "site": "Korba",
                "spatial_partition": "sector-a",
                "class_name": "stable",
                "observation_date": "2022-01-01",
                "comparison_date": "",
                "evidence_source": "google_earth_historical_imagery",
                "source_imagery_date": "2022-01-01",
                "confidence": "medium",
                "reviewer": "reviewer-a",
                "evidence": "historical interpretation",
                "verification_status": "reviewed",
                "reviewer_notes": "not independent verification",
                "geometry": Point(82.0, 22.0),
            }
        ],
        geometry="geometry",
        crs="EPSG:4326",
    )
    path = tmp_path / "unverified.geojson"
    frame.to_file(path, driver="GeoJSON")
    loaded = load_reference_observations(path)
    assert loaded.empty


def test_reference_loader_rejects_duplicate_sample_ids(tmp_path):
    frame = gpd.GeoDataFrame(
        [
            {
                "sample_id": "duplicate",
                "site": "Sukinda",
                "spatial_partition": "sector-a",
                "class_name": "stable",
                "observation_date": "2022-01-01",
                "comparison_date": "",
                "evidence_source": "expert_review",
                "source_imagery_date": "2022-01-01",
                "confidence": "high",
                "reviewer": "reviewer-a",
                "evidence": "independent review",
                "verification_status": "independently_verified",
                "reviewer_notes": "verified",
                "geometry": Point(86.0, 21.0),
            },
            {
                "sample_id": "duplicate",
                "site": "Sukinda",
                "spatial_partition": "sector-b",
                "class_name": "stable",
                "observation_date": "2022-01-01",
                "comparison_date": "",
                "evidence_source": "expert_review",
                "source_imagery_date": "2022-01-01",
                "confidence": "high",
                "reviewer": "reviewer-a",
                "evidence": "independent review",
                "verification_status": "independently_verified",
                "reviewer_notes": "verified",
                "geometry": Point(86.01, 21.01),
            },
        ],
        geometry="geometry",
        crs="EPSG:4326",
    )
    path = tmp_path / "duplicates.geojson"
    frame.to_file(path, driver="GeoJSON")
    with pytest.raises(ValueError, match="sample_id"):
        load_reference_observations(path)
