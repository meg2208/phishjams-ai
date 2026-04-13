"""Phish.net data ingestion — venues, songs, shows, setlists, jamcharts, notes, reviews."""

import logging
import re
from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from phishjams.ingestion.checkpoint import CheckpointManager
from phishjams.ingestion.clients.phishnet import PhishNetClient
from phishjams.ingestion.utils import (
    compute_content_hash,
    map_set_number,
    map_transition,
    strip_html,
)
from phishjams.models.edges import Edge
from phishjams.models.performances import Performance
from phishjams.models.reviews import Review
from phishjams.models.shows import Show, compute_era
from phishjams.models.songs import Song
from phishjams.models.tours import Tour
from phishjams.models.venues import Venue

logger = logging.getLogger(__name__)


def _slugify(name: str) -> str:
    """Create a URL-safe slug from a name."""
    slug = name.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    return slug.strip("-")


async def ingest_venues(db: AsyncSession, client: PhishNetClient, force: bool = False) -> int:
    """Ingest all venues from Phish.net."""
    ckpt = CheckpointManager(db, "phishnet", "venues")
    if await ckpt.should_skip(force):
        return 0

    await ckpt.start()
    venues = await client.get_venues()
    count = 0

    for v in venues:
        data = {
            "name": v["venuename"],
            "city": v.get("city", ""),
            "state": v.get("state", ""),
            "country": v.get("country", "USA"),
            "slug": _slugify(f"{v['venuename']}-{v.get('city', '')}-{v['venueid']}"),
            "source_entity_id": str(v["venueid"]),
        }
        content_hash = compute_content_hash(data)

        existing = await db.execute(
            select(Venue).where(
                Venue.source_system == "phishnet",
                Venue.source_entity_id == str(v["venueid"]),
            )
        )
        venue = existing.scalar_one_or_none()

        if venue is None:
            venue = Venue(
                **data,
                source_system="phishnet",
                content_hash=content_hash,
            )
            db.add(venue)
            count += 1
        elif venue.content_hash != content_hash:
            for key, val in data.items():
                setattr(venue, key, val)
            venue.content_hash = content_hash
            count += 1

    await db.commit()
    await ckpt.complete(count)
    logger.info("Venues: %d created/updated out of %d total", count, len(venues))
    return count


async def ingest_songs(db: AsyncSession, client: PhishNetClient, force: bool = False) -> int:
    """Ingest all songs from Phish.net."""
    ckpt = CheckpointManager(db, "phishnet", "songs")
    if await ckpt.should_skip(force):
        return 0

    await ckpt.start()
    songs = await client.get_songs()
    count = 0

    for s in songs:
        is_cover = s.get("artist", "Phish") != "Phish"
        data = {
            "name": s["song"],
            "slug": s.get("slug", _slugify(s["song"])),
            "debut_date": date.fromisoformat(s["debut"]) if s.get("debut") else None,
            "last_played_date": (
                date.fromisoformat(s["last_played"]) if s.get("last_played") else None
            ),
            "times_played": s.get("times_played", 0),
            "original_artist": s.get("artist") if is_cover else None,
            "is_cover": is_cover,
            "source_entity_id": str(s["songid"]),
        }
        content_hash = compute_content_hash(data)

        existing = await db.execute(
            select(Song).where(
                Song.source_system == "phishnet",
                Song.source_entity_id == str(s["songid"]),
            )
        )
        song = existing.scalar_one_or_none()

        if song is None:
            song = Song(**data, source_system="phishnet", content_hash=content_hash)
            db.add(song)
            count += 1
        elif song.content_hash != content_hash:
            for key, val in data.items():
                setattr(song, key, val)
            song.content_hash = content_hash
            count += 1

    await db.commit()
    await ckpt.complete(count)
    logger.info("Songs: %d created/updated out of %d total", count, len(songs))
    return count


