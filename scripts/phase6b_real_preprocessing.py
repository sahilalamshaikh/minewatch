#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import platform
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from affine import Affine
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT
from rasterio.transform import from_origin
from rasterio.warp import transform_bounds
from rasterio.features import rasterize
from shapely.geometry import mapping
from shapely.geometry import shape
from shapely.ops import transform as shapely_transform
from pyproj import Transformer

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.satellite.acquisition import (  # noqa: E402
    AcquisitionBlocker,
    download_asset,
    search_items,
    signed_asset_url,
)

S2_KEYS = ("B02", "B03", "B04", "B08", "B11", "B12", "SCL")
SCL_EXCLUDED = {0, 1, 2, 3, 8, 9, 10, 11}


def read_window(asset_url: str, *, crs: str, transform: Affine, width: int, height: int, resampling: Resampling) -> np.ndarray:
    with rasterio.open(asset_url) as source:
        with WarpedVRT(
            source,
            crs=crs,
            transform=transform,
            width=width,
            height=height,
            resampling=resampling,
        ) as vrt:
            return vrt.read(1, masked=False).astype("float32")


def write_geotiff(path: Path, data: np.ndarray, *, transform: Affine, crs: str, description: str) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    dtype = "float32" if np.issubdtype(data.dtype, np.floating) else "uint16"
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=data.shape[1],
        height=data.shape[0],
        count=1,
        dtype=dtype,
        crs=crs,
        transform=transform,
        nodata=np.nan,
        compress="deflate",
    ) as dst:
        dst.write(data.astype(dtype), 1)
        dst.set_band_description(1, description)
    with rasterio.open(path) as src:
        valid = src.read_masks(1) > 0
        values = src.read(1, masked=True)
        constant = bool(valid.any() and np.unique(values.compressed()).size == 1)
    return {
        "path": str(path),
        "description": description,
        "crs": crs,
        "resolution": [abs(transform.a), abs(transform.e)],
        "width": data.shape[1],
        "height": data.shape[0],
        "nodata": "NaN",
        "valid_pixel_count": int(valid.sum()),
        "valid_pixel_fraction": float(valid.mean()),
        "constant": constant,
    }


def candidate_s2_items(items: list[Any], max_cloud: float) -> list[Any]:
    eligible = []
    for item in items:
        cloud = item.properties.get("eo:cloud_cover")
        assets = set(item.assets)
        if isinstance(cloud, (int, float)) and cloud <= max_cloud and set(S2_KEYS).issubset(assets):
            eligible.append(item)
    return sorted(eligible, key=lambda item: (item.properties.get("eo:cloud_cover", 100), item.id))


def signed_assets(item: Any) -> dict[str, str]:
    return {key: signed_asset_url(item, key) for key in S2_KEYS if key in item.assets}


