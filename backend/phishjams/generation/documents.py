"""Retrieval document generation from canonical schema data."""

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from phishjams.ingestion.utils import compute_content_hash
from phishjams.models.performances import Performance
from phishjams.models.recordings import Recording
from phishjams.models.retrieval_documents import RetrievalDocument
from phishjams.models.reviews import Review
from phishjams.models.shows import Show
from phishjams.models.songs import Song
from phishjams.models.tags import PerformanceTag, Tag
from phishjams.models.venues import Venue

logger = logging.getLogger(__name__)

# Transition symbols to readable text
TRANSITION_DISPLAY = {
    ">": " > ",
    "->": " -> ",
    ",": ", ",
}


def _format_duration(seconds: int | None) -> str:
    """Format duration in seconds to MM:SS."""
    if not seconds:
        return ""
    minutes = seconds // 60
    secs = seconds % 60
    return f"{minutes}:{secs:02d}"


def _build_setlist_text(performances: list[dict]) -> str:
    """Build a human-readable setlist string from performance data."""
    sets: dict[int, list[str]] = {}
    for p in performances:
        set_num = p["set_number"]
        if set_num not in sets:
            sets[set_num] = []

        song_str = p["song_name"]
        dur = _format_duration(p.get("duration"))
        if dur:
            song_str += f" [{dur}]"

        trans = TRANSITION_DISPLAY.get(p.get("transition_out", ",") or ",", ", ")
        sets[set_num].append((song_str, trans))

    lines = []
    set_labels = {
        1: "Set 1",
        2: "Set 2",
        3: "Set 3",
        4: "Set 4",
        5: "Set 5",
        10: "Encore",
        11: "Encore 2",
    }
    for set_num in sorted(sets.keys()):
        label = set_labels.get(set_num, f"Set {set_num}")
        songs = sets[set_num]
        song_strs = []
        for i, (song, trans) in enumerate(songs):
            if i < len(songs) - 1:
                song_strs.append(song + trans)
            else:
                song_strs.append(song)
        lines.append(f"{label}: {''.join(song_strs)}")
    return "\n".join(lines)


