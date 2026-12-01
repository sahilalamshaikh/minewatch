from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import rasterio
from affine import Affine
from rasterio.vrt import WarpedVRT
from rasterio.warp import calculate_default_transform
from scipy.ndimage import sobel


def safe_ratio(numerator: np.ndarray, denominator: np.ndarray) -> np.ndarray:
    numerator = np.asarray(numerator, dtype="float32")
    denominator = np.asarray(denominator, dtype="float32")
    valid = np.isfinite(numerator) & np.isfinite(denominator) & (denominator != 0)
    result = np.full(numerator.shape, np.nan, dtype="float32")
    np.divide(numerator, denominator, out=result, where=valid)
    return result


def ndvi(nir: np.ndarray, red: np.ndarray) -> np.ndarray:
    return safe_ratio(nir - red, nir + red)


def bsi(nir: np.ndarray, red: np.ndarray, blue: np.ndarray, swir: np.ndarray) -> np.ndarray:
    return safe_ratio((swir + red) - (nir + blue), (swir + red) + (nir + blue))


def sentinel2_valid_mask(scl: np.ndarray) -> np.ndarray:
    excluded = {0, 1, 2, 3, 8, 9, 10, 11}
    return ~np.isin(scl, list(excluded))


def linear_to_db(values: np.ndarray) -> np.ndarray:
    values = np.asarray(values, dtype="float32")
    result = np.full(values.shape, np.nan, dtype="float32")
    valid = np.isfinite(values) & (values > 0)
    result[valid] = 10.0 * np.log10(values[valid])
    return result


def relative_change(before: np.ndarray, after: np.ndarray) -> np.ndarray:
    before = np.asarray(before, dtype="float32")
    after = np.asarray(after, dtype="float32")
    valid = np.isfinite(before) & np.isfinite(after) & (before != 0)
    result = np.full(before.shape, np.nan, dtype="float32")
    np.divide(after - before, np.abs(before), out=result, where=valid)
    return result


def derive_slope_hillshade(
    elevation: np.ndarray,
    transform: Affine,
) -> tuple[np.ndarray, np.ndarray]:
    elevation = np.asarray(elevation, dtype="float32")
    pixel_width = abs(transform.a)
    pixel_height = abs(transform.e)
    valid = np.isfinite(elevation)
    safe_elevation = np.where(valid, elevation, 0.0)
    dzdx = sobel(safe_elevation, axis=1) / (8.0 * pixel_width)
    dzdy = sobel(safe_elevation, axis=0) / (8.0 * pixel_height)
    slope = np.degrees(np.arctan(np.sqrt(dzdx * dzdx + dzdy * dzdy)))
    azimuth = 315.0
    altitude = 45.0
    zenith = np.radians(90.0 - altitude)
    azimuth_rad = np.radians(360.0 - azimuth)
    aspect = np.arctan2(dzdy, -dzdx)
    hillshade = (
        np.cos(zenith) * np.cos(np.arctan(np.sqrt(dzdx * dzdx + dzdy * dzdy)))
        + np.sin(zenith)
        * np.sin(np.arctan(np.sqrt(dzdx * dzdx + dzdy * dzdy)))
        * np.cos(azimuth_rad - aspect)
    )
    hillshade = np.clip(hillshade * 255.0, 0.0, 255.0).astype("float32")
    slope[~valid] = np.nan
    hillshade[~valid] = np.nan
    return slope.astype("float32"), hillshade


def write_geotiff(
    path: str | Path,
    array: np.ndarray,
    *,
    crs: object,
    transform: Affine,
    description: str,
    dtype: str | None = None,
) -> dict:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if array.ndim == 2:
        array = array[np.newaxis, ...]
    dtype = dtype or ("float32" if np.issubdtype(array.dtype, np.floating) else "uint8")
    nodata = np.nan if np.issubdtype(array.dtype, np.floating) else 0
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=array.shape[-2],
        width=array.shape[-1],
        count=array.shape[0],
        dtype=dtype,
        crs=crs,
        transform=transform,
        nodata=nodata,
        compress="deflate",
    ) as destination:
        destination.write(array.astype(dtype))
        destination.set_band_description(1, description)
    return {
        "path": str(path),
        "crs": str(crs),
        "width": array.shape[-1],
        "height": array.shape[-2],
        "resolution": [abs(transform.a), abs(transform.e)],
        "nodata": nodata,
        "description": description,
    }


def align_raster(
    source_path: str | Path,
    *,
    crs: str,
    resolution: float,
    bounds: Iterable[float] | None = None,
) -> tuple[np.ndarray, Affine]:
    with rasterio.open(source_path) as source:
        if bounds is None:
            left, bottom, right, top = source.bounds
        else:
            left, bottom, right, top = bounds
        dst_transform, width, height = calculate_default_transform(
            source.crs,
            crs,
            source.width,
            source.height,
            left=left,
            bottom=bottom,
            right=right,
            top=top,
            dst_width=round((right - left) / resolution),
            dst_height=round((top - bottom) / resolution),
        )
        with WarpedVRT(source, crs=crs, transform=dst_transform, width=width, height=height) as vrt:
            return vrt.read(1, masked=False).astype("float32"), dst_transform
