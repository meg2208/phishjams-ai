"""Notes model — show notes, song notes, editorial notes."""

import uuid

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from phishjams.models.base import Base, ProvenanceMixin


class Note(Base, ProvenanceMixin):
    """Show notes, song notes, and editorial notes."""

    __tablename__ = "notes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    note_type: Mapped[str] = mapped_column(
        String(50), nullable=False, doc="show_note, song_note, editorial"
    )
    show_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shows.id"), nullable=True
    )
    performance_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("performances.id"), nullable=True
    )
    song_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("songs.id"), nullable=True
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    author: Mapped[str | None] = mapped_column(String(255), nullable=True)


Index("idx_notes_show", Note.show_id)
Index("idx_notes_performance", Note.performance_id)
Index("idx_notes_type", Note.note_type)