async def generate_show_summaries(db: AsyncSession) -> int:
    """Generate show summary retrieval documents.

    One document per show with: date, venue, tour, era, rating, setlist,
    highlights (jam chart), show notes, and top review excerpts.
    Target: 500-1200 tokens.
    """
    # Get all shows with venue info
    result = await db.execute(
        select(Show, Venue.name, Venue.city, Venue.state)
        .outerjoin(Venue, Show.venue_id == Venue.id)
        .order_by(Show.show_date)
    )
    shows = result.all()

    count = 0
    total = len(shows)

    for i, (show, venue_name, city, state) in enumerate(shows):
        # Get performances for this show
        perf_result = await db.execute(
            select(
                Performance.set_number,
                Performance.position_in_set,
                Performance.transition_out,
                Performance.duration,
                Performance.is_jamchart,
                Performance.jamchart_description,
                Performance.footnote,
                Performance.gap,
                Performance.is_debut,
                Song.name.label("song_name"),
            )
            .join(Song, Performance.song_id == Song.id)
            .where(Performance.show_id == show.id)
            .order_by(Performance.set_number, Performance.position_in_set)
        )
        performances = [dict(row._mapping) for row in perf_result.all()]

        if not performances:
            continue

        # Get tags for this show's performances
        tag_result = await db.execute(
            select(Tag.name)
            .join(PerformanceTag, Tag.id == PerformanceTag.tag_id)
            .join(Performance, PerformanceTag.performance_id == Performance.id)
            .where(Performance.show_id == show.id)
            .distinct()
        )
        tags = [row[0] for row in tag_result.all()]

        # Get top review excerpt
        review_result = await db.execute(
            select(Review.body)
            .where(Review.show_id == show.id)
            .order_by(Review.rating.desc().nulls_last())
            .limit(2)
        )
        reviews = [row[0][:300] for row in review_result.all()]

        # Check for recording
        rec_result = await db.execute(
            select(Recording.phishin_url).where(Recording.show_id == show.id).limit(1)
        )
        recording_url = rec_result.scalar_one_or_none()

        # Build document
        location = f"{venue_name or 'Unknown Venue'}"
        if city:
            location += f", {city}"
        if state:
            location += f", {state}"

        setlist_text = _build_setlist_text(performances)

        # Jam chart highlights
        highlights = []
        for p in performances:
            if p["is_jamchart"] and p["jamchart_description"]:
                dur = _format_duration(p.get("duration"))
                dur_str = f" ({dur})" if dur else ""
                highlights.append(f"- {p['song_name']}{dur_str}: {p['jamchart_description']}")

        # Build the document body
        parts = [
            f"Show: {show.show_date} — {location}",
            f"Era: {show.era}",
        ]
        if show.rating:
            parts.append(f"Rating: {show.rating:.1f} ({show.num_ratings} ratings)")
        if recording_url:
            parts.append(f"Recording: {recording_url}")

        parts.append(f"\nSetlist:\n{setlist_text}")

        if highlights:
            parts.append("\nHighlights:\n" + "\n".join(highlights))

        if show.show_notes:
            notes_text = show.show_notes[:500]
            parts.append(f"\nShow Notes:\n{notes_text}")

        if tags:
            parts.append(f"\nTags: {', '.join(tags)}")

        if reviews:
            parts.append("\nFan Perspective:")
            for rev in reviews:
                parts.append(f'"{rev}..."')

        body = "\n".join(parts)
        title = f"{show.show_date} — {location}"

        # Compute content hash from inputs
        input_hash = compute_content_hash(
            {
                "show_id": str(show.id),
                "body": body,
            }
        )

        # Check if document already exists
        existing = await db.execute(
            select(RetrievalDocument).where(
                RetrievalDocument.doc_type == "show_summary",
                RetrievalDocument.show_id == show.id,
            )
        )
        doc = existing.scalar_one_or_none()

        if doc is None:
            doc = RetrievalDocument(
                doc_type="show_summary",
                title=title,
                body=body,
                token_count=len(body.split()) * 4 // 3,  # rough estimate
                show_id=show.id,
                show_date=show.show_date,
                year=show.year,
                era=show.era,
                venue_name=venue_name,
                rating=show.rating,
                festival_name=show.festival_name,
                is_jamchart=any(p["is_jamchart"] for p in performances),
                tags=tags if tags else None,
                has_recording=recording_url is not None,
                source_system="derived",
                content_hash=input_hash,
            )
            db.add(doc)
            count += 1
        elif doc.content_hash != input_hash:
            doc.title = title
            doc.body = body
            doc.content_hash = input_hash
            doc.rating = show.rating
            doc.tags = tags if tags else None
            count += 1

        if (i + 1) % 200 == 0:
            await db.commit()
            logger.info("Show summaries: %d/%d processed (%d new/updated)", i + 1, total, count)

    await db.commit()
    logger.info("Show summaries complete: %d new/updated out of %d shows", count, total)
    return count


