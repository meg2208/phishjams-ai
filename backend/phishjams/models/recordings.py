"""Recording model — metadata from Phish.in."""

import uuid

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from phishjams.models.base import Base, ProvenanceMixin


class Recording(Base, ProvenanceMixin):
    """Recording metadata from Phish.in."""

    __tablename__ = "recordings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    show_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shows.id"), nullable=False
    )
    phishin_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_type: Mapped[str | None] = mapped_column(
        String(50), nullable=True, doc="audience, soundboard, matrix"
    )
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    num_tracks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    phishin_url: Mapped[str | None] = mapped_column(Text, nullable=True)


Index("idx_recordings_show", Recording.show_id)
Index("idx_recordings_source", Recording.source_system, Recording.source_entity_id)
