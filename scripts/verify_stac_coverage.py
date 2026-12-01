#!/usr/bin/env python3
"""Verify catalog-level satellite coverage for candidate Indian mining regions.

AOIs are official 2021 administrative district polygons used only for coarse
screening. They are not mine locations, mining leases, or final research AOIs.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import logging
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import median
from typing import Any

import geopandas as gpd
import httpx
import numpy as np
from pyproj import Transformer
from shapely import transform as transform_geometry
from shapely.geometry import mapping, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.satellite.stac import (  # noqa: E402
    COLLECTIONS,
    PLANETARY_COMPUTER_STAC,
    STACClient,
    STACRequestError,
    assess_item,
)

LOG = logging.getLogger("minewatch.stac_coverage")
GEOBOUNDARIES_METADATA_URL = "https://www.geoboundaries.org/api/current/gbOpen/IND/ADM2/"
GEOBOUNDARIES_ORIGIN = "https://www.geoboundaries.org"
AOI_PATH = ROOT / "data" / "aoi" / "candidate_screening.geojson"
REPORTS_PATH = ROOT / "reports"

CANDIDATES = {
    "noamundi_joda_barbil": {
        "name": "Noamundi–Joda–Barbil screening region",
        "districts": ["Pashchimi Singhbhum", "Kendujhar"],
        "display_districts": ["Pashchimi Singhbhum, Jharkhand", "Kendujhar, Odisha"],
    },
    "korba": {
        "name": "Korba Coalfield screening region",
        "districts": ["Korba"],
        "display_districts": ["Korba, Chhattisgarh"],
    },
    "sukinda": {
        "name": "Sukinda Valley screening region",
        "districts": ["Jajapur"],
        "display_districts": ["Jajapur, Odisha"],
    },
}

SENSOR_FILES = {
    "sentinel1": "stac_sentinel1_coverage",
    "sentinel2": "stac_sentinel2_coverage",
    "landsat": "stac_landsat_coverage",
}


def _validate_screening_aoi_document(document: dict[str, Any]) -> dict[str, Any]:
    if document.get("type") != "FeatureCollection" or document.get("source", {}).get("crs") != "EPSG:4326":
        raise ValueError("Screening AOIs must be an EPSG:4326 GeoJSON FeatureCollection")
    features = {
        feature.get("id"): feature
        for feature in document.get("features", [])
        if feature.get("type") == "Feature"
    }
    if set(features) != set(CANDIDATES):
        raise ValueError("Screening AOI file must contain exactly the configured candidates")
    for candidate_id, feature in features.items():
        properties = feature.get("properties", {})
        if properties.get("candidate_id") != candidate_id:
            raise ValueError(f"Candidate AOI identifier mismatch: {candidate_id}")
        if "not a mine or lease boundary" not in properties.get("purpose", ""):
            raise ValueError(f"Candidate AOI must be labelled screening-only: {candidate_id}")
        geometry = shape(feature.get("geometry"))
        if geometry.is_empty or not geometry.is_valid:
            raise ValueError(f"Candidate screening geometry is invalid: {candidate_id}")
    return features


def _download_screening_aois(client: STACClient) -> tuple[dict[str, Any], dict[str, Any]]:
    response = client._request("GET", GEOBOUNDARIES_METADATA_URL)
    metadata = response.json()
    source_url = metadata.get("simplifiedGeometryGeoJSON") or metadata.get("gjDownloadURL")
    if not source_url:
        raise ValueError("geoBoundaries ADM2 metadata did not provide a GeoJSON download URL")
    if not source_url.startswith(GEOBOUNDARIES_ORIGIN):
        raise ValueError("geoBoundaries metadata returned an unexpected download host")
    boundary_response = client._request("GET", source_url)
    source_path = ROOT / "data" / "boundaries" / "india-adm2-source.geojson"
    source_path.parent.mkdir(parents=True, exist_ok=True)
    source_path.write_bytes(boundary_response.content)

    frame = gpd.read_file(source_path)
    if frame.crs is None:
        raise ValueError("Downloaded India ADM2 boundary data has no declared CRS")
    frame = frame.to_crs("EPSG:4326")
    if not frame.geometry.is_valid.all():
        raise ValueError("Downloaded India ADM2 boundary data contains invalid geometries")
    if "shapeName" not in frame.columns:
        raise ValueError("Downloaded India ADM2 dataset has no shapeName field")

    features = []
    for candidate_id, candidate in CANDIDATES.items():
        selected = frame[frame["shapeName"].isin(candidate["districts"])]
        if set(selected["shapeName"]) != set(candidate["districts"]):
            missing = sorted(set(candidate["districts"]) - set(selected["shapeName"]))
            raise ValueError(
                f"Expected candidate districts are absent from the source: {missing}"
            )
        geometry = unary_union(selected.geometry.tolist())
        if geometry.is_empty or not geometry.is_valid:
            raise ValueError(f"Candidate screening geometry is invalid: {candidate_id}")
        features.append(
            {
                "type": "Feature",
                "id": candidate_id,
                "properties": {
                    "candidate_id": candidate_id,
                    "name": candidate["name"],
                    "districts": candidate["display_districts"],
                    "purpose": "administrative screening only; not a mine or lease boundary",
                    "source_boundary_id": metadata.get("boundaryID"),
                    "source_boundary_year": metadata.get("boundaryYearRepresented"),
                    "source_boundary_url": source_url,
                    "source_boundary_license": metadata.get("boundaryLicense"),
                },
                "geometry": mapping(geometry),
            }
        )
    aoi_document = {
        "type": "FeatureCollection",
        "name": "MineWatch candidate administrative screening AOIs",
        "source": {
            "provider": "geoBoundaries gbOpen India ADM2",
            "metadata_url": GEOBOUNDARIES_METADATA_URL,
            "download_url": source_url,
            "boundary_id": metadata.get("boundaryID"),
            "boundary_year": metadata.get("boundaryYearRepresented"),
            "license": metadata.get("boundaryLicense"),
            "source_authority": metadata.get("boundarySource"),
            "crs": "EPSG:4326",
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "download_sha256": hashlib.sha256(boundary_response.content).hexdigest(),
        },
        "features": features,
    }
    AOI_PATH.parent.mkdir(parents=True, exist_ok=True)
    AOI_PATH.write_text(json.dumps(aoi_document, separators=(",", ":")) + "\n")
    return aoi_document, metadata


def _load_screening_aois(
    client: STACClient,
    *,
    refresh: bool = False,
) -> dict[str, Any]:
    if AOI_PATH.is_file() and not refresh:
        document = json.loads(AOI_PATH.read_text(encoding="utf-8"))
        _validate_screening_aoi_document(document)
        return document
    document, _ = _download_screening_aois(client)
    return document


def _parse_datetime(item: dict[str, Any]) -> datetime:
    properties = item.get("properties", {})
    value = properties.get("datetime") or properties.get("start_datetime")
    if not value:
        raise ValueError("STAC item lacks datetime/start_datetime")
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def _local_utm_crs(geometry: Any) -> str:
    center = geometry.centroid
    zone = int((center.x + 180) // 6) + 1
    return f"EPSG:{32600 + zone if center.y >= 0 else 32700 + zone}"


def _spatial_coverage_pct(aoi_geometry: Any, item_geometries: list[Any]) -> float | None:
    if not item_geometries:
        return 0.0
    union = unary_union(item_geometries).intersection(aoi_geometry)
    if union.is_empty:
        return 0.0
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:6933", always_xy=True)

    def to_equal_area(coordinates: np.ndarray) -> np.ndarray:
        x, y = transformer.transform(coordinates[:, 0], coordinates[:, 1])
        return np.column_stack((x, y))

    aoi_area = transform_geometry(aoi_geometry, to_equal_area).area
    covered_area = transform_geometry(union, to_equal_area).area
    return round(min(100.0, covered_area / aoi_area * 100.0), 3) if aoi_area else None


def _empty_year(year: int, candidate_id: str, sensor: str) -> dict[str, Any]:
    return {
        "candidate_id": candidate_id,
        "candidate_name": CANDIDATES[candidate_id]["name"],
        "sensor": sensor,
        "year": year,
        "status": "query_failed",
        "total_observations": None,
        "valid_observations": None,
        "unique_acquisition_days": None,
        "valid_acquisition_days": None,
        "monthly_total": {},
        "monthly_valid": {},
        "missing_months": None,
        "longest_gap_days": None,
        "catalog_footprint_union_pct": None,
        "median_cloud_cover_pct": None,
        "platform_counts": {},
        "orbit_direction_counts": {},
        "polarization_counts": {},
        "quality_rejections": {},
        "failure": None,
    }


def _summarize_year(
    candidate_id: str,
    sensor: str,
    year: int,
    items: list[dict[str, Any]],
    aoi_geometry: Any,
    max_cloud_cover: float,
) -> dict[str, Any]:
    month_total: Counter[int] = Counter()
    month_valid: Counter[int] = Counter()
    acquisition_dates: set[date] = set()
    valid_dates: set[date] = set()
    valid_geometries = []
    cloud_values = []
    platforms: Counter[str] = Counter()
    orbit_directions: Counter[str] = Counter()
    polarizations: Counter[str] = Counter()
    rejections: Counter[str] = Counter()
    valid_count = 0

    for item in items:
        acquired = _parse_datetime(item)
        month_total[acquired.month] += 1
        acquisition_dates.add(acquired.date())
        properties = item.get("properties", {})
        platform = str(properties.get("platform", "unknown"))
        platforms[platform] += 1
        orbit = str(properties.get("sat:orbit_state", "unknown"))
        orbit_directions[orbit] += 1
        for polarization in properties.get("sar:polarizations", []):
            polarizations[str(polarization).upper()] += 1

        valid, reasons = assess_item(item, sensor, max_cloud_cover=max_cloud_cover)
        if valid:
            valid_count += 1
            month_valid[acquired.month] += 1
            valid_dates.add(acquired.date())
            if item.get("geometry"):
                valid_geometries.append(shape(item["geometry"]))
            cloud_cover = properties.get("eo:cloud_cover")
            if isinstance(cloud_cover, (int, float)):
                cloud_values.append(float(cloud_cover))
        else:
            rejections.update(reasons)

    sorted_dates = sorted(valid_dates)
    gaps = [
        (right - left).days
        for left, right in zip(sorted_dates, sorted_dates[1:])
    ]
    return {
        "candidate_id": candidate_id,
        "candidate_name": CANDIDATES[candidate_id]["name"],
        "sensor": sensor,
        "year": year,
        "status": "queried",
        "total_observations": len(items),
        "valid_observations": valid_count,
        "unique_acquisition_days": len(acquisition_dates),
        "valid_acquisition_days": len(valid_dates),
        "monthly_total": {str(month): month_total[month] for month in range(1, 13)},
        "monthly_valid": {str(month): month_valid[month] for month in range(1, 13)},
        "missing_months": [
            month for month in range(1, 13) if month_valid[month] == 0
        ],
        "longest_gap_days": max(gaps) if gaps else None,
        "catalog_footprint_union_pct": _spatial_coverage_pct(
            aoi_geometry, valid_geometries
        ),
        "median_cloud_cover_pct": round(median(cloud_values), 3) if cloud_values else None,
        "platform_counts": dict(sorted(platforms.items())),
        "orbit_direction_counts": dict(sorted(orbit_directions.items())),
        "polarization_counts": dict(sorted(polarizations.items())),
        "quality_rejections": dict(sorted(rejections.items())),
        "failure": None,
    }


def _manifest_record(
    candidate_id: str,
    sensor: str,
    item: dict[str, Any],
    max_cloud_cover: float,
) -> dict[str, Any]:
    properties = item.get("properties", {})
    valid, reasons = assess_item(
        item, sensor, max_cloud_cover=max_cloud_cover
    )
    acquired = _parse_datetime(item)
    return {
        "candidate_id": candidate_id,
        "collection_id": item.get("collection", COLLECTIONS[sensor]),
        "item_id": item.get("id"),
        "item_endpoint": (
            f"{PLANETARY_COMPUTER_STAC}/collections/"
            f"{item.get('collection', COLLECTIONS[sensor])}/items/{item.get('id')}"
        ),
        "acquired_at": acquired.isoformat(),
        "platform": properties.get("platform"),
        "orbit_direction": properties.get("sat:orbit_state"),
        "instrument_mode": properties.get("sar:instrument_mode"),
        "polarizations": properties.get("sar:polarizations"),
        "cloud_cover_pct": properties.get("eo:cloud_cover"),
        "asset_keys": sorted(item.get("assets", {})),
        "metadata_screen_pass": valid,
        "quality_rejections": reasons,
    }


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "candidate_id",
        "candidate_name",
        "screening_districts",
        "sensor",
        "year",
        "status",
        "total_observations",
        "valid_observations",
        "unique_acquisition_days",
        "valid_acquisition_days",
        "monthly_total",
        "monthly_valid",
        "missing_months",
        "longest_gap_days",
        "catalog_footprint_union_pct",
        "median_cloud_cover_pct",
        "platform_counts",
        "orbit_direction_counts",
        "polarization_counts",
        "quality_rejections",
        "failure",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            rendered = dict(row)
            rendered["screening_districts"] = "; ".join(
                CANDIDATES[row["candidate_id"]]["display_districts"]
            )
            for key in (
                "monthly_total",
                "monthly_valid",
                "missing_months",
                "platform_counts",
                "orbit_direction_counts",
                "polarization_counts",
                "quality_rejections",
            ):
                rendered[key] = json.dumps(row.get(key), sort_keys=True)
            writer.writerow({key: rendered.get(key) for key in fields})


def run(
    start_year: int,
    end_year: int,
    max_cloud_cover: float,
    *,
    refresh_screening_aoi: bool = False,
) -> int:
    diagnostics: dict[str, Any] = {
        "run_at_utc": datetime.now(timezone.utc).isoformat(),
        "stac_endpoint": PLANETARY_COMPUTER_STAC,
        "date_range": {
            "start": f"{start_year}-01-01",
            "end": f"{end_year}-12-31",
        },
        "quality_screen": {
            "max_cloud_cover_pct": max_cloud_cover,
            "validity_definition": (
                "Catalog-metadata pass only: required asset keys and sensor metadata, "
                "plus optical scene cloud cover threshold. No raster pixels were downloaded "
                "or masked; pixel-level validity is not measured."
            ),
        },
        "failures": [],
        "collection_metadata": {},
        "aoi_source": None,
        "aoi_source_mode": (
            "refreshed_from_source" if refresh_screening_aoi else "pinned_local_snapshot"
        ),
    }
    summary: dict[str, Any] = {
        "generated_at_utc": diagnostics["run_at_utc"],
        "coverage_scope": (
            "Official administrative district polygons used as coarse screening AOIs; "
            "not mine locations, leases, or final research AOIs."
        ),
        "crs": "EPSG:4326",
        "spatial_resolution": {
            "sentinel1_sentinel2_common_grid_proposal": "20 m, per-site projected UTM grid",
            "landsat_native_grid": "30 m; do not imply added detail by resampling to 20 m",
            "dem": "Copernicus GLO-30, approximately 30 m",
        },
        "raster_alignment_proposal": (
            "For each finalized site AOI, use one local projected UTM CRS and a 20 m "
            "grid for Sentinel-1/Sentinel-2 fusion, with a fixed snapped extent, origin, "
            "transform and pixel alignment across dates. Keep Landsat products at their "
            "30 m native analytical scale; any common-resolution comparison must be "
            "explicit and cannot create finer Landsat information. Resampling choices "
            "are deferred until preprocessing."
        ),
        "spectral_indicator_definitions_for_later_processing": {
            "NDVI": "(B08 - B04) / (B08 + B04), Sentinel-2 10 m bands",
            "BSI": "((B11 + B04) - (B08 + B02)) / ((B11 + B04) + (B08 + B02)), 20 m SWIR grid",
            "computed_in_this_phase": False,
        },
        "collections": dict(COLLECTIONS),
        "candidates": {},
    }
    csv_rows: dict[str, list[dict[str, Any]]] = {
        sensor: [] for sensor in SENSOR_FILES
    }
    observation_records: list[dict[str, Any]] = []
    client = STACClient()
    try:
        try:
            aoi_document = _load_screening_aois(
                client, refresh=refresh_screening_aoi
            )
            diagnostics["aoi_source"] = aoi_document["source"]
        except Exception as exc:
            diagnostics["failures"].append(
                {"stage": "aoi_acquisition", "error_type": type(exc).__name__, "error": str(exc)}
            )
            for candidate_id in CANDIDATES:
                summary["candidates"][candidate_id] = {
                    "status": "blocked_missing_screening_aoi",
                    "name": CANDIDATES[candidate_id]["name"],
                }
            for sensor in SENSOR_FILES:
                for candidate_id in CANDIDATES:
                    for year in range(start_year, end_year + 1):
                        row = _empty_year(year, candidate_id, sensor)
                        row.update(status="blocked_missing_screening_aoi", failure=str(exc))
                        csv_rows[sensor].append(row)
            _write_outputs(
                summary, diagnostics, csv_rows, observation_records, start_year, end_year
            )
            return 1

        features = {
            feature["id"]: feature for feature in aoi_document["features"]
        }
        aoi_source = aoi_document["source"]
        for candidate_id, feature in features.items():
            aoi_geometry = shape(feature["geometry"])
            summary["candidates"][candidate_id] = {
                "name": CANDIDATES[candidate_id]["name"],
                "screening_districts": CANDIDATES[candidate_id]["display_districts"],
                "aoi_geometry_type": aoi_geometry.geom_type,
                "aoi_area_km2_approx": round(
                    transform_geometry(
                        aoi_geometry,
                        lambda coordinates: np.column_stack(
                            Transformer.from_crs(
                                "EPSG:4326", "EPSG:6933", always_xy=True
                            ).transform(coordinates[:, 0], coordinates[:, 1])
                        ),
                    ).area
                    / 1_000_000,
                    2,
                ),
                "screening_local_utm_crs": _local_utm_crs(aoi_geometry),
                "proposed_sentinel1_sentinel2_grid_m": 20,
                "proposed_landsat_analytical_resolution_m": 30,
                "status": "screening_only_not_final_site_aoi",
                "sensors": {},
            }

            for sensor in SENSOR_FILES:
                collection_id = COLLECTIONS[sensor]
                try:
                    collection_metadata = client.collection(collection_id)
                    diagnostics["collection_metadata"][collection_id] = {
                        "status": "available",
                        "title": collection_metadata.get("title"),
                        "temporal_extent": collection_metadata.get("extent", {}).get(
                            "temporal", {}
                        ),
                        "spatial_extent": collection_metadata.get("extent", {}).get(
                            "spatial", {}
                        ),
                    }
                    all_items = list(
                        client.search(
                            collection_id,
                            feature["geometry"],
                            date(start_year, 1, 1),
                            date(end_year, 12, 31),
                        )
                    )
                    observation_records.extend(
                        _manifest_record(
                            candidate_id, sensor, item, max_cloud_cover
                        )
                        for item in all_items
                    )
                    per_year = {}
                    for year in range(start_year, end_year + 1):
                        year_items = []
                        for item in all_items:
                            try:
                                acquired = _parse_datetime(item)
                            except (ValueError, TypeError) as exc:
                                diagnostics["failures"].append(
                                    {
                                        "candidate_id": candidate_id,
                                        "collection_id": collection_id,
                                        "item_id": item.get("id"),
                                        "stage": "item_datetime_validation",
                                        "error": str(exc),
                                    }
                                )
                                continue
                            if acquired.year == year:
                                year_items.append(item)
                        row = _summarize_year(
                            candidate_id,
                            sensor,
                            year,
                            year_items,
                            aoi_geometry,
                            max_cloud_cover,
                        )
                        per_year[str(year)] = row
                        csv_rows[sensor].append(row)
                    summary["candidates"][candidate_id]["sensors"][sensor] = {
                        "collection_id": collection_id,
                        "status": "queried",
                        "years": per_year,
                        "item_count_all_years": len(all_items),
                        "cloud_and_metadata_screen_is_not_pixel_validation": True,
                    }
                except (STACRequestError, httpx.HTTPError) as exc:
                    error = str(exc)
                    LOG.exception(
                        "STAC collection query failed",
                        extra={
                            "candidate_id": candidate_id,
                            "collection_id": collection_id,
                        },
                    )
                    diagnostics["failures"].append(
                        {
                            "candidate_id": candidate_id,
                            "collection_id": collection_id,
                            "stage": "stac_search",
                            "error_type": type(exc).__name__,
                            "error": error,
                        }
                    )
                    diagnostics["collection_metadata"].setdefault(
                        collection_id, {"status": "unavailable", "error": error}
                    )
                    per_year = {}
                    for year in range(start_year, end_year + 1):
                        row = _empty_year(year, candidate_id, sensor)
                        row["failure"] = error
                        per_year[str(year)] = row
                        csv_rows[sensor].append(row)
                    summary["candidates"][candidate_id]["sensors"][sensor] = {
                        "collection_id": collection_id,
                        "status": "query_failed",
                        "years": per_year,
                        "item_count_all_years": None,
                    }

        _add_ancillary_availability(client, features, summary, diagnostics)
        diagnostics["aoi_source"] = aoi_source
        _write_outputs(
            summary, diagnostics, csv_rows, observation_records, start_year, end_year
        )
        return 1 if diagnostics["failures"] else 0
    finally:
        client.close()


def _add_ancillary_availability(
    client: STACClient,
    features: dict[str, Any],
    summary: dict[str, Any],
    diagnostics: dict[str, Any],
) -> None:
    ancillary: dict[str, Any] = {}
    for label, collection_id in (("copernicus_dem_glo_30", COLLECTIONS["dem"]),):
        try:
            metadata = client.collection(collection_id)
            results = {}
            for candidate_id, feature in features.items():
                items = list(
                    client.search(
                        collection_id,
                        feature["geometry"],
                        date(2021, 4, 22),
                        date(2021, 4, 22),
                    )
                )
                aoi = shape(feature["geometry"])
                item_geometries = [
                    shape(item["geometry"])
                    for item in items
                    if item.get("geometry")
                ]
                results[candidate_id] = {
                    "status": "catalogued",
                    "collection_id": collection_id,
                    "tile_items_intersecting_aoi": len(items),
                    "catalog_footprint_union_pct": _spatial_coverage_pct(
                        aoi, item_geometries
                    ),
                    "nominal_gsd_m": metadata.get("summaries", {}).get("gsd"),
                    "nodata_regions": "not assessed; DEM raster assets were not downloaded",
                    "asset_downloaded": False,
                }
            ancillary[label] = {"status": "available", "candidates": results}
        except Exception as exc:
            diagnostics["failures"].append(
                {
                    "collection_id": collection_id,
                    "stage": "ancillary_catalog_query",
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }
            )
            ancillary[label] = {
                "status": "query_failed",
                "error": str(exc),
                "candidates": {},
            }
    ancillary["wdpa"] = {
        "status": "not_in_planetary_computer_stac_catalog",
        "note": (
            "Protected-area boundaries must be obtained through the applicable "
            "Protected Planet/WDPA access route; they are contextual only and never "
            "substitute for mining-permission boundaries."
        ),
    }
    summary["ancillary_data"] = ancillary


def _write_outputs(
    summary: dict[str, Any],
    diagnostics: dict[str, Any],
    csv_rows: dict[str, list[dict[str, Any]]],
    observation_records: list[dict[str, Any]],
    start_year: int,
    end_year: int,
) -> None:
    REPORTS_PATH.mkdir(parents=True, exist_ok=True)
    for sensor, stem in SENSOR_FILES.items():
        _write_csv(
            REPORTS_PATH / f"{stem}_{start_year}_{end_year}.csv",
            csv_rows[sensor],
        )
    with gzip.open(
        REPORTS_PATH / f"stac_items_{start_year}_{end_year}.jsonl.gz",
        "wt",
        encoding="utf-8",
    ) as file:
        for record in observation_records:
            file.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    (REPORTS_PATH / "coverage_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    (REPORTS_PATH / "coverage_diagnostics.json").write_text(
        json.dumps(diagnostics, indent=2, ensure_ascii=False) + "\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("start_year", type=int)
    parser.add_argument("end_year", type=int)
    parser.add_argument("--max-cloud-cover", type=float, default=80.0)
    parser.add_argument(
        "--refresh-screening-aoi",
        action="store_true",
        help="refresh the candidate district geometries from geoBoundaries",
    )
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    if args.start_year > args.end_year:
        parser.error("start_year must be less than or equal to end_year")
    if not 0 <= args.max_cloud_cover <= 100:
        parser.error("--max-cloud-cover must be between 0 and 100")
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    return run(
        args.start_year,
        args.end_year,
        args.max_cloud_cover,
        refresh_screening_aoi=args.refresh_screening_aoi,
    )


if __name__ == "__main__":
    raise SystemExit(main())
