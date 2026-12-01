import uuid
from datetime import datetime

from geoalchemy2 import Geometry
from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class State(Base):
    __tablename__ = "states"
    __table_args__ = (
        UniqueConstraint("name", name="uq_states_name"),
        Index("ix_states_geom", "geom", postgresql_using="gist"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    official_code: Mapped[str | None] = mapped_column(String(20), unique=True)
    source_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unverified")
    source_reference: Mapped[str | None] = mapped_column(String(500))
    geom: Mapped[object | None] = mapped_column(
        Geometry("MULTIPOLYGON", srid=4326, spatial_index=False)
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    districts: Mapped[list["District"]] = relationship(back_populates="state")


class District(Base):
    __tablename__ = "districts"
    __table_args__ = (
        UniqueConstraint("state_id", "name", name="uq_district_state_name"),
        Index("ix_districts_geom", "geom", postgresql_using="gist"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    state_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("states.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    official_code: Mapped[str | None] = mapped_column(String(30))
    source_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unverified")
    source_reference: Mapped[str | None] = mapped_column(String(500))
    geom: Mapped[object | None] = mapped_column(
        Geometry("MULTIPOLYGON", srid=4326, spatial_index=False)
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    state: Mapped[State] = relationship(back_populates="districts")


class MiningSite(Base):
    __tablename__ = "mining_sites"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    commodity: Mapped[str | None] = mapped_column(String(120))
    mine_type: Mapped[str] = mapped_column(String(40), nullable=False, default="open_pit")
    state_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("states.id"))
    district_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("districts.id"))
    record_status: Mapped[str] = mapped_column(String(32), nullable=False, default="operator_entered")
    source_reference: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    state: Mapped[State | None] = relationship()
    district: Mapped[District | None] = relationship()
