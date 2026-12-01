import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import database_session
from app.models.monitoring import DisturbanceCandidate

router = APIRouter(prefix="/monitoring", tags=["monitoring results"])


@router.get("/results")
def list_results(site_id: uuid.UUID | None = None, db: Session = Depends(database_session)):
    query = select(DisturbanceCandidate).order_by(DisturbanceCandidate.created_at.desc()).limit(500)
    if site_id:
        query = query.where(DisturbanceCandidate.site_id == site_id)
    candidates = db.scalars(query)
    return [
        {
            "id": str(row.id),
            "site_id": str(row.site_id),
            "job_id": str(row.job_id) if row.job_id else None,
            "observed_from": row.observed_from,
            "observed_to": row.observed_to,
            "sensor": row.sensor,
            "candidate_class": row.candidate_class,
            "confidence_score": row.confidence_score,
            "verification_status": row.verification_status,
        }
        for row in candidates
    ]
