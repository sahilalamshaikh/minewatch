import pytest

from app.geospatial.validation import validate_geometry


def test_valid_polygon_is_transformed_and_area_is_measured():
    geometry = {
        "type": "Polygon",
        "coordinates": [[[75.0, 10.0], [75.001, 10.0], [75.001, 10.001], [75.0, 10.001], [75.0, 10.0]]],
    }
    result = validate_geometry(geometry)
    assert result.geometry.geom_type == "MultiPolygon"
    assert result.source_crs == "EPSG:4326"
    assert result.area_m2 > 0


def test_invalid_self_intersecting_polygon_is_rejected():
    geometry = {
        "type": "Polygon",
        "coordinates": [[[75, 10], [76, 11], [76, 10], [75, 11], [75, 10]]],
    }
    with pytest.raises(ValueError, match="Invalid polygon geometry"):
        validate_geometry(geometry)


def test_non_polygon_geometry_is_rejected():
    with pytest.raises(ValueError, match="Only Polygon and MultiPolygon"):
        validate_geometry({"type": "Point", "coordinates": [75, 10]})


def test_unknown_crs_is_rejected():
    geometry = {
        "type": "Polygon",
        "coordinates": [[[75, 10], [75.001, 10], [75.001, 10.001], [75, 10.001], [75, 10]]],
    }
    with pytest.raises(ValueError, match="could not be parsed"):
        validate_geometry(geometry, "NOT_A_CRS")


def test_projected_geometry_is_transformed_to_wgs84():
    geometry = {
        "type": "Polygon",
        "coordinates": [
            [
                [500000, 1100000],
                [500100, 1100000],
                [500100, 1100100],
                [500000, 1100100],
                [500000, 1100000],
            ]
        ],
    }
    result = validate_geometry(geometry, "EPSG:32643")
    assert 74.9 < result.geometry.centroid.x < 75.1
    assert 9.9 < result.geometry.centroid.y < 10.1
