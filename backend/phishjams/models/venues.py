"""Venue model."""

import uuid

from sqlalchemy import Float, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from phishjams.models.base import Base, ProvenanceMixin


class Venue(Base, ProvenanceMixin):
    """Concert venues."""

    __tablename__ = "venues"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    city: Mapped[str | None] = mapped_column(String(255), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str] = mapped_column(String(100), nullable=False, server_default="USA")
    slug: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)


Index("idx_venues_source", Venue.source_system, Venue.source_entity_id)
