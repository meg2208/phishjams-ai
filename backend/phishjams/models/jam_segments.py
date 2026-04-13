"""Jam segment model — sub-ranges within a performance."""

import uuid

from sqlalchemy import ForeignKey, Integer, SmallInteger, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from phishjams.models.base import Base, ProvenanceMixin


class JamSegment(Base, ProvenanceMixin):
    """Sub-ranges within a performance. Text-derived in Phase 1, audio-derived in Phase 3."""

    __tablename__ = "jam_segments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    performance_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("performances.id"), nullable=False
    )
    label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    order_index: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
