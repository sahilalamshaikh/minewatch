# MineWatch Phase 7A — Data Readiness Report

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
