"""Tweezerfest tagging.

A "Tweezerfest" is any show where Tweezer is unusually dominant. We identify
candidate shows from three independent signals and union them:

  1. Multi-Tweezer: ≥2 Tweezer performances in the same show (excluding Tweezer
     Reprise, which always closes the suite).
  2. Authoritative jamchart label: phish.net jamchart descriptions explicitly
     use the word "Tweezerfest" on at least one performance from that show.
  3. Community consensus: ≥1 review on the show contains "tweezerfest" /
     "tweezer fest" — fans applying the term proxies for tease-heavy shows
     (e.g., 1994-05-07 Bomb Factory) that the structured data alone misses.

For each Tweezerfest show we:
  - Add the literal tag "Tweezerfest" to every retrieval_documents row for that
    show (show docs + performance docs). Surfaces in the UI and is searchable.
  - Insert a nickname_lookup row keyed on a venue/year-derived nickname so
    queries like "Bomb Factory Tweezerfest" anchor to the right date.
  - The bare query "tweezerfest" / "tweezerfests" is handled in ask.py by
    routing to a tag filter — one nickname row per show would conflict on the
    unique constraint anyway.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import text

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

TWEEZERFEST_TAG = "Tweezerfest"


@dataclass
class TweezerfestShow:
    show_date: str  # ISO YYYY-MM-DD
    venue_name: str | None
    city: str | None
    multi_tweezer_count: int
    jamchart_marked: bool
    review_mentions: int

    @property
    def signals(self) -> list[str]:
        s = []
        if self.multi_tweezer_count >= 2:
            s.append(f"{self.multi_tweezer_count}x Tweezer")
        if self.jamchart_marked:
            s.append("jamchart-labeled")
        if self.review_mentions:
            s.append(f"{self.review_mentions} review mention(s)")
        return s


_DETECT_SQL = text(
    """
    WITH multi AS (
        SELECT s.id AS show_id, s.show_date, COUNT(*) AS n
        FROM performances p
        JOIN songs so ON so.id = p.song_id
        JOIN shows s ON s.id = p.show_id
        WHERE so.name = 'Tweezer'
        GROUP BY s.id, s.show_date
        HAVING COUNT(*) >= 2
    ),
    jamchart AS (
        SELECT DISTINCT s.id AS show_id, s.show_date
        FROM performances p
        JOIN shows s ON s.id = p.show_id
        WHERE p.jamchart_description ILIKE '%tweezerfest%'
    ),
    reviews AS (
        SELECT s.id AS show_id, s.show_date, COUNT(*) AS n
        FROM reviews r
        JOIN shows s ON s.id = r.show_id
        WHERE r.body ILIKE '%tweezerfest%' OR r.body ILIKE '%tweezer fest%'
        GROUP BY s.id, s.show_date
    ),
    candidates AS (
        SELECT show_id, show_date FROM multi
        UNION
        SELECT show_id, show_date FROM jamchart
        UNION
        SELECT show_id, show_date FROM reviews
    )
    SELECT
        c.show_id::text,
        c.show_date::text,
        v.name AS venue_name,
        v.city AS city,
        COALESCE(m.n, 0) AS multi_tweezer_count,
        (j.show_id IS NOT NULL) AS jamchart_marked,
        COALESCE(r.n, 0) AS review_mentions
    FROM candidates c
    LEFT JOIN shows s ON s.id = c.show_id
    LEFT JOIN venues v ON v.id = s.venue_id
    LEFT JOIN multi m ON m.show_id = c.show_id
    LEFT JOIN jamchart j ON j.show_id = c.show_id
    LEFT JOIN reviews r ON r.show_id = c.show_id
    ORDER BY c.show_date
    """
)


async def detect_tweezerfests(db: AsyncSession) -> list[tuple[str, TweezerfestShow]]:
    """Return [(show_id, TweezerfestShow), ...] across all signal sources."""
    result = await db.execute(_DETECT_SQL)
    out: list[tuple[str, TweezerfestShow]] = []
    for row in result.all():
        out.append(
            (
                row[0],
                TweezerfestShow(
                    show_date=row[1],
                    venue_name=row[2],
                    city=row[3],
                    multi_tweezer_count=row[4],
                    jamchart_marked=row[5],
                    review_mentions=row[6],
                ),
            )
        )
    return out


async def apply_tags(db: AsyncSession, show_ids: list[str]) -> int:
    """Append TWEEZERFEST_TAG to retrieval_documents.tags for every doc on these shows.

    Idempotent: uses array_append only when the tag is not already present.
    """
    if not show_ids:
        return 0
    result = await db.execute(
        text(
            """
            UPDATE retrieval_documents
               SET tags = COALESCE(tags, ARRAY[]::text[]) || ARRAY[:tag]::text[]
             WHERE show_id::text = ANY(:ids)
               AND NOT (COALESCE(tags, ARRAY[]::text[]) @> ARRAY[:tag]::text[])
            """
        ),
        {"tag": TWEEZERFEST_TAG, "ids": show_ids},
    )
    # CursorResult has .rowcount on UPDATE; mypy's Result stub loses it.
    return int(getattr(result, "rowcount", 0) or 0)


def _nickname_for(show: TweezerfestShow) -> str:
    """Build a stable, unique nickname for a Tweezerfest show.

    Prefers "<Venue> Tweezerfest" when distinguishable; falls back to the date.
    """
    if show.venue_name:
        # Strip common venue suffixes for readability.
        stem = show.venue_name.split(",")[0].strip()
        return f"{stem} Tweezerfest ({show.show_date})"
    return f"Tweezerfest {show.show_date}"


async def seed_nicknames(db: AsyncSession, shows: list[tuple[str, TweezerfestShow]]) -> int:
    """Upsert one nickname_lookup row per Tweezerfest show.

    Uses ON CONFLICT (nickname) DO NOTHING — re-running is safe.
    """
    inserted = 0
    for show_id, show in shows:
        nickname = _nickname_for(show)
        signals = ", ".join(show.signals)
        description = f"Tweezerfest — {signals}"
        result = await db.execute(
            text(
                """
                INSERT INTO nickname_lookup (id, nickname, show_id, description, created_at)
                VALUES (gen_random_uuid(), :nick, cast(:show_id as uuid), :desc, NOW())
                ON CONFLICT (nickname) DO UPDATE SET description = EXCLUDED.description
                RETURNING (xmax = 0) AS inserted
                """
            ),
            {"nick": nickname, "show_id": show_id, "desc": description},
        )
        row = result.first()
        if row and row[0]:
            inserted += 1
    return inserted


# Surface forms that all map to the Tweezerfest category. Stored as data
# (one nickname_lookup row each) rather than parsed in the resolver, so the
# resolver stays generic and any future category gets the same treatment.
_TWEEZERFEST_ALIASES = ["Tweezerfest", "Tweezerfests", "Tweezer Fest", "Tweezer Fests"]


async def _seed_category_nicknames(db: AsyncSession) -> int:
    """Insert one row per Tweezerfest surface form. Returns count of new rows."""
    inserted = 0
    for alias in _TWEEZERFEST_ALIASES:
        result = await db.execute(
            text(
                """
                INSERT INTO nickname_lookup (id, nickname, tag, description, created_at)
                VALUES (gen_random_uuid(), :nick, :tag,
                        'Category — fans out to every show tagged Tweezerfest', NOW())
                ON CONFLICT (nickname) DO UPDATE
                    SET tag = EXCLUDED.tag,
                        show_id = NULL,
                        performance_id = NULL,
                        description = EXCLUDED.description
                RETURNING (xmax = 0) AS inserted
                """
            ),
            {"nick": alias, "tag": TWEEZERFEST_TAG},
        )
        row = result.first()
        if row and row[0]:
            inserted += 1
    return inserted


async def backfill(db: AsyncSession) -> dict:
    """End-to-end Tweezerfest backfill. Returns a stats dict."""
    shows = await detect_tweezerfests(db)
    show_ids = [sid for sid, _ in shows]
    tagged = await apply_tags(db, show_ids)
    inserted = await seed_nicknames(db, shows)
    category_inserted = await _seed_category_nicknames(db)
    await db.commit()
    return {
        "candidate_shows": len(shows),
        "documents_tagged": tagged,
        "nicknames_inserted": inserted + category_inserted,
    }
