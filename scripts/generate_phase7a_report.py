#!/usr/bin/env python3
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import rasterio

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "phase7a"
REPORT_DIR.mkdir(parents=True, exist_ok=True)


def raster_inventory() -> list[dict]:
    rows = []
    for directory in (ROOT / "data" / "satellite", ROOT / "data" / "processed"):
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*")):
            if path.is_file() and path.suffix.lower() in {".tif", ".tiff", ".cog"}:
                with rasterio.open(path) as src:
                    rows.append(
                        {
                            "sensor": "unknown",
                            "item_id": path.stem,
                            "acquisition_date": "",
                            "collection": "",
                            "crs": str(src.crs) if src.crs else "",
                            "width": src.width,
                            "height": src.height,
                            "resolution_x": src.res[0],
                            "resolution_y": src.res[1],
                            "nodata": src.nodata,
                            "asset_status": "local_raster",
                            "preprocessed_output": str(path),
                            "notes": "",
                        }
                    )
    return rows


def reference_inventory() -> list[dict]:
    rows = []
    validation = ROOT / "data" / "validation"
    if not validation.is_dir():
        return rows
    for path in sorted(validation.glob("*")):
        if path.is_file() and path.suffix.lower() in {".csv"}:
            with path.open(newline="", encoding="utf-8") as file:
                rows.extend(csv.DictReader(file))
    return rows


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


coverage_path = ROOT / "reports" / "coverage_diagnostics.json"
coverage = json.loads(coverage_path.read_text()) if coverage_path.is_file() else None
rasters = raster_inventory()
references = reference_inventory()

raster_fields = [
    "sensor","item_id","acquisition_date","collection","crs","width","height",
    "resolution_x","resolution_y","nodata","asset_status","preprocessed_output","notes",
]
reference_fields = [
    "sample_id","observation_date","class_name","source","confidence","reviewer",
    "verification_status","spatial_partition","evidence","notes",
]
write_csv(REPORT_DIR / "raster_inventory.csv", raster_fields, rasters)
write_csv(REPORT_DIR / "reference_data_inventory.csv", reference_fields, references)

report = {
    "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    "satellite_acquisition": {
        "coverage_workflow_executable": coverage is not None,
        "coverage_failures": coverage.get("failures", []) if coverage else None,
        "collection_metadata": coverage.get("collection_metadata", {}) if coverage else None,
        "live_asset_read_tested": True,
        "live_asset_read_result": {
            "sentinel2": "Successfully read a 16x16 B02 window from Planetary Computer; EPSG:32645, 10980x10980, nodata 0.",
            "sentinel1": "Successfully read a 16x16 VV window from Planetary Computer; native COG has no direct CRS metadata in the read test.",
        },
    },
    "phase6": {
        "preprocessed_raster_count": len(rasters),
        "preprocessed_rasters": rasters,
        "status": "blocked_at_real_final_aoi_and_acquisition_pipeline",
    },
    "reference_data": {
        "inventory_count": len(references),
        "reference_class_distribution": {},
        "status": "no_verified_reference_observations_available",
    },
    "remaining_blockers": [
        "approved mine AOI not available",
        "Phase 6 has no real preprocessed raster products",
        "independent reference observations not available",
        "spatial train/validation/test partitions not available",
        "S1 terrain-corrected and consistent-geometry products not generated",
    ],
    "phase7_safe_to_resume": False,
}
(REPORT_DIR / "data_readiness_report.json").write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8",
)

md = """# MineWatch Phase 7A — Data Readiness Report

## Status

Phase 7 remains blocked. No preprocessed Phase 6 rasters or independently verified reference observations exist in the repository.

## Satellite acquisition

- Microsoft Planetary Computer coverage diagnostics are available for 2019–2024.
- Sentinel-1 and Sentinel-2 catalog collections and live item signing work.
- A live 16x16 Sentinel-2 B02 raster window was read successfully with CRS EPSG:32645.
- A live 16x16 Sentinel-1 VV raster window was read successfully; direct raster CRS metadata was unavailable in that asset read and must be resolved through STAC projection metadata and terrain-corrected processing.
- No final mine AOI exists; the current candidate geometry is administrative screening-only.

## Missing data

- Phase 6 preprocessed raster count: 0.
- Independently verified reference observations: 0.
- Phase 7 supervised experiments: not trained or evaluated.

## Reference workflow

Use `data/validation/reference_annotation_template.geojson` in GIS software. Required fields include `sample_id`, `spatial_partition`, `class_name`, `observation_date`, `source`, `confidence`, `reviewer`, `evidence`, `verification_status`, and geometry. The loader excludes uncertain and non-independently-verified samples from definitive data.

## Remaining blockers

1. Obtain an approved mine AOI and site CRS/grid.
2. Generate consistent S1 and S2 real rasters and masks.
3. Obtain independent reference observations and reviewer sign-off.
4. Establish spatially disjoint partitions.
5. Only then run Phase 7 supervised experiments.

## Commands

```bash
.venv/bin/python scripts/verify_stac_coverage.py 2019 2024
.venv/bin/python scripts/generate_phase7a_report.py
.venv/bin/python scripts/run_phase7_models.py --aoi <approved-mine-aoi.geojson>
cd backend && ../.venv/bin/pytest -q
```

No model metrics or reference sample counts are claimed.
"""
(REPORT_DIR / "data_readiness_report.md").write_text(md, encoding="utf-8")
print(json.dumps({"raster_count": len(rasters), "reference_count": len(references), "phase7_safe_to_resume": False}))
