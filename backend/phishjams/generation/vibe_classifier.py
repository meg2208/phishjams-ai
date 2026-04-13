"""LLM-derived vibe classification for jam chart performances.

Uses Claude Haiku to classify jam chart descriptions into:
- Vibe tags (cowfunk, dark, ambient, bliss, hose, etc.)
- Type I/II classification
- Energy arc description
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
You are a Phish music expert. \
Classify this jam based on the description provided.

Return ONLY valid JSON with these fields:
{{
  "vibe_tags": ["tag1", "tag2"],
  "jam_type": "I" or "II",
  "energy_arc": "one sentence describing the energy shape",
  "vibe_description": "2-3 sentence description of the jam"
}}

Rules for vibe_tags (pick all that apply from this list):
cowfunk, dark, ambient, bliss, hose, spacey, raging, peak, mellow, evil,
heavy, crunchy, melodic, ethereal, psychedelic, groovy, tension-release,
patient, frenetic, lyrical, dissonant, percussive, triumphant

Rules for jam_type:
- Type I: Stays within or close to the song's structure
- Type II: Departs significantly into new musical territory

Song: {song_name}
Date: {show_date}
Duration: {duration}
Jam Chart Description: {description}"""


async def _classify_one(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    song_name: str,
    show_date: str,
    duration: str,
    description: str,
) -> dict:
    """Classify a single performance with concurrency control."""
    prompt = CLASSIFICATION_PROMPT.format(
        song_name=song_name,
        show_date=show_date,
        duration=duration,
        description=description,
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

                # Parse JSON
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

    return {"vibe_tags": [], "jam_type": "unknown", "energy_arc": "", "vibe_description": ""}


async def classify_all_jamchart_performances(db: AsyncSession) -> int:
    """Classify all jam chart performances that haven't been classified yet."""
    result = await db.execute(
        text("""
            SELECT p.id::text, s.name as song_name, sh.show_date::text,
                   p.duration, p.jamchart_description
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
    logger.info("Classifying %d jam chart performances with Haiku", total)

    # Process in batches of 10 with 2 concurrent Haiku calls (avoids 429s)
    semaphore = asyncio.Semaphore(2)
    count = 0
    batch_size = 10

    async with httpx.AsyncClient(timeout=60.0) as client:
        for batch_start in range(0, total, batch_size):
            batch = perfs[batch_start : batch_start + batch_size]

            # Classify concurrently
            tasks = []
            for row in batch:
                perf_id, song_name, show_date, duration, description = row
                dur_str = f"{duration // 60}:{duration % 60:02d}" if duration else ""
                tasks.append(
                    _classify_one(client, semaphore, song_name, show_date, dur_str, description)
                )

            results = await asyncio.gather(*tasks)

            # Write all results in this batch
            for row, classification in zip(batch, results, strict=True):
                perf_id = row[0]
                vibe_tags = classification.get("vibe_tags", [])
                jam_type = classification.get("jam_type", "unknown")
                energy_arc = classification.get("energy_arc", "")
                vibe_desc = classification.get("vibe_description", "")

                tags_csv = ",".join(vibe_tags) if vibe_tags else "unclassified"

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
                        "jam_type": jam_type[:10] if jam_type else "unknown",
                        "energy_arc": energy_arc[:500] if energy_arc else "",
                        "vibe_desc": vibe_desc[:1000] if vibe_desc else "",
                        "perf_id": perf_id,
                    },
                )
                count += 1

            await db.commit()
            logger.info("Classified %d/%d performances", batch_start + len(batch), total)

            # Pace between batches to avoid rate limits
            await asyncio.sleep(0.5)

    logger.info("Classification complete: %d performances classified", count)
    return count
