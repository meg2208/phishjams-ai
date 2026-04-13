"""Retrieval document model — derived documents optimized for embedding and search."""

import uuid
from datetime import date

from sqlalchemy import (
    Boolean,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from phishjams.models.base import Base, ProvenanceMixin


class RetrievalDocument(Base, ProvenanceMixin):
    """Generated documents optimized for embedding and retrieval.

    These are derived views over the canonical tables and can be regenerated at any time.
    """

    __tablename__ = "retrieval_documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    doc_type: Mapped[str] = mapped_column(
        String(50), nullable=False, doc="show_summary, performance, jam_segment, review_excerpt"
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Foreign keys to source entities
    show_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shows.id"), nullable=True
    )
    performance_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("performances.id"), nullable=True
    )
    song_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("songs.id"), nullable=True
    )

    # Denormalized fields for fast filtering (avoids joins during search)
    show_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    year: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    era: Mapped[str | None] = mapped_column(String(10), nullable=True)
    tour_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    venue_name: Mapped[str | None] = mapped_column(String(500), nullable=True)
    song_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    set_number: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    position_in_set: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    is_jamchart: Mapped[bool] = mapped_column(Boolean, default=False)
    duration: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    festival_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tags: Mapped[list[str] | None] = mapped_column(ARRAY(Text), nullable=True)
    has_recording: Mapped[bool] = mapped_column(Boolean, default=False)

    # tsvector for full-text search — populated by trigger
    # Note: tsvector column is created in the Alembic migration with a trigger,
    # not as a mapped column, because SQLAlchemy doesn't natively support tsvector well.


Index("idx_rdocs_type", RetrievalDocument.doc_type)
Index("idx_rdocs_show_date", RetrievalDocument.show_date)
Index("idx_rdocs_year", RetrievalDocument.year)
Index("idx_rdocs_era", RetrievalDocument.era)
Index("idx_rdocs_song", RetrievalDocument.song_name)
Index(
    "idx_rdocs_jamchart",
    RetrievalDocument.is_jamchart,
    postgresql_where=RetrievalDocument.is_jamchart.is_(True),
)
Index("idx_rdocs_rating", RetrievalDocument.rating.desc().nulls_last())
Index("idx_rdocs_tags", RetrievalDocument.tags, postgresql_using="gin")
