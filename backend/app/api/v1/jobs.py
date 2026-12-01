import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import database_session
from app.models.monitoring import ProcessingJob

router = APIRouter(prefix="/jobs", tags=["processing jobs"])


@router.get("")
def list_jobs(limit: int = 100, db: Session = Depends(database_session)):
    limit = min(max(limit, 1), 500)
    jobs = db.scalars(select(ProcessingJob).order_by(ProcessingJob.created_at.desc()).limit(limit))
    return [
        {
            "id": str(job.id),
            "site_id": str(job.site_id),
            "task_type": job.task_type,
            "status": job.status,
            "sensor": job.sensor,
            "period_start": job.period_start,
            "period_end": job.period_end,
            "error_code": job.error_code,
        }
        for job in jobs
    ]


@router.get("/{job_id}")
def get_job(job_id: uuid.UUID, db: Session = Depends(database_session)):
    job = db.get(ProcessingJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Processing job was not found")
    return {
        "id": str(job.id),
        "site_id": str(job.site_id),
        "task_type": job.task_type,
        "status": job.status,
        "sensor": job.sensor,
        "period_start": job.period_start,
        "period_end": job.period_end,
        "parameters": job.parameters,
        "error_code": job.error_code,
        "error_message": job.error_message,
    }


@router.post("", status_code=503)
def submit_job():
    raise HTTPException(
        status_code=503,
        detail="Processing workers are not configured; no satellite job was queued.",
    )
