import uuid
from datetime import date, datetime

from geoalchemy2 import Geometry
from sqlalchemy import Date, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.database.base import Base

json_type = JSON().with_variant(JSONB, "postgresql")


class SatelliteObservation(Base):
    __tablename__ = "satellite_observations"
    __table_args__ = (
        Index("ix_satellite_observations_acquired_at", "acquired_at"),
        Index("ix_satellite_observations_footprint", "footprint", postgresql_using="gist"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    sensor: Mapped[str] = mapped_column(String(30), nullable=False)
    platform: Mapped[str | None] = mapped_column(String(40))
    product_id: Mapped[str] = mapped_column(String(240), unique=True, nullable=False)
    acquired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    footprint: Mapped[object | None] = mapped_column(
        Geometry("MULTIPOLYGON", srid=4326, spatial_index=False)
    )
    cloud_coverage_percent: Mapped[float | None] = mapped_column()
    quality_metadata: Mapped[dict] = mapped_column(json_type, nullable=False, default=dict)
    source_collection: Mapped[str | None] = mapped_column(String(240))
    availability_status: Mapped[str] = mapped_column(String(32), nullable=False, default="catalogued")


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("mining_sites.id"), nullable=False)
    task_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="submitted")
    sensor: Mapped[str | None] = mapped_column(String(50))
    period_start: Mapped[date | None] = mapped_column(Date)
    period_end: Mapped[date | None] = mapped_column(Date)
    parameters: Mapped[dict] = mapped_column(json_type, nullable=False, default=dict)
    code_version: Mapped[str | None] = mapped_column(String(100))
    input_snapshot: Mapped[dict] = mapped_column(json_type, nullable=False, default=dict)
    output_locations: Mapped[list] = mapped_column(json_type, nullable=False, default=list)
    error_code: Mapped[str | None] = mapped_column(String(80))
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DisturbanceCandidate(Base):
    __tablename__ = "disturbance_candidates"
    __table_args__ = (Index("ix_disturbance_candidates_geom", "geom", postgresql_using="gist"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("mining_sites.id"), nullable=False)
    job_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("processing_jobs.id"))
    geom: Mapped[object] = mapped_column(
        Geometry("MULTIPOLYGON", srid=4326, spatial_index=False), nullable=False
    )
    observed_from: Mapped[date | None] = mapped_column(Date)
    observed_to: Mapped[date | None] = mapped_column(Date)
    sensor: Mapped[str] = mapped_column(String(50), nullable=False)
    candidate_class: Mapped[str] = mapped_column(String(80), nullable=False, default="disturbance_candidate")
    confidence_score: Mapped[float | None] = mapped_column()
    quality_flags: Mapped[dict] = mapped_column(json_type, nullable=False, default=dict)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unverified_candidate")
    raster_uri: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ValidationRecord(Base):
    __tablename__ = "validation_records"
    __table_args__ = (Index("ix_validation_records_geom", "sample_geom", postgresql_using="gist"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("mining_sites.id"), nullable=False)
    sample_geom: Mapped[object | None] = mapped_column(
        Geometry("GEOMETRY", srid=4326, spatial_index=False)
    )
    reference_label: Mapped[str | None] = mapped_column(String(80))
    reference_date: Mapped[date | None] = mapped_column(Date)
    reference_source: Mapped[str | None] = mapped_column(String(500))
    split: Mapped[str | None] = mapped_column(String(40))
    interpreter: Mapped[str | None] = mapped_column(String(120))
    confidence: Mapped[str | None] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("processing_jobs.id"))
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    artifact_uri: Mapped[str | None] = mapped_column(String(1000))
    checksum: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="requested")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
