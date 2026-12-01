import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import database_session
from app.models.geography import District, MiningSite, State
from app.schemas.common import SiteCreate, SiteOut

router = APIRouter(prefix="/sites", tags=["mining sites"])


@router.get("", response_model=list[SiteOut])
def list_sites(
    state_id: uuid.UUID | None = None,
    district_id: uuid.UUID | None = None,
    db: Session = Depends(database_session),
):
    query = select(MiningSite).order_by(MiningSite.name)
    if state_id:
        query = query.where(MiningSite.state_id == state_id)
    if district_id:
        query = query.where(MiningSite.district_id == district_id)
    return list(db.scalars(query))


@router.post("", response_model=SiteOut, status_code=201)
def create_site(payload: SiteCreate, db: Session = Depends(database_session)):
    if payload.district_id:
        district = db.get(District, payload.district_id)
        if district is None:
            raise HTTPException(status_code=404, detail="District was not found")
        if payload.state_id and district.state_id != payload.state_id:
            raise HTTPException(status_code=422, detail="District does not belong to the selected state")
        state_id = district.state_id
    else:
        state_id = payload.state_id
        if state_id and db.get(State, state_id) is None:
            raise HTTPException(status_code=404, detail="State was not found")

    site = MiningSite(
        name=payload.name.strip(),
        commodity=payload.commodity,
        state_id=state_id,
        district_id=payload.district_id,
        source_reference=payload.source_reference,
        record_status="operator_entered",
    )
    db.add(site)
    db.commit()
    db.refresh(site)
    return site


@router.get("/{site_id}", response_model=SiteOut)
def get_site(site_id: uuid.UUID, db: Session = Depends(database_session)):
    site = db.get(MiningSite, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Mining site was not found")
    return site
