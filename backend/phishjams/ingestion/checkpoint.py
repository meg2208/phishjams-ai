"""Checkpoint manager for resumable ingestion."""

import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from phishjams.models.ingestion_checkpoints import IngestionCheckpoint

logger = logging.getLogger(__name__)


class CheckpointManager:
    """Manages ingestion checkpoints for resume support."""

    def __init__(self, db: AsyncSession, source_system: str, entity_type: str) -> None:
        self.db = db
        self.source_system = source_system
        self.entity_type = entity_type

    async def get_or_create(self) -> IngestionCheckpoint:
        """Get existing checkpoint or create a new one."""
        result = await self.db.execute(
            select(IngestionCheckpoint).where(
                IngestionCheckpoint.source_system == self.source_system,
                IngestionCheckpoint.entity_type == self.entity_type,
            )
        )
        checkpoint = result.scalar_one_or_none()

        if checkpoint is None:
            checkpoint = IngestionCheckpoint(
                source_system=self.source_system,
                entity_type=self.entity_type,
                status="pending",
            )
            self.db.add(checkpoint)
            await self.db.flush()

        return checkpoint

    async def should_skip(self, force: bool = False) -> bool:
        """Check if this step should be skipped (already completed)."""
        checkpoint = await self.get_or_create()
        if force:
            return False
        if checkpoint.status == "completed":
            logger.info(
                "Skipping %s/%s — already completed at %s",
                self.source_system,
                self.entity_type,
                checkpoint.completed_at,
            )
            return True
        return False

    async def start(self) -> str | None:
        """Mark checkpoint as in_progress. Returns last_cursor for resume."""
        checkpoint = await self.get_or_create()
        checkpoint.status = "in_progress"
        checkpoint.started_at = datetime.now(UTC)
        await self.db.flush()
        logger.info(
            "Starting %s/%s (resume from cursor: %s)",
            self.source_system,
            self.entity_type,
            checkpoint.last_cursor,
        )
        return checkpoint.last_cursor

    async def update_progress(
        self, cursor: str | None = None, records_processed: int = 0, total: int | None = None
    ) -> None:
        """Update progress within a step."""
        checkpoint = await self.get_or_create()
        if cursor is not None:
            checkpoint.last_cursor = cursor
        checkpoint.records_processed = records_processed
        if total is not None:
            checkpoint.records_total = total
        await self.db.flush()

    async def complete(self, records_processed: int) -> None:
        """Mark step as completed."""
        checkpoint = await self.get_or_create()
        checkpoint.status = "completed"
        checkpoint.records_processed = records_processed
        checkpoint.completed_at = datetime.now(UTC)
        await self.db.commit()
        logger.info(
            "Completed %s/%s — %d records",
            self.source_system,
            self.entity_type,
            records_processed,
        )

    async def fail(self, error_message: str) -> None:
        """Mark step as failed."""
        checkpoint = await self.get_or_create()
        checkpoint.status = "failed"
        checkpoint.error_message = error_message
        await self.db.commit()
        logger.error(
            "Failed %s/%s: %s",
            self.source_system,
            self.entity_type,
            error_message,
        )
