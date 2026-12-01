import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class StateOut(ORMModel):
    id: uuid.UUID
    name: str
    official_code: str | None
    source_status: str


class DistrictOut(ORMModel):
    id: uuid.UUID
    state_id: uuid.UUID
    name: str
    official_code: str | None
    source_status: str


class SiteCreate(BaseModel):
    name: str = Field(min_length=1, max_length=240)
    commodity: str | None = Field(default=None, max_length=120)
    state_id: uuid.UUID | None = None
    district_id: uuid.UUID | None = None
    source_reference: str | None = Field(default=None, max_length=500)


class SiteOut(ORMModel):
    id: uuid.UUID
    name: str
    commodity: str | None
    mine_type: str
    state_id: uuid.UUID | None
    district_id: uuid.UUID | None
    record_status: str
    source_reference: str | None
    created_at: datetime


class PermissionCreate(BaseModel):
    site_id: uuid.UUID
    boundary_version_id: uuid.UUID | None = None
    instrument_type: str = Field(min_length=1, max_length=100)
    issuing_authority: str | None = Field(default=None, max_length=240)
    instrument_reference: str | None = Field(default=None, max_length=240)
    revision_reference: str | None = Field(default=None, max_length=240)
    valid_from: date
    valid_to: date | None = None
    parameters: dict = Field(default_factory=dict)
    source_reference: str | None = Field(default=None, max_length=500)
    source_document_uri: str | None = Field(default=None, max_length=1000)
    verification_status: Literal["unverified"] = "unverified"


class BoundaryCreate(BaseModel):
    site_id: uuid.UUID
    geometry: dict
    source_crs: str = "EPSG:4326"
    valid_from: date | None = None
    valid_to: date | None = None
    source_reference: str | None = Field(default=None, max_length=500)
    attributes: dict = Field(default_factory=dict)


class PermissionOut(ORMModel):
    id: uuid.UUID
    site_id: uuid.UUID
    boundary_version_id: uuid.UUID | None
    instrument_type: str
    issuing_authority: str | None
    instrument_reference: str | None
    revision_reference: str | None
    valid_from: date
    valid_to: date | None
    parameters: dict
    verification_status: str
    source_reference: str | None
    source_document_uri: str | None
    version_number: int


class BoundaryOut(BaseModel):
    id: uuid.UUID
    site_id: uuid.UUID
    geometry: dict
    source_type: str
    verification_status: str
    valid_from: date | None
    valid_to: date | None
    source_crs: str
    area_m2: float
    source_reference: str | None