def process_s2_item(
    item: Any,
    *,
    geometry: dict,
    target_crs: str,
    transform: Affine,
    width: int,
    height: int,
    output_dir: Path,
) -> dict:
    geometry_mask = rasterize(
        [mapping(shapely_transform(
            Transformer.from_crs("EPSG:4326", target_crs, always_xy=True).transform,
            shape(geometry),
        ))],
        out_shape=(height, width),
        transform=transform,
        fill=0,
        dtype="uint8",
    ).astype(bool)
    asset_urls = signed_assets(item)
    missing = set(S2_KEYS) - set(asset_urls)
    if missing:
        raise AcquisitionBlocker(f"Sentinel-2 item {item.id} missing assets: {sorted(missing)}")

    output_dir.mkdir(parents=True, exist_ok=True)
    bands = {
        "B02": np.full((height, width), np.nan, dtype="float32"),
        "B03": np.full((height, width), np.nan, dtype="float32"),
        "B04": np.full((height, width), np.nan, dtype="float32"),
        "B08": np.full((height, width), np.nan, dtype="float32"),
        "B11": np.full((height, width), np.nan, dtype="float32"),
        "B12": np.full((height, width), np.nan, dtype="float32"),
    }
    ndvi = np.full((height, width), np.nan, dtype="float32")
    bsi = np.full((height, width), np.nan, dtype="float32")
    scl_valid = np.zeros((height, width), dtype="uint64")
    scl_masked = np.zeros((height, width), dtype="uint64")

    block_width = 1024
    block_height = 1024
    with rasterio.open(
        output_dir / "s2_bands.tmp.tif",
        "w",
        driver="GTiff",
        width=width,
        height=height,
        count=6,
        dtype="float32",
        crs=target_crs,
        transform=transform,
        nodata=np.nan,
        compress="deflate",
    ) as band_dst:
        band_dst.set_band_description(1, "B02")
        band_dst.set_band_description(2, "B03")
        band_dst.set_band_description(3, "B04")
        band_dst.set_band_description(4, "B08")
        band_dst.set_band_description(5, "B11")
        band_dst.set_band_description(6, "B12")
        for row_off in range(0, height, block_height):
            for col_off in range(0, width, block_width):
                bh = min(block_height, height - row_off)
                bw = min(block_width, width - col_off)
                window_transform = rasterio.windows.transform(
                    rasterio.windows.Window(col_off, row_off, bw, bh),
                    transform,
                )
                for index, key in enumerate(("B02", "B03", "B04", "B08", "B11", "B12"), start=1):
                    arr = read_window(
                        asset_urls[key],
                        crs=target_crs,
                        transform=window_transform,
                        width=bw,
                        height=bh,
                        resampling=Resampling.bilinear,
                    )
                    arr = np.where(arr == 0, np.nan, arr / 10000.0)
                    bands[key][row_off:row_off + bh, col_off:col_off + bw] = arr
                    band_dst.write(arr.astype("float32"), index, window=rasterio.windows.Window(col_off, row_off, bw, bh))

                scl = read_window(
                    asset_urls["SCL"],
                    crs=target_crs,
                    transform=window_transform,
                    width=bw,
                    height=bh,
                    resampling=Resampling.nearest,
                )
                valid = ~np.isin(scl, list(SCL_EXCLUDED)) & np.isfinite(scl)
                geometry_block = geometry_mask[row_off:row_off + bh, col_off:col_off + bw]
                valid &= geometry_block
                scl_valid[row_off:row_off + bh, col_off:col_off + bw] = valid
                scl_masked[row_off:row_off + bh, col_off:col_off + bw] = ~valid

                local_b02 = bands["B02"][row_off:row_off + bh, col_off:col_off + bw]
                local_b03 = bands["B03"][row_off:row_off + bh, col_off:col_off + bw]
                local_b04 = bands["B04"][row_off:row_off + bh, col_off:col_off + bw]
                local_b08 = bands["B08"][row_off:row_off + bh, col_off:col_off + bw]
                local_b11 = bands["B11"][row_off:row_off + bh, col_off:col_off + bw]
                local_b12 = bands["B12"][row_off:row_off + bh, col_off:col_off + bw]
                ndvi_block = (local_b08 - local_b04) / (local_b08 + local_b04)
                bsi_block = ((local_b11 + local_b04) - (local_b08 + local_b02)) / (
                    (local_b11 + local_b04) + (local_b08 + local_b02)
                )
                ndvi_block = np.where(valid & np.isfinite(ndvi_block), ndvi_block, np.nan)
                bsi_block = np.where(valid & np.isfinite(bsi_block), bsi_block, np.nan)
                ndvi[row_off:row_off + bh, col_off:col_off + bw] = ndvi_block
                bsi[row_off:row_off + bh, col_off:col_off + bw] = bsi_block

    band_tmp = output_dir / "s2_bands.tmp.tif"
    band_tmp.unlink(missing_ok=True)

    processed_bands = {}
    for key in ("B02", "B03", "B04", "B08", "B11", "B12"):
        processed_bands[key] = write_geotiff(
            output_dir / f"{key.lower()}_surface_reflectance.tif",
            bands[key],
            transform=transform,
            crs=target_crs,
            description=f"Sentinel-2 {key} surface reflectance",
        )
    ndvi_meta = write_geotiff(output_dir / "ndvi.tif", ndvi, transform=transform, crs=target_crs, description="NDVI")
    bsi_meta = write_geotiff(output_dir / "bsi.tif", bsi, transform=transform, crs=target_crs, description="BSI")

    return {
        "item_id": item.id,
        "acquired_at": item.datetime.isoformat(),
        "cloud_cover_pct": item.properties.get("eo:cloud_cover"),
        "collection": item.collection_id,
        "assets": sorted(asset_urls),
        "processed_bands": processed_bands,
        "ndvi": ndvi_meta,
        "bsi": bsi_meta,
        "valid_masked_pixels": int(scl_valid.sum()),
        "excluded_mask_pixels": int(scl_masked.sum()),
    }


