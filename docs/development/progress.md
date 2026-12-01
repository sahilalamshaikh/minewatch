# MineWatch Phase 4 Development Progress

## Status

The initial application foundation and Phase 5 public STAC metadata inventory have been implemented and smoke-tested. This is not a complete satellite-monitoring system: satellite raster ingestion, disturbance detection, sensor fusion, validation results, and legal-compliance determinations are not implemented.

## Implemented

- FastAPI application with versioned API modules, request validation, structured logging, liveness and PostGIS readiness checks.
- PostgreSQL/PostGIS SQLAlchemy models and an initial Alembic migration for administrative regions, sites, versioned boundaries, permissions, observations, processing jobs, candidates, validation records, and reports.
- Geometry validation, CRS transformation to EPSG:4326, geodesic area calculation, and GeoJSON/GeoPackage/zipped Shapefile import interfaces. Imported and digitized boundaries are unverified by default.
- Append-only permission record versions with validity dates and optional links to boundary versions. Permission entry cannot mark a record verified.
- React/TypeScript dashboard, MapLibre map, data-backed empty states, site registration, boundary upload/digitization UI, permission entry, and diagnostics.
- Earth Engine configuration diagnostics and satellite-provider interface contracts. Credentials and satellite results are not embedded in the frontend.
- Public STAC metadata coverage pipeline and diagnostic charts for Sentinel-1 GRD, Sentinel-2 L2A, Landsat 8/9 C2 L2 and Copernicus DEM GLO-30; see the [Phase 5 report](./phase5-data-acquisition.md).
- Setup instructions and the [system architecture](../architecture/system-architecture.md).

## Verification performed

Environment observed: Python 3.14.2, Node.js 24.22.2, npm 11.19.1, and Docker Compose.

- PostGIS container reported healthy and accepted PostgreSQL connections.
- Initial Alembic migration applied; `alembic check` reported no pending schema operations.
- Backend tests: **11 passed**. Coverage includes liveness/readiness, geometry validation and CRS transformation, site/boundary/permission record creation, permission date and verification-status validation, and GeoJSON import.
- Frontend `npm run build`: **passed** with TypeScript checking and Vite production bundling.
- Frontend `npm audit`: **0 vulnerabilities**.
- Live HTTP smoke checks returned **200** for API liveness, API readiness, the empty database-backed overview, and the Vite frontend.
- The overview reported zero database records during the smoke test; the test suite rolls back its fixture records. No research or monitoring results were fabricated.

## Outstanding warnings and limitations

- Vite reports a large MapLibre vendor chunk (about 1.10 MB minified, 304 kB gzip). The production build succeeds; further lazy-loading or dependency-level optimization remains optional follow-up work.
- Backend tests emit a Starlette deprecation warning about its current `httpx` test client integration. Tests still pass.
- The frontend was HTTP-smoke-tested and production-built, but no interactive browser or end-to-end UI test was run.
- No official state/district dataset, mining-site records, permission documents, lease boundaries, validation labels, or satellite imagery have been loaded.
- Satellite raster ingestion and processing, DEM raster/NoData validation, disturbance detection, sensor fusion, and performance evaluation are not implemented.
- No background worker is configured. Processing-job submission and report generation return explicit HTTP 503 responses.
- Authentication and authorization are not implemented. Do not expose write APIs on a public network.
- Google Earth Engine credentials/provider access have not been configured or verified.

## Phase 5 — satellite archive coverage

