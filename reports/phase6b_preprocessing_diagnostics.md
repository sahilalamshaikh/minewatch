# MineWatch Phase 6B — Real Satellite Preprocessing Diagnostics

## Status summary

| Area | Status |
|---|---|
| Repository and execution audit | Implemented |
| Sentinel-2 real raster retrieval | Executed successfully |
| Sentinel-2 bands, masks and indices | Executed and independently readable |
| Sentinel-2 before/after/change products | Executed on a 20 m common grid |
| Sentinel-1 RTC retrieval | Collection and assets verified |
| Sentinel-1 real target raster outputs | Blocked by footprint coverage |
| Final mine-AOI processing | Blocked |
| Supervised model training | Not started |

## Precise Phase 6 recovery finding

Phase 6 had coverage-only code and processing primitives, but no real-raster execution script. It neither searched/selected real assets nor wrote actual S1/S2 output rasters. The missing-raster cause was not a STAC outage: live STAC collection access and asset signing were verified.

The Phase 6B pipeline now has a real execution entry point:

```bash
.venv/bin/python scripts/phase6b_real_preprocessing.py \
  --aoi data/aoi/candidate_screening.geojson \
  --candidate-id noamundi_joda_barbil \
  --before-start 2024-01-01 --before-end 2024-01-31 \
  --after-start 2024-12-01 --after-end 2024-12-31 \
  --resolution 20 --clip-radius-km 5 \
  --output data/processed/phase6b
```

## Actual Sentinel-2 output

The clean run used a 505 x 505 pixel grid with EPSG:32645 and 20 m resolution. The target is a derived 5 km subset of the administrative Noamundi–Joda–Barbil screening geometry, not an approved mine or lease boundary.

Before:

- Item: `S2A_MSIL2A_20240102T045211_R076_T45QUE_20240102T084124`
- Acquisition: 2024-01-02 04:52:11 UTC
- Scene cloud metadata: 0.0%

After:

- Item: `S2A_MSIL2A_20241227T045221_R076_T45QUE_20241227T083652`
- Acquisition: 2024-12-27 04:52:21 UTC
- Scene cloud metadata: 0.00026%

All six surface-reflectance bands and both index rasters were readable. The grid has 255,025 pixels. NDVI and BSI contain 196,042 valid pixels, a 76.87% valid fraction, after SCL exclusion and the AOI mask.

The processed bands are:

- B02
- B03
- B04
- B08
- B11
- B12
- NDVI
- BSI
- NDVI change
- BSI change

Surface reflectance was divided by 10,000. B11/B12 were resampled to the 20 m common grid using bilinear resampling; B03/B04/B08 were also aligned to the common grid. SCL was resampled with nearest-neighbor resampling and classes 0, 1, 2, 3, 8, 9, 10 and 11 were excluded.

## Sentinel-1 RTC status

The `sentinel-1-rtc` collection and VV/VH assets are available and correctly identified as radiometrically terrain-corrected gamma-naught products. No compatible descending relative-orbit 48 RTC VV/VH product footprint covered the target grid in the January or December period. Therefore no Sentinel-1 or S1 temporal-change rasters were generated.

This is preferable to fabricating or labeling unregistered GRD outputs as analysis-ready RTC products.

## Independent raster validation

Every generated Sentinel-2 GeoTIFF has:

- CRS EPSG:32645
- 505 x 505 dimensions
- 20 m x 20 m resolution
- NaN NoData
- Non-empty, non-constant valid pixel values
- A matching affine transform

Generated visualization:

- [Before/after NDVI PNG](../../data/processed/phase6b/phase6b_ndvi_before_after.png)

Inventories and diagnostics:

- [Raster inventory](../../data/processed/phase6b/raster_inventory.csv)
- [Processing diagnostics](../../data/processed/phase6b/phase6b_diagnostics.json)

## Test status

The complete focused suite passed **29 tests** after starting the PostGIS container.

The suite covers index calculations, NoData handling, cloud/SCL masking, temporal windows, GeoTIFF metadata, Phase 6B scaling, temporal changes, STAC/STAC pagination, diagnostics and spatial validation.

## Remaining blockers

1. Replace the administrative/district-derived subset with a final approved mine AOI.
2. Verify Sentinel-1 RTC footprint coverage for the approved AOI and matching orbit geometry.
3. Add independent, verified reference observations.
4. Use the real products only after a spatial reference/label review.
5. Do not initiate supervised model training or legal-compliance analysis.
