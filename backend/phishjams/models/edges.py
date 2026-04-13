"""Edges model — relationships between entities (segues, teases, guests, etc.).

Design note: This table uses polymorphic associations (from_entity_type + from_entity_id)
rather than typed foreign keys. We lose database-level referential integrity but gain a
single, flexible table for all relationship types. Validation rules catch orphaned edges.
"""

import uuid

from sqlalchemy import Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from phishjams.models.base import Base, ProvenanceMixin


class Edge(Base, ProvenanceMixin):
    """Relationships between entities: segues, teases, guest appearances, etc."""

    __tablename__ = "edges"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    edge_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        doc="segue_to, teases, guest_on, jamchart_entry_for, follows, contains",
    )
    from_entity_type: Mapped[str] = mapped_column(
        String(50), nullable=False, doc="performance, show, song, jam_segment"
    )
    from_entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    to_entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    to_entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    label: Mapped[str | None] = mapped_column(
        String(255), nullable=True, doc="Guest name, tease description, etc."
    )


Index("idx_edges_from", Edge.from_entity_type, Edge.from_entity_id)
Index("idx_edges_to", Edge.to_entity_type, Edge.to_entity_id)
Index("idx_edges_type", Edge.edge_type)