- Implemented the reusable STAC client, retry/pagination behavior, metadata quality screening, and the `scripts/verify_stac_coverage.py` command.
- Ran `python scripts/verify_stac_coverage.py 2019 2024` against the live Microsoft Planetary Computer STAC API. Sentinel-1 GRD, Sentinel-2 L2A, Landsat C2 L2 and Copernicus DEM GLO-30 metadata endpoints were available; the recorded run has **0 catalog-access failures**.
- Generated three yearly coverage CSVs, JSON summary/diagnostics, source-stamped candidate administrative screening geometries, and a compressed manifest containing **15,257 STAC item metadata records**.
- The candidate geometries are district-scale screening polygons, not study mine AOIs or lease polygons. Counts represent scene catalog items and metadata-screen passes; no pixels or raster NoData were inspected. No primary study site was finalized.
- Exposed the report at `GET /api/v1/diagnostics/coverage` and added annual/monthly comparison charts and quality/missing-month summaries to the dashboard.
- Focused satellite/geometry/diagnostics tests: **13 passed**. Frontend production build passed; `npm audit` found **0 vulnerabilities**.
- A broader backend test invocation was attempted but could not connect to the local PostGIS database because the supplied database credentials were rejected. PostGIS itself reports healthy. This is separate from the successful STAC queries and focused tests.
- Current Python/Pydantic imports work on Linux/Python 3.14. A Windows CPython 3.14 pydantic-core wheel exists, but this workspace has no Windows/WSL shell or `.venv-stac`; the reported WDAC block could not be reproduced and must not be bypassed.
- Full evidence, counts, source links, AOI/grid decisions and blockers are in the [Phase 5 data-acquisition report](./phase5-data-acquisition.md).

## Phase 6 — preprocessing foundation

- Added Rasterio-based GeoTIFF, index, mask, alignment and DEM terrain primitives.
- Added STAC asset search/sign/download helpers using Planetary Computer and httpx.
- Added temporal-window, transparent candidate-rule and threshold-sensitivity functions.
- Added a versioned JSON processing configuration with a 20 m Sentinel-2 SWIR grid and separate sensor experiment concepts.
- The processing API reports foundation readiness and explicit blockers; it does not report fabricated data or processing success.
- No final mine AOI or real satellite raster was available, so no real disturbance rasters or diagnostic graphs were generated.
- Focused unit/integration tests: **20 passed**.
- Complete blocker and implementation documentation is in the [Phase 6 preprocessing report](./phase6-preprocessing.md).

## Phase 7 — comparative model foundation

- Added a reference-observation loader with definitive/uncertain classes and provenance fields.
- Added spatial partition, feature-matrix, baseline model, metric and model-serialization helpers.
- Added a model configuration and explicit blocked model API status.
- Added a supervised-training entry point that refuses execution without a mine AOI, actual raster features and verified reference data.
- No model artifacts, sample counts or accuracy metrics were generated.
- Complete implementation/blocker documentation is in the [Phase 7 modeling report](./phase7-modeling.md).

## Phase 7A — data readiness recovery

- Reran the live STAC coverage workflow using the project `.venv`; collection searches completed with 0 catalog failures.
- Verified live asset signing and read access for Sentinel-1 VV and Sentinel-2 B02 items.
- Confirmed the missing Phase 6 rasters are due to the absence of an approved mine AOI and an executed real-raster acquisition/preprocessing run, not failed STAC collection discovery.
- Found 0 local Phase 6 rasters and 0 verified reference observations.
- Added a GIS-compatible empty GeoJSON reference annotation template.
- Generated [Phase 7A readiness reports](../../reports/phase7a/data_readiness_report.md); Phase 7 safely remains blocked.

## Phase 7B — study AOI and reference-readiness work

- Compared live 2019–2024 Sentinel-1 RTC catalog coverage for all three district-scale candidates.
- Recorded 1,153 Noamundi–Joda–Barbil, 438 Korba and 664 Sukinda RTC items with VV/VH and orbit metadata.
- Confirmed that no candidate has a final study AOI or approved permission boundary.
- Preserved all existing Phase 6B Sentinel-2 outputs and documented that they are reusable only as screening outputs.
- Expanded the reference schema for observation and comparison dates, evidence, imagery date, verification status and reviewer notes.
- Added empty GIS-compatible candidate-status and reference-annotation templates.
- Added 31 passing Phase 7B/focused tests.
- Phase 7C remains blocked until an approved mine AOI and independently verified reference observations exist.

## Run instructions

Use the platform-specific instructions in [setup.md](./setup.md). Configure local database credentials in ignored `.env` files before starting the services. No credentials or real mining records should be committed.
