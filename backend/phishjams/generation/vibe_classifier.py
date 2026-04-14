"""Review-enriched vibe classification for jam chart performances.

Uses Claude Haiku to classify jam chart descriptions + review excerpts into:
- Vibe tags (cowfunk, dark, ambient, bliss, hose, etc.)
- Type I/II classification
- Energy arc description
- Vibe description

The key insight: reviews contain the exact vibe language fans search with.
Feeding reviews into the classifier produces tags that match search queries.
"""

import asyncio
import json
import logging

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from phishjams.config import settings

logger = logging.getLogger(__name__)

CLASSIFICATION_PROMPT = """\
You are a Phish music expert. Classify this jam based on the jam chart \
notes AND fan review excerpts.

Return ONLY valid JSON:
{{
  "vibe_tags": ["tag1", "tag2"],
  "jam_type": "I" or "II",
  "energy_arc": "one sentence describing the energy shape",
  "vibe_description": "2-3 sentences capturing the jam's character"
}}

Vibe tags (pick ALL that apply):
cowfunk, dark, ambient, bliss, hose, spacey, raging, peak, mellow, evil,
heavy, crunchy, melodic, ethereal, psychedelic, groovy, tension-release,
patient, frenetic, lyrical, dissonant, percussive, triumphant

Type I = stays in the song's structure. Type II = departs into new territory.

Song: {song_name}
Date: {show_date}
Duration: {duration}

Jam Chart Notes:
{jam_chart_description}

Fan Reviews:
{review_excerpts}"""


async def _classify_one(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    song_name: str,
    show_date: str,
    duration: str,
    jam_chart_description: str,
    review_excerpts: str,
) -> dict:
    """Classify a single performance with concurrency control."""
    prompt = CLASSIFICATION_PROMPT.format(
        song_name=song_name,
        show_date=show_date,
        duration=duration,
        jam_chart_description=jam_chart_description or "No jam chart notes.",
        review_excerpts=review_excerpts or "No reviews available.",
    )

    async with semaphore:
        for attempt in range(3):
            try:
                response = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": settings.anthropic_api_key,
                        "anthropic-version": "2023-06-01",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "claude-haiku-4-5-20251001",
                        "max_tokens": 300,
                        "temperature": 0.0,
                        "messages": [{"role": "user", "content": prompt}],
                    },
                )
                if response.status_code in (429, 529, 500, 502, 503):
                    await asyncio.sleep(2 ** (attempt + 1))
                    continue
                response.raise_for_status()
                content = response.json()["content"][0]["text"]

                if "```" in content:
                    content = content.split("```")[1]
                    if content.startswith("json"):
                        content = content[4:]
                return json.loads(content.strip())
            except Exception:
                if attempt == 2:
                    logger.warning("Failed to classify %s %s", song_name, show_date)
                    return {
                        "vibe_tags": [],
                        "jam_type": "unknown",
                        "energy_arc": "",
                        "vibe_description": "",
                    }
                await asyncio.sleep(1)

    return {
        "vibe_tags": [],
        "jam_type": "unknown",
        "energy_arc": "",
        "vibe_description": "",
    }


async def _get_review_excerpts(db: AsyncSession, show_id: str, song_name: str) -> str:
    """Extract review sentences that mention the song name."""
    result = await db.execute(
        text("SELECT body FROM reviews WHERE show_id = cast(:sid as uuid) LIMIT 5"),
        {"sid": show_id},
    )
    reviews = [row[0] for row in result.all() if row[0]]

    if not reviews:
        return ""

    # Extract sentences mentioning the song (case-insensitive)
    relevant: list[str] = []
    song_lower = song_name.lower()
    for review in reviews:
        for sentence in review.replace("\r\n", ". ").split(". "):
            sentence = sentence.strip()
            if song_lower in sentence.lower() and len(sentence) > 30:
                relevant.append(sentence[:300])
                if len(relevant) >= 3:
                    break
        if len(relevant) >= 3:
            break

    # Fallback: first meaningful sentences from reviews
    if not relevant:
        for review in reviews[:2]:
            sentences = review.replace("\r\n", ". ").split(". ")
            for s in sentences[:3]:
                s = s.strip()
                if len(s) > 40:
                    relevant.append(s[:300])
                    break

    return "\n".join(relevant[:3])


async def classify_all_jamchart_performances(db: AsyncSession) -> int:
    """Classify all jam chart performances using notes + reviews."""
    result = await db.execute(
        text("""
            SELECT p.id::text, p.show_id::text, s.name as song_name,
                   sh.show_date::text, p.duration, p.jamchart_description
            FROM performances p
            JOIN songs s ON p.song_id = s.id
            JOIN shows sh ON p.show_id = sh.id
            WHERE p.is_jamchart = true
              AND p.jamchart_description IS NOT NULL
              AND p.jamchart_description != ''
              AND p.jam_type IS NULL
            ORDER BY sh.show_date
        """)
    )
    perfs = list(result.all())

    if not perfs:
        logger.info("All jam chart performances already classified")
        return 0

    total = len(perfs)
    logger.info("Classifying %d performances with reviews + jam chart notes", total)

    # Sequential with 1s delay — avoids rate limits entirely
    semaphore = asyncio.Semaphore(1)
    count = 0
    batch_size = 5

    async with httpx.AsyncClient(timeout=60.0) as client:
        for batch_start in range(0, total, batch_size):
            batch = perfs[batch_start : batch_start + batch_size]

            # Gather review excerpts + classify concurrently
            tasks = []
            for row in batch:
                perf_id, show_id, song_name, show_date, duration, jc = row
                dur_str = ""
                if duration:
                    dur_str = f"{duration // 60}:{duration % 60:02d}"

                review_text = await _get_review_excerpts(db, show_id, song_name)

                tasks.append(
                    _classify_one(
                        client,
                        semaphore,
                        song_name,
                        show_date,
                        dur_str,
                        jc,
                        review_text,
                    )
                )

            results = await asyncio.gather(*tasks)

            for row, classification in zip(batch, results, strict=True):
                perf_id = row[0]
                vibe_tags = classification.get("vibe_tags", [])
                jam_type = classification.get("jam_type", "unknown")
                energy_arc = classification.get("energy_arc", "")
                vibe_desc = classification.get("vibe_description", "")

                tags_csv = ",".join(vibe_tags) if vibe_tags else "unclassified"

                try:
                    # Sanitize text fields
                    safe_arc = (energy_arc[:500] if energy_arc else "").replace("\x00", "")
                    safe_desc = (vibe_desc[:1000] if vibe_desc else "").replace("\x00", "")
                    await db.execute(
                        text("""
                            UPDATE performances
                            SET vibe_tags = string_to_array(:tags, ','),
                                jam_type = :jam_type,
                                energy_arc = :energy_arc,
                                vibe_description = :vibe_desc
                            WHERE id = cast(:perf_id as uuid)
                        """),
                        {
                            "tags": tags_csv,
                            "jam_type": (jam_type[:10] if jam_type else "unknown"),
                            "energy_arc": safe_arc,
                            "vibe_desc": safe_desc,
                            "perf_id": perf_id,
                        },
                    )
                    count += 1
                except Exception:
                    logger.warning("DB write failed for %s, skipping", perf_id)
                    await db.rollback()

            await db.commit()
            logger.info(
                "Classified %d/%d performances",
                batch_start + len(batch),
                total,
            )
            await asyncio.sleep(0.5)

    logger.info("Classification complete: %d performances classified", count)
    return count
