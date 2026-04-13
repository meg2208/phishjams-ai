"""Tag and performance_tags models — Phish.in Tagin' Project."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from phishjams.models.base import Base, ProvenanceMixin


class Tag(Base, ProvenanceMixin):
    """Tags from the Phish.in Tagin' Project."""

    __tablename__ = "tags"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    group_name: Mapped[str | None] = mapped_column(String(100), nullable=True)


class PerformanceTag(Base):
    """Join table linking performances to tags."""

    __tablename__ = "performance_tags"
    __table_args__ = (UniqueConstraint("performance_id", "tag_id", name="uq_perf_tag"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    performance_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("performances.id"), nullable=False
    )
    tag_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tags.id"), nullable=False
    )
    source_system: Mapped[str] = mapped_column(String(50), nullable=False, default="phishin")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    performance: Mapped["Performance"] = relationship(back_populates="tags")  # type: ignore[name-defined]  # noqa: F821
    tag: Mapped["Tag"] = relationship()


Index("idx_performance_tags_perf", PerformanceTag.performance_id)
Index("idx_performance_tags_tag", PerformanceTag.tag_id)
