import uuid
from datetime import date, datetime

from geoalchemy2 import Geometry
from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.database.base import Base

json_type = JSON().with_variant(JSONB, "postgresql")


class BoundaryVersion(Base):
    __tablename__ = "boundary_versions"
    __table_args__ = (Index("ix_boundary_versions_geom", "geom", postgresql_using="gist"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("mining_sites.id"), nullable=False)
    geom: Mapped[object] = mapped_column(
        Geometry("MULTIPOLYGON", srid=4326, spatial_index=False), nullable=False
    )
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(40), nullable=False, default="unverified")
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    source_crs: Mapped[str] = mapped_column(String(80), nullable=False)
    area_m2: Mapped[float] = mapped_column(nullable=False)
    positional_uncertainty_m: Mapped[float | None] = mapped_column()
    source_reference: Mapped[str | None] = mapped_column(String(500))
    source_document_uri: Mapped[str | None] = mapped_column(String(1000))
    attributes: Mapped[dict] = mapped_column(json_type, nullable=False, default=dict)

    site: Mapped["MiningSite"] = relationship()


class PermissionRecord(Base):
    __tablename__ = "permission_records"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("mining_sites.id"), nullable=False)
    instrument_type: Mapped[str] = mapped_column(String(100), nullable=False)
    issuing_authority: Mapped[str | None] = mapped_column(String(240))
    instrument_reference: Mapped[str | None] = mapped_column(String(240))
    boundary_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("boundary_versions.id")
    )
    revision_reference: Mapped[str | None] = mapped_column(String(240))
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[date | None] = mapped_column(Date)
    parameters: Mapped[dict] = mapped_column(json_type, nullable=False, default=dict)
    verification_status: Mapped[str] = mapped_column(String(40), nullable=False, default="unverified")
    source_reference: Mapped[str | None] = mapped_column(String(500))
    source_document_uri: Mapped[str | None] = mapped_column(String(1000))
    source_document_sha256: Mapped[str | None] = mapped_column(String(64))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("permission_records.id"))
    change_reason: Mapped[str | None] = mapped_column(Text)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    site: Mapped["MiningSite"] = relationship()
    boundary_version: Mapped[BoundaryVersion | None] = relationship()
    supersedes: Mapped["PermissionRecord | None"] = relationship(remote_side="PermissionRecord.id")
