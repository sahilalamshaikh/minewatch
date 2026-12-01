import json
import tempfile
import uuid
from datetime import date
from pathlib import Path

import geopandas as gpd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from geoalchemy2.shape import from_shape, to_shape
from shapely.geometry import mapping, shape
from shapely.ops import unary_union
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import database_session
from app.geospatial.validation import validate_geometry
from app.models.geography import MiningSite
from app.models.permissions import BoundaryVersion
from app.schemas.common import BoundaryCreate, BoundaryOut

router = APIRouter(prefix="/boundaries", tags=["mining boundaries"])
MAX_UPLOAD_BYTES = 50 * 1024 * 1024


def _boundary_out(row: BoundaryVersion) -> BoundaryOut:
    return BoundaryOut(
        id=row.id,
        site_id=row.site_id,
        geometry=mapping(to_shape(row.geom)),
        source_type=row.source_type,
        verification_status=row.verification_status,
        valid_from=row.valid_from,
        valid_to=row.valid_to,
        source_crs=row.source_crs,
        area_m2=row.area_m2,
        source_reference=row.source_reference,
    )


def _check_dates(valid_from: date | None, valid_to: date | None) -> None:
    if valid_from and valid_to and valid_to < valid_from:
        raise HTTPException(status_code=422, detail="Permission expiry date precedes its start date")


def _insert_boundary(
    db: Session,
    site_id: uuid.UUID,
    geometry: dict,
    source_crs: str,
    source_type: str,
    valid_from: date | None,
    valid_to: date | None,
    source_reference: str | None,
    attributes: dict,
) -> BoundaryVersion:
    if db.get(MiningSite, site_id) is None:
        raise HTTPException(status_code=404, detail="Mining site was not found")
    _check_dates(valid_from, valid_to)
    try:
        validated = validate_geometry(geometry, source_crs)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    boundary = BoundaryVersion(
        site_id=site_id,
        geom=from_shape(validated.geometry, srid=4326),
        source_type=source_type,
        verification_status="unverified",
        valid_from=valid_from,
        valid_to=valid_to,
        source_crs=validated.source_crs,
        area_m2=validated.area_m2,
        source_reference=source_reference,
        attributes=attributes,
    )
    db.add(boundary)
    db.commit()
    db.refresh(boundary)
    return boundary


@router.get("", response_model=list[BoundaryOut])
def list_boundaries(site_id: uuid.UUID | None = None, db: Session = Depends(database_session)):
    query = select(BoundaryVersion).order_by(BoundaryVersion.recorded_at.desc())
    if site_id:
        query = query.where(BoundaryVersion.site_id == site_id)
    return [_boundary_out(row) for row in db.scalars(query)]


@router.post("/manual", response_model=BoundaryOut, status_code=201)
def create_manual_boundary(payload: BoundaryCreate, db: Session = Depends(database_session)):
    boundary = _insert_boundary(
        db=db,
        site_id=payload.site_id,
        geometry=payload.geometry,
        source_crs=payload.source_crs,
        source_type="manual_digitization",
        valid_from=payload.valid_from,
        valid_to=payload.valid_to,
        source_reference=payload.source_reference,
        attributes=payload.attributes,
    )
    return _boundary_out(boundary)


@router.post("/import", response_model=BoundaryOut, status_code=201)
async def import_boundary(
    site_id: uuid.UUID = Form(...),
    valid_from: date | None = Form(default=None),
    valid_to: date | None = Form(default=None),
    source_reference: str | None = Form(default=None),
    layer: str | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(database_session),
):
    extension = Path(file.filename or "").suffix.lower()
    if extension not in {".json", ".geojson", ".gpkg", ".zip"}:
        raise HTTPException(
            status_code=415,
            detail="Use GeoJSON, GeoPackage, or a ZIP containing a Shapefile and sidecar files",
        )
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Boundary upload exceeds the 50 MiB limit")
    _check_dates(valid_from, valid_to)

    try:
        if extension in {".json", ".geojson"}:
            document = json.loads(content)
            if document.get("type") == "FeatureCollection":
                geometries = [
                    feature["geometry"]
                    for feature in document.get("features", [])
                    if feature.get("geometry")
                ]
                if not geometries:
                    raise ValueError("GeoJSON FeatureCollection contains no geometries")
                source_crs = (document.get("crs") or {}).get("properties", {}).get("name", "EPSG:4326")
                source_type = "official_import"
                union = unary_union([shape(item) for item in geometries])
                attributes = {"feature_count": len(geometries)}
                geojson_geometry = mapping(union)
            elif document.get("type") == "Feature" and document.get("geometry"):
                geojson_geometry = document["geometry"]
                source_crs = (document.get("crs") or {}).get("properties", {}).get("name", "EPSG:4326")
                source_type = "official_import"
                attributes = document.get("properties") or {}
            elif document.get("type") in {"Polygon", "MultiPolygon"}:
                geojson_geometry = document
                source_crs = "EPSG:4326"
                source_type = "official_import"
                attributes = {}
            else:
                raise ValueError("Expected a GeoJSON Feature, FeatureCollection, Polygon, or MultiPolygon")
        else:
            with tempfile.NamedTemporaryFile(suffix=extension) as temp_file:
                temp_file.write(content)
                temp_file.flush()
                frame = gpd.read_file(temp_file.name, layer=layer)
            if frame.empty or frame.crs is None:
                raise ValueError("Vector file must contain features and declare a CRS")
            union = frame.geometry.union_all()
            geojson_geometry = mapping(union)
            source_crs = frame.crs.to_string()
            source_type = "official_import"
            attributes = {"feature_count": len(frame), "layer": layer}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not read boundary file: {exc}") from exc

    boundary = _insert_boundary(
        db=db,
        site_id=site_id,
        geometry=geojson_geometry,
        source_crs=source_crs,
        source_type=source_type,
        valid_from=valid_from,
        valid_to=valid_to,
        source_reference=source_reference,
        attributes=attributes,
    )
    return _boundary_out(boundary)
