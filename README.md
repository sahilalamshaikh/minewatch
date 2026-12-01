# MineWatch

MineWatch is a research-oriented geospatial platform foundation for documenting and monitoring open-pit mining surface disturbance in India. It is designed to compare satellite-derived disturbance candidates with time-valid, source-verified mining permissions.

**Important:** A satellite-detected change is not proof of unauthorized or illegal mining. The initial project contains no preloaded mining records, permission boundaries, satellite observations, training labels or monitoring results.

## Current foundation

- FastAPI backend with versioned API, request validation, liveness/readiness checks and generated OpenAPI docs.
- PostgreSQL/PostGIS schema and Alembic migration for sites, administrative regions, versioned boundaries, permission records, observations, jobs, candidates, validation records and reports.
- GeoJSON, GeoPackage and zipped Shapefile boundary validation/import, plus interactive polygon drafting/editing. Imported/digitized boundaries remain unverified by default.
- React + TypeScript dashboard with MapLibre map, site registration, boundary/permission forms, monitoring/diagnostic empty states and database-backed analytics.
- Public STAC metadata coverage diagnostics for Sentinel-1 GRD, Sentinel-2 L2A, Landsat 8/9 Collection 2 Level-2 and Copernicus DEM GLO-30. No satellite rasters are downloaded and no processing or detection algorithm is enabled.

See the [system architecture](docs/architecture/system-architecture.md) and [development setup guide](docs/development/setup.md).

## Satellite archive diagnostics

Run `python scripts/verify_stac_coverage.py 2019 2024` from the repository root to query public STAC metadata for the candidate administrative screening areas. Outputs are saved under `reports/`; the report scope and pixel-validity limits are documented in the [coverage diagnostic guide](docs/development/setup.md#public-satellite-coverage-diagnostic). These screening regions are not mining lease boundaries or finalized study AOIs.

See the [Phase 5 data-acquisition report](docs/development/phase5-data-acquisition.md) for the actual 2019–2024 catalog counts, source limitations, AOI provenance and Windows environment findings.

## Requirements

- Python 3.12 or newer (Python 3.14 was used for the current development checks).
- Node.js 20.19+ or 22.12+.
- Docker Desktop or Docker Engine with Compose.

## Quick start (PowerShell)

From the repository root:

```powershell
Copy-Item .env.example .env
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
notepad .env
notepad backend\.env
```

Set a local PostgreSQL password in `.env`, and set the matching password in `backend\.env` under `DATABASE_URL`. Use URL-encoded characters if the password contains reserved URL characters. Then:

```powershell
docker compose up -d db
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Set-Location backend
alembic upgrade head
uvicorn app.main:app --reload
```

In another PowerShell terminal:

```powershell
Set-Location frontend
npm install
npm run dev
```

Open the frontend at `http://localhost:5173`. The API is at `http://localhost:8000`; OpenAPI/Swagger documentation is at `http://localhost:8000/docs`.

## Quick start (Linux/macOS)

```bash
cp .env.example .env
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
# Set the same local-only database password in .env and backend/.env.
docker compose up -d db
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.txt
(cd backend && alembic upgrade head && uvicorn app.main:app --reload)
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

## Current limitations

- The map uses an OpenStreetMap basemap but does not preload state/district boundaries, mine locations or lease polygons. Import verified administrative/boundary data before treating map overlays as official.
- The database is intentionally empty after migrations. The overview reads actual database counts; no example research records are inserted.
- Public STAC metadata discovery and coverage diagnostics are implemented; satellite raster ingestion, pixel-level cloud/NoData assessment and Google Earth Engine authentication/provider calls are not. Diagnostics distinguish catalog items from pixel-valid observations.
- Processing workers are not configured. Job-submission and report-generation endpoints return an explicit service-unavailable response instead of claiming a job/result exists.
- Authentication is not implemented. Do not expose record-writing API endpoints to an untrusted public network.
- The public OSM tile service requires internet access and appropriate attribution; production use should follow its tile usage policy.

Do not commit `.env` files, raw data, source documents or generated satellite products.
