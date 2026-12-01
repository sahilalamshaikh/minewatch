# MineWatch Phase 6 — Preprocessing and Initial Disturbance Detection

## Status

Phase 6 foundations are implemented, but real satellite raster processing and disturbance products are **blocked** by missing Phase 6 prerequisites:

- No selected, verified mine AOI exists. The repository contains district-scale administrative screening polygons only.
- No official, dated mine/lease boundary exists.
- No approved independent reference-data source exists.
- No actual Sentinel-1, Sentinel-2, Landsat or DEM raster has been downloaded or ingested.

Accordingly, this phase does not claim to have processed actual imagery, created disturbance maps, or generated temporal graphs. The implementation provides reproducible unit-tested processing components that become executable when those prerequisites are supplied.

## Files added

- `backend/app/geospatial/raster.py`: safe spectral ratios, Sentinel-2 Scene Classification mask, linear-to-dB conversion, relative change, terrain derivatives, GeoTIFF writing and Rasterio alignment.
- `backend/app/satellite/acquisition.py`: STAC item search, Planetary Computer signing, bounded asset downloads and SHA-256 recording.
- `backend/app/satellite/processing.py`: temporal-window construction, transparent baseline candidate rules and threshold-sensitivity output.
- `config/phase6-processing.json`: versioned processing parameters for the initial rule set.
- `backend/tests/test_processing.py`: unit tests for indices, NoData, mask rules, temporal windows, GeoTIFF metadata and raster alignment.
- `GET /api/v1/diagnostics/processing`: API-compatible processing readiness and blocker report.

## Processing contract

### Sentinel-2

- Use Level-2A bands B02 (blue), B04 (red), B08 (NIR), B11 and B12 (SWIR), and SCL.
- Reflected surface data require the 10,000 reflectance scaling convention in the configuration before index calculations.
- The 20 m analysis grid is justified when SWIR bands are used. No source band is presented as having higher native information than it actually has.
- SCL classes 0, 1, 2, 3, 8, 9, 10 and 11 are excluded. This excludes no-data, saturated/dark pixels, cloud shadow, medium/high cloud, thin cirrus and snow.
- NDVI is `(B08-B04)/(B08+B04)`.
- BSI is `((B11+B04)-(B08+B02))/((B11+B04)+(B08+B02))`.

### Sentinel-1

- Require IW mode and VV/VH metadata and assets.
- Preserve both linear and dB representations explicitly.
- Acquisition geometry controls, orbit direction, relative orbit and compatible acquisition geometries must be recorded before temporal differencing.
- Border noise, thermal noise and terrain correction require source-specific product processing; no fabricated correction is inferred by catalog metadata.

### DEM

- Copernicus DEM GLO-30 remains the target static terrain source.
- The implementation derives elevation context, slope and hillshade when an actual DEM raster is supplied.
- It does not derive excavation depth or mineral volume from DEM difference or a static elevation model.

### Baseline disturbance rule

The initial transparent candidate rule is:

- NDVI decrease at or below `-0.10`, and
- BSI increase at or above `0.10`.

Radar is optional under the default configuration. When enabled, both VV and VH absolute temporal change must be at least `2 dB`. The threshold values are in `config/phase6-processing.json`, not hard-coded inside the API.

The candidates are potential surface-disturbance observations. They are not mining determinations or evidence of illegal mining.

## Comparative experiments

Separate configuration/reporting paths are retained conceptually for:

- Sentinel-2-only optical features.
- Sentinel-1-only radar features.
- A combined, aligned-grid decision or feature result.

No experiment is reported ready until all use the same approved AOI, analysis periods, spatial grid and independent reference conditions.

## Diagnostics and real-data outputs

No actual diagnostics were generated because there are no raster inputs. The existing Phase 5 coverage reports remain the only real data evidence. Future processing will require:

- annual/seasonal NDVI and BSI profiles;
- VV/VH profiles;
- before-and-after imagery;
- indicator and candidate maps;
- valid-observation and missing-data summaries;
- threshold-sensitivity tables and charts;
- acquisition IDs/dates, CRSs, transforms, software versions and SHA-256 checksums.

## Validation

The focused unit suite reports **20 tests passed** for Phase 6 plus existing STAC, diagnostics, geometry and health tests.

The tests cover:

- NDVI and BSI calculation;
- division by zero and NaN handling;
- Sentinel-2 SCL masking;
- linear-to-dB conversion;
- annual temporal windows;
- baseline candidate masking;
- threshold sensitivity;
- GeoTIFF CRS, transform, resolution, NoData and band description;
- raster alignment.

## Remaining blockers

1. Obtain a final mine AOI and approved CRS/grid definition.
2. Obtain official, time-valid, versioned mining permissions/boundaries.
3. Confirm independent reference samples and spatially disjoint evaluation regions.
4. Download or process real S1/S2/Landsat/DEM rasters through the acquisition interfaces.
5. Apply pixel-level cloud, shadow, noise, geometry and NoData validation.
6. Produce and verify GeoTIFFs and real diagnostics.

No final model-performance claims are made.

## Phase 6B real-raster recovery

The real-data recovery pipeline is implemented at `scripts/phase6b_real_preprocessing.py`.

An executed 2024 January/December 505 x 505 pixel test on a 5 km derived subset of the Noamundi–Joda–Barbil administrative screening geometry produced real Sentinel-2 Level-2A products on a 20 m EPSG:32645 grid:

- B02, B03, B04, B08, B11 and B12 surface-reflectance rasters.
- Before/after NDVI and BSI rasters.
- After-minus-before NDVI and BSI change rasters.
- NDVI before/after visualization.
- Raster inventory and processing diagnostics.

The before and after scenes are `S2A_MSIL2A_20240102T045211_R076_T45QUE_20240102T084124` and `S2A_MSIL2A_20241227T045221_R076_T45QUE_20241227T083652`. Both raster footprints fully covered the target grid. Sentinel-2 SCL was used to mask excluded classes. The target contains 255,025 pixels; 196,042 remained valid for indices and change products.

Sentinel-1 RTC was not generated for this target. The inspected descending relative-orbit 48 RTC VV/VH footprints did not cover the target grid, so the pipeline recorded the branch as unavailable rather than generating unregistered or empty outputs.

This is not a mine-AOI product. The geometry remains an administrative district-derived 5 km screening subset, not verified mining or lease geometry.