def process_s1_rtc_item(
    item: Any,
    *,
    geometry: dict,
    target_crs: str,
    transform: Affine,
    width: int,
    height: int,
    output_dir: Path,
) -> dict:
    geometry_mask = rasterize(
        [mapping(shapely_transform(
            Transformer.from_crs("EPSG:4326", target_crs, always_xy=True).transform,
            shape(geometry),
        ))],
        out_shape=(height, width),
        transform=transform,
        fill=0,
        dtype="uint8",
    ).astype(bool)
    vv_url = signed_asset_url(item, "vv")
    vh_url = signed_asset_url(item, "vh")
    vv_db = np.full((height, width), np.nan, dtype="float32")
    vh_db = np.full((height, width), np.nan, dtype="float32")

    for row_off in range(0, height, 1024):
        for col_off in range(0, width, 1024):
            bh = min(1024, height - row_off)
            bw = min(1024, width - col_off)
            window_transform = rasterio.windows.transform(
                rasterio.windows.Window(col_off, row_off, bw, bh),
                transform,
            )
            vv = read_window(vv_url, crs=target_crs, transform=window_transform, width=bw, height=bh, resampling=Resampling.bilinear)
            vh = read_window(vh_url, crs=target_crs, transform=window_transform, width=bw, height=bh, resampling=Resampling.bilinear)
            vv_out = np.full(vv.shape, np.nan, dtype="float32")
            vh_out = np.full(vh.shape, np.nan, dtype="float32")
            vv_valid = np.isfinite(vv) & (vv > 0)
            vh_valid = np.isfinite(vh) & (vh > 0)
            vv_out[vv_valid] = 10 * np.log10(vv[vv_valid])
            vh_out[vh_valid] = 10 * np.log10(vh[vh_valid])
            vv = vv_out
            vh = vh_out
            local_geometry = geometry_mask[row_off:row_off + bh, col_off:col_off + bw]
            vv = np.where(local_geometry, vv, np.nan)
            vh = np.where(local_geometry, vh, np.nan)
            vv_db[row_off:row_off + bh, col_off:col_off + bw] = vv
            vh_db[row_off:row_off + bh, col_off:col_off + bw] = vh

    vv_meta = write_geotiff(output_dir / "vv.tif", vv_db, transform=transform, crs=target_crs, description="VV gamma-naught dB")
    vh_meta = write_geotiff(output_dir / "vh.tif", vh_db, transform=transform, crs=target_crs, description="VH gamma-naught dB")
    return {
        "item_id": item.id,
        "acquired_at": item.datetime.isoformat(),
        "collection": item.collection_id,
        "orbit_state": item.properties.get("sat:orbit_state"),
        "relative_orbit": item.properties.get("sat:relative_orbit"),
        "polarizations": item.properties.get("sar:polarizations"),
        "product": "sentinel-1-rtc gamma-naught",
        "vv": vv_meta,
        "vh": vh_meta,
    }


def temporal_change(before: np.ndarray, after: np.ndarray) -> np.ndarray:
    return np.where(np.isfinite(before) & np.isfinite(after), after - before, np.nan)


