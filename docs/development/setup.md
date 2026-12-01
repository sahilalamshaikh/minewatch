# MineWatch Development Setup

## Requirements

- Python 3.12+ (Python 3.14 was validated in the current workspace).
- Node.js 20.19+ or 22.12+ and npm.
- Docker Engine/Desktop with Docker Compose.
- Network access to package registries and, for the current map basemap, OpenStreetMap tiles.

The host currently has Python 3.14, Node 24, npm 11 and Docker Compose. Host `psql` and `pg_isready` utilities are not installed; the PostgreSQL container supplies them. The backend virtual environment and frontend dependencies are project-local.

## Environment configuration

1. Copy `.env.example` to `.env`. Configure `POSTGRES_USER`, `POSTGRES_DB`, `POSTGRES_PASSWORD` and optional port.
2. Copy `backend/.env.example` to `backend/.env`. Set `DATABASE_URL` to the same database credentials and configure allowed frontend origins.
3. Copy `frontend/.env.example` to `frontend/.env` if the API is not at `http://localhost:8000/api/v1`.
4. Keep `.env` files private and do not commit credentials. URL-encode reserved characters in the database URL password.
5. `GEE_PROJECT` is optional Google Earth Engine configuration only. It does not install Earth Engine, validate credentials or enable Earth Engine catalog queries. The public STAC coverage diagnostic works independently.

## Database setup

```bash
docker compose up -d db
cd backend
alembic upgrade head
```

The migration enables the PostGIS extension and creates the schema. It does not insert state, district, mine, permission, satellite or validation records. Check readiness at `GET /health/ready`; the endpoint requires a configured database and enabled PostGIS extension.

To inspect database service status:

```bash
docker compose ps
docker compose exec db sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

On PowerShell, use:

```powershell
docker compose ps
docker compose exec db pg_isready -U minewatch -d minewatch
```

## Start backend and frontend

Start the backend from `backend/` after activating the project virtual environment:

```bash
uvicorn app.main:app --reload
```

Start the frontend from `frontend/`:

```bash
npm install
npm run dev
```

Backend API docs: `http://localhost:8000/docs`. Frontend: `http://localhost:5173`.

### Windows PowerShell commands

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Set-Location backend
alembic upgrade head
uvicorn app.main:app --reload
```

In a second terminal:

```powershell
Set-Location frontend
npm install
npm run dev
```

If PowerShell blocks activation, use the Python executable directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The backend `.env` is loaded relative to the backend working directory. Ensure `DATABASE_URL` is set in that file or in the process environment.

## Tests and checks

```bash
cd backend
pytest -q
npm --prefix ../frontend run build
```

PostGIS integration tests require `DATABASE_URL` to point to a disposable development/test database with migrations applied. The tests use transaction rollback and do not retain their test records.

## Public satellite-coverage diagnostic

From the repository root, run:

```bash
python scripts/verify_stac_coverage.py 2019 2024
```

The script queries Microsoft Planetary Computer STAC for Sentinel-1 GRD,
Sentinel-2 L2A, Landsat Collection 2 Level-2 (filtered to Landsat 8/9), and
Copernicus DEM GLO-30 metadata. It uses the pinned 2021 geoBoundaries India
ADM2 screening polygons in `data/aoi/candidate_screening.geojson`; on first
run it downloads and records this source snapshot. These are administrative
screening regions only, not mine or permission boundaries. Use
`--refresh-screening-aoi` to deliberately refresh the source geometry. Full
source administrative geometry files are kept under the ignored
`data/boundaries/` directory.

Generated reports are written under `reports/`. The optical quality screen
requires the listed surface-reflectance/QA assets and scene-level cloud cover
at or below 80%; Sentinel-1 requires IW mode and VV+VH polarization assets.
This is catalog-metadata screening, not pixel-level validation: the diagnostic
does not download imagery, apply cloud/shadow masks, or verify raster NoData.
The configured cloud threshold can be changed with `--max-cloud-cover`.

The diagnostic only stores item identifiers, acquisition metadata, available
asset keys and an item API URL in its compressed JSONL manifest. It does not
store signed asset URLs or credentials. Query errors and missing AOI sources
are recorded in `coverage_diagnostics.json`; unavailable counts remain null,
not zero.

## Data and files

The `data/` directories are empty and intended for local workflows. Their contents are ignored by Git. Do not commit government permission documents, raw satellite imagery or generated output without checking the relevant source terms and repository policy.

## Troubleshooting

- **API readiness returns 503:** Check backend `.env`, Docker container status, credentials, port and that the migration ran.
- **Migration fails on a non-PostGIS database:** Use the provided `postgis/postgis` Compose image or configure an equivalent PostgreSQL instance with PostGIS installed.
- **Frontend cannot reach API:** Confirm the backend is running and `VITE_API_BASE_URL` points to the API's `/api/v1` prefix.
- **No map basemap:** Check internet access and OpenStreetMap tile availability. Empty project data remains an expected state.
- **Processing endpoint returns 503:** Worker/provider infrastructure is not part of this initial foundation.
