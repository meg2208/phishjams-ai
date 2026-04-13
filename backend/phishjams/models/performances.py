"""Performance model — one row per song played in a show."""

import uuid

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from phishjams.models.base import Base, ProvenanceMixin


class Performance(Base, ProvenanceMixin):
    """One row per song played in a show. The core relational join point."""

    __tablename__ = "performances"
    __table_args__ = (
        UniqueConstraint("show_id", "set_number", "position_in_set", name="uq_perf_show_set_pos"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    show_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shows.id"), nullable=False
    )
    song_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("songs.id"), nullable=False
    )
    set_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    set_label: Mapped[str | None] = mapped_column(
        String(50), nullable=True, doc="Non-standard sets: Midnight Set, Drive-In Set, etc."
    )
    position_in_set: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    duration: Mapped[int | None] = mapped_column(
        Integer, nullable=True, doc="Duration in seconds from Phish.in"
    )
    transition_in: Mapped[str | None] = mapped_column(
        String(10), nullable=True, doc="Phish.net notation: , (stop) > (segue) -> (transition)"
    )
    transition_out: Mapped[str | None] = mapped_column(
        String(10), nullable=True, doc="Same notation as transition_in"
    )
    phishin_track_url: Mapped[str | None] = mapped_column(
        Text, nullable=True, doc="Direct URL to this track on Phish.in"
    )
    is_jamchart: Mapped[bool] = mapped_column(Boolean, default=False)
    jamchart_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    footnote: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_debut: Mapped[bool] = mapped_column(Boolean, default=False)
    gap: Mapped[int | None] = mapped_column(
        Integer, nullable=True, doc="Shows since song was last played"
    )

    # Relationships
    show: Mapped["Show"] = relationship(back_populates="performances")  # type: ignore[name-defined]  # noqa: F821
    song: Mapped["Song"] = relationship()  # type: ignore[name-defined]  # noqa: F821
    tags: Mapped[list["PerformanceTag"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="performance", cascade="all, delete"
    )


Index("idx_performances_show", Performance.show_id)
Index("idx_performances_song", Performance.song_id)
Index(
    "idx_performances_jamchart",
    Performance.is_jamchart,
    postgresql_where=Performance.is_jamchart.is_(True),
)
Index(
    "idx_performances_show_set_pos",
    Performance.show_id,
    Performance.set_number,
    Performance.position_in_set,
)
Index("idx_performances_source", Performance.source_system, Performance.source_entity_id)
