"""Nickname lookup — maps famous performance nicknames to specific performances."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from phishjams.models.base import Base


class NicknameLookup(Base):
    """Maps community nicknames to a search target.

    A nickname resolves to exactly one of:
      - performance_id: a specific performance (e.g., "Tahoe Tweezer" → that take)
      - show_id: a specific show (e.g., "Big Cypress" → 1999-12-31)
      - tag: a category fan-out (e.g., "Tweezerfest" → tags filter that
        matches every show tagged with the same label)

    A DB CHECK constraint enforces that at least one target is set.
    """

    __tablename__ = "nickname_lookup"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nickname: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    performance_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("performances.id"), nullable=True
    )
    show_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shows.id"), nullable=True
    )
    tag: Mapped[str | None] = mapped_column(String(64), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
