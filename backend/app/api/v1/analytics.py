import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from app.api.dependencies import database_session
from app.models.geography import District, MiningSite, State
from app.models.monitoring import DisturbanceCandidate, ProcessingJob, SatelliteObservation

router = APIRouter(tags=["analytics"])


@router.get("/overview")
def overview(db: Session = Depends(database_session)):
    return {
        "states_with_records": db.scalar(select(func.count()).select_from(State)),
        "districts_with_records": db.scalar(select(func.count()).select_from(District)),
        "registered_sites": db.scalar(select(func.count()).select_from(MiningSite)),
        "catalogued_observations": db.scalar(select(func.count()).select_from(SatelliteObservation)),
        "disturbance_candidates": db.scalar(select(func.count()).select_from(DisturbanceCandidate)),
        "processing_jobs": db.scalar(select(func.count()).select_from(ProcessingJob)),
        "data_status": "empty" if db.scalar(select(func.count()).select_from(MiningSite)) == 0 else "records_available",
        "statistics_are": "database_counts_at_request_time",
    }


@router.get("/analytics/summary")
def summary(db: Session = Depends(database_session)):
    candidate_count = db.scalar(select(func.count()).select_from(DisturbanceCandidate))
    return {
        "status": "no_monitoring_results" if candidate_count == 0 else "results_available",
        "candidate_count": candidate_count,
        "annual_metrics": [],
        "validation_metrics": [],
    }


@router.get("/analytics/annual")
def annual_candidate_counts(
    site_id: uuid.UUID | None = None,
    db: Session = Depends(database_session),
):
    year = cast(func.extract("year", DisturbanceCandidate.observed_from), Integer).label("year")
    query = (
        select(year, func.count(DisturbanceCandidate.id).label("candidate_count"))
        .where(DisturbanceCandidate.observed_from.is_not(None))
        .group_by(year)
        .order_by(year)
    )
    if site_id:
        query = query.where(DisturbanceCandidate.site_id == site_id)
    return [
        {"year": row.year, "candidate_count": row.candidate_count}
        for row in db.execute(query)
    ]
