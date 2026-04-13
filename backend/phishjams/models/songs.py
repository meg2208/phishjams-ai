"""Song and song alias models."""

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from phishjams.models.base import Base, ProvenanceMixin


class Song(Base, ProvenanceMixin):
    """Primary catalog of Phish songs."""

    __tablename__ = "songs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    debut_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_played_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    times_played: Mapped[int] = mapped_column(default=0)
    original_artist: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_cover: Mapped[bool] = mapped_column(Boolean, default=False)
    lyrics: Mapped[str | None] = mapped_column(Text, nullable=True)
    history: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    aliases: Mapped[list["SongAlias"]] = relationship(back_populates="song", cascade="all, delete")


class SongAlias(Base):
    """Maps abbreviations, nicknames, and alternate names to canonical songs."""

    __tablename__ = "song_aliases"
    __table_args__ = (UniqueConstraint("alias", name="uq_song_aliases_alias"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    song_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("songs.id"), nullable=False
    )
    alias: Mapped[str] = mapped_column(String(255), nullable=False)
    alias_type: Mapped[str] = mapped_column(
        String(50), nullable=False, doc="abbreviation, nickname, alternate_title, misspelling"
    )
    created_at: Mapped[datetime] = mapped_column(
        default=datetime.now,
    )

    # Relationships
    song: Mapped["Song"] = relationship(back_populates="aliases")


# Indexes
Index("idx_song_aliases_alias", SongAlias.alias)
Index("idx_songs_source", Song.source_system, Song.source_entity_id)