async def ingest_shows_and_setlists(
    db: AsyncSession, client: PhishNetClient, force: bool = False
) -> int:
    """Ingest all shows and their setlists from Phish.net.

    This is the big one — fetches shows by year, then setlists per show.
    Also extracts tours from show data (no tours endpoint exists).
    """
    ckpt_shows = CheckpointManager(db, "phishnet", "shows")
    ckpt_setlists = CheckpointManager(db, "phishnet", "setlists")

    # --- Phase 1: Ingest shows (by year) and extract tours ---
    if not await ckpt_shows.should_skip(force):
        await ckpt_shows.start()
        show_count = 0
        tour_cache: dict[int, Tour] = {}

        # Build venue lookup
        venue_result = await db.execute(select(Venue))
        venue_by_source_id = {v.source_entity_id: v for v in venue_result.scalars().all()}

        for year in range(1983, 2027):
            shows = await client.get_shows_by_year(year)
            if not shows:
                continue

            for s in shows:
                # Extract/upsert tour
                tour_id_val = s.get("tourid")
                tour = None
                if tour_id_val and tour_id_val not in tour_cache:
                    existing_tour = await db.execute(
                        select(Tour).where(
                            Tour.source_system == "phishnet",
                            Tour.source_entity_id == str(tour_id_val),
                        )
                    )
                    tour = existing_tour.scalar_one_or_none()
                    if tour is None:
                        tour_name = s.get("tour_name", f"Tour {tour_id_val}")
                        tour = Tour(
                            name=tour_name,
                            slug=_slugify(tour_name),
                            source_system="phishnet",
                            source_entity_id=str(tour_id_val),
                            content_hash=compute_content_hash({"name": tour_name}),
                        )
                        db.add(tour)
                        await db.flush()
                    tour_cache[tour_id_val] = tour
                elif tour_id_val:
                    tour = tour_cache[tour_id_val]

                # Upsert show
                show_date = date.fromisoformat(s["showdate"])
                venue = venue_by_source_id.get(str(s.get("venueid")))

                data = {
                    "show_date": show_date,
                    "year": show_date.year,
                    "era": compute_era(show_date),
                    "day_of_week": show_date.strftime("%A"),
                    "show_notes": strip_html(s.get("setlist_notes")),
                    "source_entity_id": str(s["showid"]),
                }
                content_hash = compute_content_hash(data)

                existing_show = await db.execute(
                    select(Show).where(
                        Show.source_system == "phishnet",
                        Show.source_entity_id == str(s["showid"]),
                    )
                )
                show = existing_show.scalar_one_or_none()

                if show is None:
                    show = Show(
                        **data,
                        venue_id=venue.id if venue else None,
                        tour_id=tour.id if tour else None,
                        source_system="phishnet",
                        content_hash=content_hash,
                    )
                    db.add(show)
                    show_count += 1
                elif show.content_hash != content_hash:
                    for key, val in data.items():
                        setattr(show, key, val)
                    show.venue_id = venue.id if venue else None
                    show.tour_id = tour.id if tour else None
                    show.content_hash = content_hash
                    show_count += 1

            await db.commit()
            logger.info("Shows year %d: done (%d so far)", year, show_count)

        await ckpt_shows.complete(show_count)

    # --- Phase 2: Ingest setlists ---
    if not await ckpt_setlists.should_skip(force):
        await ckpt_setlists.start()
        perf_count = 0

        # Build lookups
        show_result = await db.execute(select(Show))
        all_shows = list(show_result.scalars().all())

        # Group shows by date — API returns setlists by date, not by show ID
        # Only process each date once; match setlist rows to shows by showid
        shows_by_date: dict[str, list[Show]] = defaultdict(list)
        for s in all_shows:
            shows_by_date[s.show_date.isoformat()].append(s)

        # Build show lookup by source_entity_id for matching
        show_by_source_id = {s.source_entity_id: s for s in all_shows}

        song_result = await db.execute(select(Song))
        song_by_source_id = {s.source_entity_id: s for s in song_result.scalars().all()}

        # Track seen performance IDs to avoid duplicate inserts
        seen_perf_ids: set[str] = set()

        unique_dates = sorted(shows_by_date.keys())
        total_dates = len(unique_dates)
        for i, show_date_str in enumerate(unique_dates):
            setlist_rows = await client.get_setlist(show_date_str)

            if not setlist_rows:
                continue

            # Group rows by showid FIRST — a single date can have multiple shows
            rows_by_showid: dict[str, list[dict]] = defaultdict(list)
            for row in setlist_rows:
                rows_by_showid[str(row["showid"])].append(row)

            # Process each show's setlist separately
            for show_source_id, show_rows in rows_by_showid.items():
                show = show_by_source_id.get(show_source_id)
                if show is None:
                    continue  # Show not in our DB — skip

                # Group by set to compute position_in_set
                by_set: dict[str, list[dict]] = defaultdict(list)
                for row in show_rows:
                    by_set[row["set"]].append(row)

            for set_str, rows in by_set.items():
                set_number = map_set_number(set_str)
                for pos_in_set, row in enumerate(rows, start=1):
                    source_eid = str(row.get("uniqueid", ""))

                    # Skip if we've already processed this performance ID
                    if source_eid in seen_perf_ids:
                        continue
                    seen_perf_ids.add(source_eid)

                    song = song_by_source_id.get(str(row["songid"]))
                    if not song:
                        logger.warning(
                            "Unknown song %s (id=%s) in show %s",
                            row.get("song"),
                            row.get("songid"),
                            show_date_str,
                        )
                        continue

                    transition_out = map_transition(row.get("transition", 1))

                    data = {
                        "set_number": set_number,
                        "position_in_set": pos_in_set,
                        "transition_out": transition_out,
                        "is_jamchart": bool(row.get("isjamchart")),
                        "jamchart_description": row.get("jamchart_description") or None,
                        "footnote": row.get("footnote") or None,
                        "gap": row.get("gap"),
                        "is_debut": "debut" in (row.get("footnote") or "").lower(),
                        "source_entity_id": source_eid,
                    }
                    content_hash = compute_content_hash(data)

                    perf = Performance(
                        show_id=show.id,
                        song_id=song.id,
                        **data,
                        source_system="phishnet",
                        content_hash=content_hash,
                    )
                    db.add(perf)
                    perf_count += 1

                # Flush performances, then create edges for this show
                await db.flush()

                # Create segue edges
                all_perfs = await db.execute(
                    select(Performance)
                    .where(Performance.show_id == show.id)
                    .order_by(Performance.set_number, Performance.position_in_set)
                )
                ordered = list(all_perfs.scalars().all())
                for j in range(len(ordered) - 1):
                    current = ordered[j]
                    next_perf = ordered[j + 1]
                    # Set transition_in on the next performance
                    if current.transition_out and current.set_number == next_perf.set_number:
                        next_perf.transition_in = current.transition_out

                    # Create segue edge for > and -> transitions
                    if current.transition_out in (">", "->"):
                        edge = Edge(
                            edge_type="segue_to",
                            from_entity_type="performance",
                            from_entity_id=current.id,
                            to_entity_type="performance",
                            to_entity_id=next_perf.id,
                            label=current.transition_out,
                            source_system="phishnet",
                            content_hash=compute_content_hash(
                                {
                                    "from": str(current.id),
                                    "to": str(next_perf.id),
                                    "type": "segue_to",
                                }
                            ),
                        )
                        db.add(edge)

            await db.commit()

            if (i + 1) % 100 == 0:
                logger.info(
                    "Setlists: %d/%d shows processed (%d performances)",
                    i + 1,
                    total_dates,
                    perf_count,
                )
                await ckpt_setlists.update_progress(
                    cursor=show_date_str, records_processed=perf_count, total=total_dates
                )

        await ckpt_setlists.complete(perf_count)
        logger.info("Setlists complete: %d performances created", perf_count)

    return 0


