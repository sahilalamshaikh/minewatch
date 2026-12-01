from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
import uuid

from app.api.dependencies import database_session
from app.models.geography import District, State
from app.schemas.common import DistrictOut, StateOut

router = APIRouter(prefix="/regions", tags=["regions"])


@router.get("/states", response_model=list[StateOut])
def list_states(db: Session = Depends(database_session)):
    return list(db.scalars(select(State).order_by(State.name)))


@router.get("/districts", response_model=list[DistrictOut])
def list_districts(state_id: uuid.UUID | None = None, db: Session = Depends(database_session)):
    query = select(District).order_by(District.name)
    if state_id:
        query = query.where(District.state_id == state_id)
    return list(db.scalars(query))
