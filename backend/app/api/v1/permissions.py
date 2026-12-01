import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import database_session
from app.models.geography import MiningSite
from app.models.permissions import BoundaryVersion, PermissionRecord
from app.schemas.common import PermissionCreate, PermissionOut

router = APIRouter(prefix="/permissions", tags=["permissions"])


@router.get("", response_model=list[PermissionOut])
def list_permissions(
    site_id: uuid.UUID | None = None,
    db: Session = Depends(database_session),
):
    query = select(PermissionRecord).order_by(PermissionRecord.recorded_at.desc())
    if site_id:
        query = query.where(PermissionRecord.site_id == site_id)
    return list(db.scalars(query))


@router.post("", response_model=PermissionOut, status_code=201)
def create_permission(payload: PermissionCreate, db: Session = Depends(database_session)):
    if payload.valid_to and payload.valid_to < payload.valid_from:
        raise HTTPException(status_code=422, detail="Permission expiry date precedes its start date")
    if db.get(MiningSite, payload.site_id) is None:
        raise HTTPException(status_code=404, detail="Mining site was not found")
    if payload.boundary_version_id:
        boundary = db.get(BoundaryVersion, payload.boundary_version_id)
        if boundary is None:
            raise HTTPException(status_code=404, detail="Boundary version was not found")
        if boundary.site_id != payload.site_id:
            raise HTTPException(status_code=422, detail="Boundary version belongs to a different site")
    if payload.verification_status not in {"unverified", "source_checked", "official_verified"}:
        raise HTTPException(status_code=422, detail="Unsupported permission verification status")
    permission = PermissionRecord(
        **payload.model_dump(),
        version_number=1,
    )
    db.add(permission)
    db.commit()
    db.refresh(permission)
    return permission


@router.post("/{permission_id}/versions", response_model=PermissionOut, status_code=201)
def create_permission_version(
    permission_id: uuid.UUID,
    payload: PermissionCreate,
    db: Session = Depends(database_session),
):
    previous = db.get(PermissionRecord, permission_id)
    if previous is None:
        raise HTTPException(status_code=404, detail="Permission record was not found")
    if payload.site_id != previous.site_id:
        raise HTTPException(status_code=422, detail="A permission version must remain linked to the same site")
    if payload.valid_to and payload.valid_to < payload.valid_from:
        raise HTTPException(status_code=422, detail="Permission expiry date precedes its start date")
    if payload.boundary_version_id:
        boundary = db.get(BoundaryVersion, payload.boundary_version_id)
        if boundary is None or boundary.site_id != previous.site_id:
            raise HTTPException(status_code=422, detail="Boundary version is missing or belongs to another site")
    permission = PermissionRecord(
        **payload.model_dump(),
        supersedes_id=previous.id,
        version_number=previous.version_number + 1,
    )
    db.add(permission)
    db.commit()
    db.refresh(permission)
    return permission
