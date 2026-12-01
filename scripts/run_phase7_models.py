#!/usr/bin/env python3
"""Phase 7 supervised-model entry point.

This script deliberately stops unless real Phase 6 rasters and independently
verified reference observations are supplied. It never generates synthetic
labels or fabricated accuracy results.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def raster_files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    return sorted(
        path
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in {".tif", ".tiff", ".cog"}
    )


def reference_files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    return sorted(
        path
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in {".geojson", ".gpkg", ".shp", ".csv"}
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--aoi", type=Path, required=True)
    parser.add_argument("--features", type=Path, default=ROOT / "data" / "processed")
    parser.add_argument("--references", type=Path, default=ROOT / "data" / "validation")
    parser.add_argument("--config", type=Path, default=ROOT / "config" / "phase7-modeling.json")
    args = parser.parse_args()

    blockers: list[str] = []
    if not args.aoi.is_file():
        blockers.append(f"approved mine AOI file not found: {args.aoi}")
    rasters = raster_files(args.features)
    references = reference_files(args.references)
    if not rasters:
        blockers.append("no actual Phase 6 raster outputs found")
    if not references:
        blockers.append("no independently verified reference dataset found")
    if not args.config.is_file():
        blockers.append(f"model configuration not found: {args.config}")

    report = {
        "status": "blocked",
        "supervised_training_enabled": False,
        "blockers": blockers,
        "actual_raster_files": [str(path) for path in rasters],
        "actual_reference_files": [str(path) for path in references],
        "metrics": None,
    }
    print(json.dumps(report, indent=2))
    return 2 if blockers else 0


if __name__ == "__main__":
    raise SystemExit(main())
