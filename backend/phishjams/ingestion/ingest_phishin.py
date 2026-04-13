"""Phish.in data ingestion — recordings, track data, and tags."""

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from phishjams.ingestion.checkpoint import CheckpointManager
from phishjams.ingestion.clients.phishin import PhishInClient
from phishjams.ingestion.utils import compute_content_hash
from phishjams.models.performances import Performance
from phishjams.models.recordings import Recording
from phishjams.models.shows import Show
from phishjams.models.songs import Song
from phishjams.models.tags import PerformanceTag, Tag

logger = logging.getLogger(__name__)


async def ingest_tags(db: AsyncSession, client: PhishInClient, force: bool = False) -> int:
    """Ingest the Tagin' Project tag vocabulary."""
    ckpt = CheckpointManager(db, "phishin", "tags")
    if await ckpt.should_skip(force):
        return 0

    await ckpt.start()
    tags = await client.get_tags()
    count = 0

    for t in tags:
        name = t.get("name", "")
        if not name:
            continue

        data = {
            "name": name,
            "slug": name.lower().replace(" ", "-"),
            "description": t.get("description", ""),
            "group_name": t.get("group", t.get("group_name")),
            "source_entity_id": name,
        }
        content_hash = compute_content_hash(data)

        existing = await db.execute(select(Tag).where(Tag.name == name))
        tag = existing.scalar_one_or_none()

        if tag is None:
            tag = Tag(**data, source_system="phishin", content_hash=content_hash)
            db.add(tag)
            count += 1

    await db.commit()
    await ckpt.complete(count)
    logger.info("Tags: %d created out of %d total", count, len(tags))
    return count


async def ingest_recordings_and_tracks(
    db: AsyncSession, client: PhishInClient, force: bool = False
) -> int:
    """Ingest recordings, track durations, Phish.in URLs, and performance tags."""
    ckpt = CheckpointManager(db, "phishin", "recordings")
    if await ckpt.should_skip(force):
        return 0

    await ckpt.start()

    # Build show lookup by date
    show_result = await db.execute(select(Show))
    show_by_date: dict[str, Show] = {}
    for show in show_result.scalars().all():
        show_by_date[show.show_date.isoformat()] = show

    # Build tag lookup
    tag_result = await db.execute(select(Tag))
    tag_by_name = {t.name: t for t in tag_result.scalars().all()}

    recording_count = 0
    track_count = 0
    unmatched = 0

    # Process each show date we have in our database
    show_dates = sorted(show_by_date.keys())
    total = len(show_dates)

    for i, show_date in enumerate(show_dates):
        show = show_by_date[show_date]
        phishin_show = await client.get_show(show_date)

        if phishin_show is None:
            continue

        # Create recording record
        data = {
            "phishin_id": phishin_show.get("id"),
            "duration_seconds": (phishin_show.get("duration") or 0) // 1000,
            "phishin_url": f"https://phish.in/{show_date}",
            "source_entity_id": str(phishin_show.get("id", "")),
        }
        content_hash = compute_content_hash(data)

        existing_rec = await db.execute(
            select(Recording).where(
                Recording.source_system == "phishin",
                Recording.source_entity_id == str(phishin_show.get("id", "")),
            )
        )
        recording = existing_rec.scalar_one_or_none()

        if recording is None:
            tracks = phishin_show.get("tracks", [])
            recording = Recording(
                show_id=show.id,
                **data,
                num_tracks=len(tracks),
                is_default=True,
                source_system="phishin",
                content_hash=content_hash,
            )
            db.add(recording)
            recording_count += 1

        # Match tracks to performances and enrich
        tracks = phishin_show.get("tracks", [])
        # Build performance lookup for this show
        perf_result = await db.execute(
            select(Performance)
            .join(Song)
            .where(Performance.show_id == show.id)
            .order_by(Performance.set_number, Performance.position_in_set)
        )
        perfs = list(perf_result.scalars().all())

        # Simple positional matching: tracks and performances are in the same order
        for track, perf in zip(tracks, perfs, strict=False):
            # Update duration (ms → sec)
            duration_ms = track.get("duration", 0)
            if duration_ms:
                perf.duration = duration_ms // 1000

            # Set Phish.in track URL
            track_slug = track.get("slug", "")
            if track_slug:
                perf.phishin_track_url = f"https://phish.in/{show_date}/{track_slug}"

            track_count += 1

            # Ingest per-track tags
            for tag_data in track.get("tags", []):
                tag_name = tag_data.get("name", "")
                tag = tag_by_name.get(tag_name)
                if tag is None:
                    continue

                existing_pt = await db.execute(
                    select(PerformanceTag).where(
                        PerformanceTag.performance_id == perf.id,
                        PerformanceTag.tag_id == tag.id,
                    )
                )
                if existing_pt.scalar_one_or_none() is None:
                    pt = PerformanceTag(
                        performance_id=perf.id,
                        tag_id=tag.id,
                        source_system="phishin",
                        content_hash=compute_content_hash(
                            {
                                "perf": str(perf.id),
                                "tag": str(tag.id),
                            }
                        ),
                    )
                    db.add(pt)

        await db.commit()

        if (i + 1) % 100 == 0:
            logger.info(
                "Phish.in: %d/%d shows (%d recordings, %d tracks enriched)",
                i + 1,
                total,
                recording_count,
                track_count,
            )
            await ckpt.update_progress(
                cursor=show_date, records_processed=recording_count, total=total
            )

    await ckpt.complete(recording_count)
    logger.info(
        "Phish.in complete: %d recordings, %d tracks enriched, %d unmatched",
        recording_count,
        track_count,
        unmatched,
    )
    return recording_count
