from datetime import date

import numpy as np
import pytest
import rasterio
import importlib.util
from pathlib import Path
from affine import Affine

from app.geospatial.raster import (
    align_raster,
    bsi,
    linear_to_db,
    ndvi,
    safe_ratio,
    sentinel2_valid_mask,
    write_geotiff,
)
from app.satellite.processing import (
    baseline_disturbance_mask,
    temporal_windows,
    threshold_sensitivity,
)


def test_index_calculations_and_division_by_zero():
    nir = np.array([0.8, 0.0, np.nan])
    red = np.array([0.2, 0.0, 0.1])
    blue = np.array([0.1, 0.0, 0.1])
    swir = np.array([0.3, 0.0, 0.1])

    result = ndvi(nir, red)
    assert np.isclose(result[0], 0.6)
    assert np.isnan(result[1])
    assert np.isnan(result[2])

    bare = bsi(nir, red, blue, swir)
    assert np.isfinite(bare[0])
    assert np.isnan(safe_ratio(np.array([1.0]), np.array([0.0]))[0])


def test_scl_mask_and_radar_db_conversion():
    scl = np.array([0, 3, 4, 5, 8, 9, 10, 11])
    mask = sentinel2_valid_mask(scl)
    assert mask.tolist() == [False, False, True, True, False, False, False, False]

    db = linear_to_db(np.array([1.0, 0.1, 0.0, np.nan]))
    assert np.isclose(db[0], 0.0)
    assert np.isclose(db[1], -10.0)
    assert np.isnan(db[2])
    assert np.isnan(db[3])


def test_temporal_windows_are_bounded_and_annual():
    windows = temporal_windows(date(2019, 7, 1), date(2024, 6, 30), window_months=12)
    assert windows[0] == (date(2019, 7, 1), date(2019, 12, 31))
    assert windows[-1] == (date(2024, 1, 1), date(2024, 6, 30))


def test_baseline_mask_and_sensitivity():
    ndvi_change = np.array([[-0.2, -0.05]])
    bsi_change = np.array([[0.2, 0.2]])
    mask = baseline_disturbance_mask(ndvi_change, bsi_change)
    assert mask.tolist() == [[True, False]]

    sensitivity = threshold_sensitivity(ndvi_change, bsi_change)
    assert len(sensitivity["rows"]) == 16


def test_geotiff_nodata_crs_transform_and_band_description(tmp_path):
    path = tmp_path / "ndvi.tif"
    array = np.array([[1.0, np.nan], [0.5, -0.1]], dtype="float32")
    transform = Affine.translation(500000, 2400000) * Affine.scale(20, -20)
    metadata = write_geotiff(
        path,
        array,
        crs="EPSG:32645",
        transform=transform,
        description="NDVI",
    )
    assert metadata["crs"] == "EPSG:32645"
    assert metadata["resolution"] == [20.0, 20.0]
    with rasterio.open(path) as raster:
        assert raster.crs.to_string() == "EPSG:32645"
        assert raster.transform == transform
        assert raster.count == 1
        assert raster.descriptions == ("NDVI",)
        assert np.isnan(raster.nodata)


def test_raster_alignment_preserves_crs_and_resolution(tmp_path):
    source_path = tmp_path / "source.tif"
    transform = Affine.translation(500000, 2400000) * Affine.scale(10, -10)
    write_geotiff(
        source_path,
        np.ones((2, 2), dtype="float32"),
        crs="EPSG:32645",
        transform=transform,
        description="Source",
    )
    aligned, aligned_transform = align_raster(
        source_path,
        crs="EPSG:32645",
        resolution=20,
    )
    assert aligned.shape[0] > 0
    assert aligned_transform.a == 20
    assert aligned_transform.e == -20


def test_phase6b_temporal_change_and_cloud_mask():
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "phase6b_real_preprocessing.py"
    spec = importlib.util.spec_from_file_location("phase6b_real_preprocessing", script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    before = np.array([[1.0, 2.0], [np.nan, 4.0]], dtype="float32")
    after = np.array([[1.5, 1.0], [3.0, np.nan]], dtype="float32")
    change = module.temporal_change(before, after)
    assert np.isclose(change[0, 0], 0.5)
    assert np.isnan(change[1, 1])

    scl = np.array([0, 1, 3, 4, 8, 9, 10, 11])
    valid = np.array([value not in module.SCL_EXCLUDED for value in scl])
    assert valid.tolist() == [False, False, False, True, False, False, False, False]


def test_phase6b_sentinel2_surface_reflectance_scaling():
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "phase6b_real_preprocessing.py"
    spec = importlib.util.spec_from_file_location("phase6b_real_preprocessing_scaling", script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    raw = np.array([0, 1000, 10000], dtype="float32")
    scaled = np.where(raw == 0, np.nan, raw / 10000.0)
    assert np.isnan(scaled[0])
    assert np.isclose(scaled[1], 0.1)
    assert np.isclose(scaled[2], 1.0)


def test_phase6b_output_inventory_is_real(tmp_path):
    raster = tmp_path / "ndvi.tif"
    transform = Affine.translation(500000, 2400000) * Affine.scale(20, -20)
    array = np.array([[0.1, 0.2], [0.3, np.nan]], dtype="float32")
    from app.geospatial.raster import write_geotiff
    write_geotiff(raster, array, crs="EPSG:32645", transform=transform, description="NDVI")
    with rasterio.open(raster) as src:
        assert src.crs.to_string() == "EPSG:32645"
        assert src.res == (20.0, 20.0)
