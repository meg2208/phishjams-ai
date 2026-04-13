"""Show model with era mapping."""

import uuid
from datetime import date

from sqlalchemy import Boolean, Date, Float, ForeignKey, Index, SmallInteger, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from phishjams.models.base import Base, ProvenanceMixin


def compute_era(show_date: date) -> str:
    """Derive era from show date based on community consensus.

    Era boundaries:
        1.0:    1983-12-02 to 2000-10-07 (The Original Run)
        hiatus: 2000-10-08 to 2002-12-31 (First Hiatus)
        2.0:    2003-01-01 to 2004-08-15 (Reunion)
        gap2:   2004-08-16 to 2009-03-05 (Second Hiatus)
        3.0:    2009-03-06 to 2020-03-06 (3.0)
        4.0:    2021-08-10 to present    (Post-COVID)
    """
    if show_date <= date(2000, 10, 7):
        return "1.0"
    if show_date <= date(2002, 12, 31):
        return "hiatus"
    if show_date <= date(2004, 8, 15):
        return "2.0"
    if show_date <= date(2009, 3, 5):
        return "gap2"
    if show_date <= date(2020, 3, 6):
        return "3.0"
    return "4.0"


class Show(Base, ProvenanceMixin):
    """One row per Phish show (a single date at a single venue)."""

    __tablename__ = "shows"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    show_date: Mapped[date] = mapped_column(Date, nullable=False)
    venue_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("venues.id"), nullable=True
    )
    tour_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tours.id"), nullable=True
    )
    year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    era: Mapped[str] = mapped_column(String(10), nullable=False)
    day_of_week: Mapped[str | None] = mapped_column(String(10), nullable=True)
    rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    num_ratings: Mapped[int] = mapped_column(default=0)
    is_festival: Mapped[bool] = mapped_column(Boolean, default=False)
    festival_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    show_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    setlist_raw: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    venue: Mapped["Venue"] = relationship()  # type: ignore[name-defined]  # noqa: F821
    tour: Mapped["Tour"] = relationship()  # type: ignore[name-defined]  # noqa: F821
    performances: Mapped[list["Performance"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="show", cascade="all, delete"
    )


Index("idx_shows_date", Show.show_date)
Index("idx_shows_year", Show.year)
Index("idx_shows_era", Show.era)
Index("idx_shows_venue", Show.venue_id)
Index("idx_shows_tour", Show.tour_id)
Index("idx_shows_rating", Show.rating.desc().nulls_last())
Index("idx_shows_festival", Show.festival_name)
Index("idx_shows_source", Show.source_system, Show.source_entity_id)
