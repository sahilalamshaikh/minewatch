import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import database_session
from app.models.monitoring import SatelliteObservation

router = APIRouter(prefix="/observations", tags=["satellite observations"])


@router.get("")
def list_observations(
    sensor: str | None = None,
    limit: int = 100,
    db: Session = Depends(database_session),
):
    limit = min(max(limit, 1), 500)
    query = select(SatelliteObservation).order_by(SatelliteObservation.acquired_at.desc()).limit(limit)
    if sensor:
        query = query.where(SatelliteObservation.sensor == sensor)
    rows = db.scalars(query)
    return [
        {
            "id": str(row.id),
            "sensor": row.sensor,
            "platform": row.platform,
            "product_id": row.product_id,
            "acquired_at": row.acquired_at,
            "cloud_coverage_percent": row.cloud_coverage_percent,
            "availability_status": row.availability_status,
        }
        for row in rows
    ]


@router.get("/availability/{site_id}")
def site_availability(site_id: uuid.UUID, db: Session = Depends(database_session)):
    count = db.scalar(select(func.count()).select_from(SatelliteObservation))
    return {
        "site_id": str(site_id),
        "status": "catalogue_empty" if count == 0 else "site_coverage_not_computed",
        "catalogued_observation_count": count,
        "valid_observation_count": None,
        "period": None,
        "note": "No site-specific availability query has been run.",
    }