def save_change_raster(path: Path, before_path: Path, after_path: Path, *, description: str) -> dict:
    with rasterio.open(before_path) as before_src, rasterio.open(after_path) as after_src:
        if (before_src.crs != after_src.crs or before_src.transform != after_src.transform
                or before_src.shape != after_src.shape):
            raise AcquisitionBlocker("Temporal rasters are not spatially aligned")
        before = before_src.read(1, masked=True).filled(np.nan)
        after = after_src.read(1, masked=True).filled(np.nan)
        change = temporal_change(before, after)
        return write_geotiff(path, change.astype("float32"), transform=before_src.transform, crs=str(before_src.crs), description=description)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--aoi", type=Path, required=True)
    parser.add_argument("--candidate-id", default="noamundi_joda_barbil")
    parser.add_argument("--before-start", default="2024-01-01")
    parser.add_argument("--before-end", default="2024-01-31")
    parser.add_argument("--after-start", default="2024-12-01")
    parser.add_argument("--after-end", default="2024-12-31")
    parser.add_argument("--max-cloud-cover", type=float, default=80.0)
    parser.add_argument("--resolution", type=float, default=20.0)
    parser.add_argument(
        "--clip-radius-km",
        type=float,
        default=None,
        help="Optional derived circular screening subset around the candidate centroid; not a mine AOI",
    )
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "processed" / "phase6b")
    args = parser.parse_args()

    if not args.aoi.is_file():
        raise SystemExit(f"AOI not found: {args.aoi}")
    document = json.loads(args.aoi.read_text(encoding="utf-8"))
    feature = next((feature for feature in document["features"] if feature["id"] == args.candidate_id), None)
    if feature is None:
        raise SystemExit(f"Candidate not found: {args.candidate_id}")
    geometry = shape(feature["geometry"])
    if geometry.is_empty or not geometry.is_valid:
        raise SystemExit("AOI geometry is empty or invalid")

    center = geometry.centroid
    zone = int((center.x + 180) // 6) + 1
    target_crs = f"EPSG:{32600 + zone}"
    if args.clip_radius_km:
        to_utm = Transformer.from_crs("EPSG:4326", target_crs, always_xy=True).transform
        to_wgs84 = Transformer.from_crs(target_crs, "EPSG:4326", always_xy=True).transform
        projected_center = shapely_transform(to_utm, center)
        projected_subset = projected_center.buffer(args.clip_radius_km * 1000)
        geometry = shapely_transform(to_wgs84, projected_subset).intersection(geometry)
        if geometry.is_empty or not geometry.is_valid:
            raise SystemExit("Derived screening subset is empty or invalid")
    projected_bounds = transform_bounds("EPSG:4326", target_crs, *geometry.bounds, densify_pts=21)
    transform = from_origin(
        projected_bounds[0],
        projected_bounds[3],
        args.resolution,
        args.resolution,
    )
    width = int(np.ceil((projected_bounds[2] - projected_bounds[0]) / args.resolution))
    height = int(np.ceil((projected_bounds[3] - projected_bounds[1]) / args.resolution))
    if width * height > 100_000_000:
        raise SystemExit(
            f"Target grid is too large for one run ({width}x{height}={width*height} pixels); "
            "provide a smaller approved mine AOI"
        )

    before_start = date.fromisoformat(args.before_start)
    before_end = date.fromisoformat(args.before_end)
    after_start = date.fromisoformat(args.after_start)
    after_end = date.fromisoformat(args.after_end)

    s2_before_items = candidate_s2_items(search_items(geometry=feature["geometry"], collection="sentinel-2-l2a", start=before_start, end=before_end), args.max_cloud_cover)
    s2_after_items = candidate_s2_items(search_items(geometry=feature["geometry"], collection="sentinel-2-l2a", start=after_start, end=after_end), args.max_cloud_cover)
    if not s2_before_items or not s2_after_items:
        raise SystemExit("Required Sentinel-2 before/after items were not found")
    before_by_tile = {}
    after_by_tile = {}
    for item in s2_before_items:
        before_by_tile.setdefault(item.properties.get("s2:mgrs_tile"), item)
    for item in s2_after_items:
        after_by_tile.setdefault(item.properties.get("s2:mgrs_tile"), item)
    shared_tiles = sorted(set(before_by_tile).intersection(after_by_tile))
    if not shared_tiles:
        raise SystemExit("No Sentinel-2 MGRS tile provides both before and after observations")
    target_bounds = (transform.c, transform.f - height * abs(transform.e), transform.c + width * abs(transform.a), transform.f)
    selected_tile = None
    for tile in shared_tiles:
        candidate = before_by_tile[tile]
        with rasterio.open(signed_asset_url(candidate, "B03")) as source:
            source_bounds = source.bounds
            if (
                source_bounds.left <= target_bounds[0]
                and source_bounds.bottom <= target_bounds[1]
                and source_bounds.right >= target_bounds[2]
                and source_bounds.top >= target_bounds[3]
            ):
                selected_tile = tile
                break
    if selected_tile is None:
        raise SystemExit("No Sentinel-2 item raster footprint covers the complete target grid")
    tile = selected_tile
    s2_before = before_by_tile[tile]
    s2_after = after_by_tile[tile]

    s1_before_items = search_items(geometry=feature["geometry"], collection="sentinel-1-rtc", start=before_start, end=before_end)
    s1_after_items = search_items(geometry=feature["geometry"], collection="sentinel-1-rtc", start=after_start, end=after_end)
    s1_before_items = [
        item for item in s1_before_items
        if item.properties.get("sat:orbit_state") == "descending"
        and item.properties.get("sat:relative_orbit") == 48
        and {"vv", "vh"} <= set(item.assets)
    ]
    s1_after_items = [
        item for item in s1_after_items
        if item.properties.get("sat:orbit_state") == "descending"
        and item.properties.get("sat:relative_orbit") == 48
        and {"vv", "vh"} <= set(item.assets)
    ]
    target_bounds = (
        transform.c,
        transform.f - height * abs(transform.e),
        transform.c + width * abs(transform.a),
        transform.f,
    )

    def rtc_items_cover_target(items):
        covered = []
        for item in items:
            try:
                with rasterio.open(signed_asset_url(item, "vv")) as source:
                    bounds = source.bounds
                    if (
                        bounds.left <= target_bounds[0]
                        and bounds.bottom <= target_bounds[1]
                        and bounds.right >= target_bounds[2]
                        and bounds.top >= target_bounds[3]
                    ):
                        covered.append(item)
            except Exception:
                continue
        return covered

    s1_before_items = rtc_items_cover_target(s1_before_items)
    s1_after_items = rtc_items_cover_target(s1_after_items)
    s1_available = bool(s1_before_items and s1_after_items)
    s1_before = s1_before_items[0] if s1_available else None
    s1_after = s1_after_items[0] if s1_available else None

    args.output.mkdir(parents=True, exist_ok=True)
    s2_dir = args.output / "sentinel2" / args.candidate_id
    s1_dir = args.output / "sentinel1_rtc" / args.candidate_id
    before_s2_dir = s2_dir / "before"
    after_s2_dir = s2_dir / "after"
    before_s1_dir = s1_dir / "before"
    after_s1_dir = s1_dir / "after"

    screening_geometry = mapping(geometry)
    s2_before_metadata = process_s2_item(s2_before, geometry=screening_geometry, target_crs=target_crs, transform=transform, width=width, height=height, output_dir=before_s2_dir)
    s2_after_metadata = process_s2_item(s2_after, geometry=screening_geometry, target_crs=target_crs, transform=transform, width=width, height=height, output_dir=after_s2_dir)

    if s1_available:
        s1_before_metadata = process_s1_rtc_item(s1_before, geometry=screening_geometry, target_crs=target_crs, transform=transform, width=width, height=height, output_dir=before_s1_dir)
        s1_after_metadata = process_s1_rtc_item(s1_after, geometry=screening_geometry, target_crs=target_crs, transform=transform, width=width, height=height, output_dir=after_s1_dir)
    else:
        s1_before_metadata = None
        s1_after_metadata = None

    ndvi_change = save_change_raster(s2_dir / "ndvi_change.tif", before_s2_dir / "ndvi.tif", after_s2_dir / "ndvi.tif", description="After minus before NDVI")
    bsi_change = save_change_raster(s2_dir / "bsi_change.tif", before_s2_dir / "bsi.tif", after_s2_dir / "bsi.tif", description="After minus before BSI")
    vv_change = None
    vh_change = None
    if s1_available:
        vv_change = save_change_raster(s1_dir / "vv_change_db.tif", before_s1_dir / "vv.tif", after_s1_dir / "vv.tif", description="After minus before VV dB")
        vh_change = save_change_raster(s1_dir / "vh_change_db.tif", before_s1_dir / "vh.tif", after_s1_dir / "vh.tif", description="After minus before VH dB")

    with rasterio.open(before_s2_dir / "ndvi.tif") as src:
        ndvi_before = src.read(1, masked=True).filled(np.nan)
        extent = [src.bounds.left, src.bounds.right, src.bounds.bottom, src.bounds.top]
    with rasterio.open(after_s2_dir / "ndvi.tif") as src:
        ndvi_after = src.read(1, masked=True).filled(np.nan)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    axes[0].imshow(ndvi_before, cmap="RdYlGn", vmin=-1, vmax=1, extent=extent)
    axes[0].set_title(f"NDVI before {before_start}")
    axes[1].imshow(ndvi_after, cmap="RdYlGn", vmin=-1, vmax=1, extent=extent)
    axes[1].set_title(f"NDVI after {after_start}")
    fig.tight_layout()
    fig.savefig(args.output / "phase6b_ndvi_before_after.png", dpi=150)
    plt.close(fig)

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "executed_real_raster_processing",
        "software": {"python": platform.python_version(), "rasterio": rasterio.__version__},
        "aoi": {
            "candidate_id": args.candidate_id,
            "purpose": feature["properties"].get("purpose"),
            "clip_radius_km": args.clip_radius_km,
            "derived_subset": bool(args.clip_radius_km),
            "crs": "EPSG:4326",
            "bounds": list(geometry.bounds),
            "warning": "Administrative screening geometry; not a verified mine or lease boundary",
        },
        "common_grid": {
            "crs": target_crs,
            "resolution_m": args.resolution,
            "transform": list(transform),
            "width": width,
            "height": height,
        },
        "sentinel2": {"before": s2_before_metadata, "after": s2_after_metadata},
        "sentinel1_rtc": {
            "available": s1_available,
            "before": s1_before_metadata,
            "after": s1_after_metadata,
            "blocker": (
                None
                if s1_available
                else "No compatible Sentinel-1 RTC VV/VH footprint covers the 20 m target grid"
            ),
        },
        "temporal_changes": {
            "ndvi": ndvi_change,
            "bsi": bsi_change,
            "vv_db": vv_change,
            "vh_db": vh_change,
        },
        "visualization": str(args.output / "phase6b_ndvi_before_after.png"),
    }
    (args.output / "phase6b_diagnostics.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    csv_path = args.output / "raster_inventory.csv"
    rows = []
    for sensor_metadata in (s2_before_metadata, s2_after_metadata, s1_before_metadata, s1_after_metadata):
        if sensor_metadata is None:
            continue
        for processed_band in sensor_metadata.get("processed_bands", {}).values():
            rows.append({
                **processed_band,
                "item_id": sensor_metadata["item_id"],
                "acquired_at": sensor_metadata["acquired_at"],
                "sensor": "Sentinel-2",
            })
        for key in ("ndvi", "bsi", "vv", "vh"):
            if key in sensor_metadata:
                rows.append({**sensor_metadata[key], "item_id": sensor_metadata["item_id"], "acquired_at": sensor_metadata["acquired_at"], "sensor": key})
    for row in report["temporal_changes"].values():
        if row is None:
            continue
        rows.append({**row, "item_id": "temporal_change", "acquired_at": f"{before_start}/{after_start}", "sensor": row["description"]})
    fields = ["sensor", "item_id", "acquired_at", "path", "description", "crs", "resolution", "width", "height", "nodata", "valid_pixel_count", "valid_pixel_fraction", "constant"]
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows({field: row.get(field) for field in fields} for row in rows)

    print(json.dumps({"status": "ok", "output": str(args.output), "raster_count": len(rows)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
