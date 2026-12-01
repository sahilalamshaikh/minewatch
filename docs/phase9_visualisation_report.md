# MineWatch Phase 9 — Mining Area Visual Explorer

## Implementation assessment

Existing reusable components:

- React/TypeScript application and sidebar navigation.
- MapLibre-GL interactive map foundation.
- FastAPI versioned diagnostics API.
- PostgreSQL/PostGIS boundary and permission models.
- Phase 6B real Sentinel-2 raster inventory.
- Existing reference and data-readiness reports.

Available real datasets:

- 18 Sentinel-2 20 m EPSG:32645 GeoTIFFs under `data/processed/phase6b`.
- Before and after acquisition IDs and dates for the existing 5 km administrative screening subset.
- A real before/after NDVI PNG and real RGB/NDVI/BSI previews.

Missing datasets:

- Registered mine site geometry.
- Official or verified mining boundary.
- Actual mine-specific permission boundary and depth/elevation limit.
- DEM or other elevation raster.
- Repeat or baseline elevation observations.
- Independent reference observations.
- Sentinel-1 RTC rasters covering the target grid.

## Implemented interface

A new **Mining Area Visual Explorer** page is registered in the existing React navigation. It provides:

- Real Sentinel-2 RGB before/after layer controls.
- NDVI and BSI layer controls.
- NDVI/BSI change controls.
- A right-side provenance and availability inspector.
- Explicit unavailable states for 3D terrain, excavation depth and permission overlays.

The page does not use the dashboard's district-scale geometry as a mine boundary.

## Backend API

`GET /api/v1/diagnostics/visual-explorer` returns:

- real Sentinel-2 availability,
- observation item IDs and dates,
- preview names,
- missing terrain status,
- missing excavation-depth status,
- missing permission status.

## Excavation depth

Excavation depth is not calculated. The interface displays:

"Actual excavation depth cannot currently be estimated because suitable elevation evidence is unavailable."

No fictional depth values are displayed.

## 3D terrain

A 3D terrain implementation is not claimed. No real DEM raster is available, so the interface shows terrain 3D as unavailable instead of constructing a synthetic model.

## Screening limitation

The existing visual previews are from a 5 km derived subset of the Noamundi–Joda–Barbil administrative screening polygon. They are not a registered mine or permission boundary.