async def generate_performance_docs(db: AsyncSession) -> int:
    """Generate performance retrieval documents.

    One document per notable performance (jam-charted, has notes, has tags,
    or has reviews). Target: 300-800 tokens.
    """
    # Get notable performances
    result = await db.execute(
        select(
            Performance,
            Song.name.label("song_name"),
            Show.show_date,
            Show.year,
            Show.era,
            Show.rating.label("show_rating"),
            Venue.name.label("venue_name"),
            Venue.city,
            Venue.state,
        )
        .join(Song, Performance.song_id == Song.id)
        .join(Show, Performance.show_id == Show.id)
        .outerjoin(Venue, Show.venue_id == Venue.id)
        .where(
            # Notable performances: jam-charted, has footnote, or has duration (from Phish.in)
            (Performance.is_jamchart.is_(True))
            | (Performance.footnote.isnot(None))
            | (Performance.duration.isnot(None))
        )
        .order_by(Show.show_date, Performance.set_number, Performance.position_in_set)
    )
    rows = result.all()

    count = 0
    total = len(rows)

    for i, row in enumerate(rows):
        perf = row[0]
        song_name = row.song_name
        show_date = row.show_date
        year = row.year
        era = row.era
        show_rating = row.show_rating
        venue_name = row.venue_name
        city = row.city
        state = row.state

        # Get tags for this performance
        tag_result = await db.execute(
            select(Tag.name)
            .join(PerformanceTag, Tag.id == PerformanceTag.tag_id)
            .where(PerformanceTag.performance_id == perf.id)
        )
        tags = [r[0] for r in tag_result.all()]

        # Build location
        location = venue_name or "Unknown Venue"
        if city:
            location += f", {city}"
        if state:
            location += f", {state}"

        # Build document body
        parts = [
            f"{song_name} — {show_date} at {location}",
            f"Set {perf.set_number}, position {perf.position_in_set}",
        ]

        dur = _format_duration(perf.duration)
        if dur:
            parts.append(f"Duration: {dur}")

        if perf.transition_in:
            parts.append(f"Transition in: {perf.transition_in}")
        if perf.transition_out:
            parts.append(f"Transition out: {perf.transition_out}")

        parts.append(f"Jam Chart: {'Yes' if perf.is_jamchart else 'No'}")

        if tags:
            parts.append(f"Tags: {', '.join(tags)}")

        if perf.phishin_track_url:
            parts.append(f"Listen: {perf.phishin_track_url}")

        # Vibe classification data (from Haiku + reviews)
        vibe_tags = None
        jam_type = None
        vibe_desc = None
        try:
            from sqlalchemy import text as sql_text

            vibe_result = await db.execute(
                sql_text(
                    "SELECT vibe_tags, jam_type, energy_arc, vibe_description "
                    "FROM performances WHERE id = cast(:pid as uuid)"
                ),
                {"pid": str(perf.id)},
            )
            vibe_row = vibe_result.first()
            if vibe_row:
                vibe_tags = vibe_row[0]
                jam_type = vibe_row[1]
                _ = vibe_row[2]  # energy_arc (used in classification, not in doc)
                vibe_desc = vibe_row[3]
        except Exception:
            pass

        if vibe_tags and vibe_tags != ["unclassified"]:
            parts.append(f"Vibe: {', '.join(vibe_tags)}")
        if jam_type and jam_type not in ("unknown", "N/A"):
            parts.append(f"Jam Type: {'Type I' if jam_type == 'I' else 'Type II'}")

        if perf.is_jamchart and perf.jamchart_description:
            parts.append(f"\nJam Chart Notes:\n{perf.jamchart_description}")

        if vibe_desc:
            parts.append(f"\nJam Character:\n{vibe_desc}")

        # Review excerpts for this song at this show
        review_result = await db.execute(
            sql_text("SELECT body FROM reviews WHERE show_id = cast(:sid as uuid) LIMIT 3"),
            {"sid": str(perf.show_id)},
        )
        reviews = [r[0] for r in review_result.all() if r[0]]
        song_lower = song_name.lower()
        review_sentences = []
        for review in reviews:
            for sentence in review.replace("\r\n", ". ").split(". "):
                s = sentence.strip()
                if song_lower in s.lower() and len(s) > 30:
                    review_sentences.append(s[:250])
                    if len(review_sentences) >= 2:
                        break
            if len(review_sentences) >= 2:
                break
        if review_sentences:
            parts.append("\nFan Perspective:")
            for rs in review_sentences:
                parts.append(f'"{rs}"')

        if perf.footnote:
            parts.append(f"\nSong Notes:\n{perf.footnote}")

        if perf.is_debut:
            parts.append(f"\nThis was the debut performance of {song_name}.")
        if perf.gap and perf.gap > 20:
            parts.append(f"Gap of {perf.gap} shows since last played.")

        body = "\n".join(parts)
        title = f"{song_name} — {show_date} at {location}"

        input_hash = compute_content_hash(
            {
                "perf_id": str(perf.id),
                "body": body,
            }
        )

        existing = await db.execute(
            select(RetrievalDocument).where(
                RetrievalDocument.doc_type == "performance",
                RetrievalDocument.performance_id == perf.id,
            )
        )
        doc = existing.scalar_one_or_none()

        token_count = len(body.split()) * 4 // 3
        all_tags = list(set((tags or []) + (vibe_tags or [])))

        if doc is None:
            doc = RetrievalDocument(
                doc_type="performance",
                title=title,
                body=body,
                token_count=token_count,
                show_id=perf.show_id,
                performance_id=perf.id,
                song_id=perf.song_id,
                show_date=show_date,
                year=year,
                era=era,
                venue_name=venue_name,
                song_name=song_name,
                set_number=perf.set_number,
                position_in_set=perf.position_in_set,
                is_jamchart=perf.is_jamchart,
                duration=perf.duration,
                rating=show_rating,
                tags=all_tags if all_tags else None,
                has_recording=perf.phishin_track_url is not None,
                source_system="derived",
                content_hash=input_hash,
            )
            db.add(doc)
            count += 1
        elif doc.content_hash != input_hash:
            doc.title = title
            doc.body = body
            doc.token_count = token_count
            doc.content_hash = input_hash
            doc.tags = all_tags if all_tags else None
            doc.rating = show_rating
            count += 1

        if (i + 1) % 500 == 0:
            await db.commit()
            logger.info("Performance docs: %d/%d processed (%d new)", i + 1, total, count)

    await db.commit()
    logger.info("Performance docs complete: %d new out of %d notable performances", count, total)
    return count