async def ingest_reviews(db: AsyncSession, client: PhishNetClient, force: bool = False) -> int:
    """Ingest reviews from Phish.net for all shows."""
    ckpt = CheckpointManager(db, "phishnet", "reviews")
    if await ckpt.should_skip(force):
        return 0

    await ckpt.start()

    # Get all shows, prioritizing those with jam chart performances
    show_result = await db.execute(select(Show).order_by(Show.show_date))
    shows = list(show_result.scalars().all())

    review_count = 0
    for i, show in enumerate(shows):
        reviews = await client.get_reviews(int(show.source_entity_id))

        for r in reviews:
            data = {
                "author": r.get("username"),
                "rating": r.get("score"),
                "body": r.get("review_text", ""),
                "source_entity_id": str(r.get("reviewid", "")),
            }
            content_hash = compute_content_hash(data)

            existing = await db.execute(
                select(Review).where(
                    Review.source_system == "phishnet",
                    Review.source_entity_id == str(r.get("reviewid", "")),
                )
            )
            review = existing.scalar_one_or_none()

            if review is None:
                review = Review(
                    show_id=show.id,
                    **data,
                    source_system="phishnet",
                    content_hash=content_hash,
                )
                db.add(review)
                review_count += 1

        # Update show rating from reviews
        if reviews:
            scores = [r.get("score", 0) for r in reviews if r.get("score")]
            if scores:
                show.rating = sum(scores) / len(scores)
                show.num_ratings = len(scores)

        await db.commit()

        if (i + 1) % 100 == 0:
            logger.info(
                "Reviews: %d/%d shows processed (%d reviews)", i + 1, len(shows), review_count
            )
            await ckpt.update_progress(records_processed=review_count, total=len(shows))

    await ckpt.complete(review_count)
    return review_count
