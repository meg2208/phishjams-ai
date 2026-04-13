"""SQLAlchemy base, mixins, and shared utilities."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""

    pass


class TimestampMixin:
    """Mixin that adds created_at and updated_at columns."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class ProvenanceMixin(TimestampMixin):
    """Mixin that adds provenance tracking columns to source-derived tables.

    Every table that stores data from external sources must include these columns
    so we can trace any piece of data back to its origin.
    """

    source_system: Mapped[str] = mapped_column(
        String(50), nullable=False, doc="Origin: phishnet, phishin, derived"
    )
    source_url: Mapped[str | None] = mapped_column(
        Text, nullable=True, doc="Full API URL used to fetch this record"
    )
    source_entity_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True, doc="ID of the entity in the source system"
    )
    content_hash: Mapped[str] = mapped_column(
        String(64), nullable=False, doc="SHA-256 of normalized payload for upsert"
    )
    extracted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    rights_class: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        server_default="api_authorized",
        doc="api_authorized, public_domain, restricted",
    )
    confidence: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="1.0", doc="1.0 = direct API data, lower = inferred"
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, doc="FK to parent record if child entity"
    )
