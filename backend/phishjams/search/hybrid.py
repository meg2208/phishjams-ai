"""Hybrid search: dense vector + sparse tsvector with Reciprocal Rank Fusion."""

import logging

import httpx
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from phishjams.config import settings
from phishjams.models.songs import SongAlias

logger = logging.getLogger(__name__)


async def _embed_query(query: str) -> list[float]:
    """Embed a search query using OpenAI."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            "https://api.openai.com/v1/embeddings",
            headers={
                "Authorization": f"Bearer {settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            json={"model": settings.embedding_model, "input": [query]},
        )
        response.raise_for_status()
        return response.json()["data"][0]["embedding"]


async def resolve_aliases(query: str, db: AsyncSession) -> str:
    """Replace known song aliases with canonical names in query text."""
    result = await db.execute(select(SongAlias.alias, SongAlias.song_id))
    aliases = {row[0].lower(): row[0] for row in result.all()}

    # Load canonical names for matched aliases
    words = query.split()
    resolved = []
    i = 0
    while i < len(words):
        matched = False
        # Try multi-word aliases first (longest match, up to 4 words)
        for length in range(min(4, len(words) - i), 0, -1):
            candidate = " ".join(words[i : i + length])
            if candidate.lower() in aliases:
                # Fetch canonical name
                alias_result = await db.execute(
                    select(SongAlias).where(SongAlias.alias.ilike(candidate)).limit(1)
                )
                alias_obj = alias_result.scalar_one_or_none()
                if alias_obj:
                    from phishjams.models.songs import Song

                    song_result = await db.execute(
                        select(Song.name).where(Song.id == alias_obj.song_id)
                    )
                    canonical = song_result.scalar_one_or_none()
                    if canonical:
                        resolved.append(canonical)
                        i += length
                        matched = True
                        break
        if not matched:
            resolved.append(words[i])
            i += 1
    return " ".join(resolved)


def _build_filter_sql(filters: dict) -> tuple[str, dict]:
    """Build SQL WHERE clause from filter parameters."""
    clauses = []
    params: dict = {}

    if filters.get("year"):
        clauses.append("rd.year = :year")
        params["year"] = filters["year"]
    if filters.get("year_range"):
        clauses.append("rd.year BETWEEN :year_start AND :year_end")
        params["year_start"] = filters["year_range"][0]
        params["year_end"] = filters["year_range"][1]
    if filters.get("era"):
        clauses.append("rd.era = :era")
        params["era"] = filters["era"]
    if filters.get("song"):
        clauses.append("rd.song_name = :song")
        params["song"] = filters["song"]
    if filters.get("venue"):
        clauses.append("rd.venue_name ILIKE :venue")
        params["venue"] = f"%{filters['venue']}%"
    if filters.get("jamchart_only"):
        clauses.append("rd.is_jamchart = true")
    if filters.get("has_recording"):
        clauses.append("rd.has_recording = true")
    if filters.get("min_rating"):
        clauses.append("rd.rating >= :min_rating")
        params["min_rating"] = filters["min_rating"]
    if filters.get("tags"):
        clauses.append("rd.tags && cast(:filter_tags as text[])")
        params["filter_tags"] = "{" + ",".join(filters["tags"]) + "}"
    if filters.get("doc_type"):
        clauses.append("rd.doc_type = :doc_type")
        params["doc_type"] = filters["doc_type"]

    where = " AND ".join(clauses) if clauses else "1=1"
    return where, params


def _reciprocal_rank_fusion(
    dense_ids: list[str],
    sparse_ids: list[str],
    k: int = 60,
    dense_weight: float | None = None,
    sparse_weight: float | None = None,
) -> list[str]:
    """Merge two ranked lists using Reciprocal Rank Fusion."""
    dw = dense_weight or settings.dense_weight
    sw = sparse_weight or settings.sparse_weight

    scores: dict[str, float] = {}
    for rank, doc_id in enumerate(dense_ids):
        scores[doc_id] = scores.get(doc_id, 0) + dw / (k + rank + 1)
    for rank, doc_id in enumerate(sparse_ids):
        scores[doc_id] = scores.get(doc_id, 0) + sw / (k + rank + 1)

    return sorted(scores, key=lambda x: scores[x], reverse=True)


async def hybrid_search(
    db: AsyncSession,
    query: str,
    filters: dict | None = None,
    limit: int = 10,
    offset: int = 0,
) -> list[dict]:
    """Perform hybrid dense + sparse search with metadata filtering."""
    filters = filters or {}

    # Step 1: Resolve aliases in query
    resolved_query = await resolve_aliases(query, db)
    logger.info("Query: '%s' -> resolved: '%s'", query, resolved_query)

    # Step 2: Build filter clause
    where_clause, filter_params = _build_filter_sql(filters)

    # Step 3: Dense search (vector similarity)
    query_embedding = await _embed_query(resolved_query)
    vec_literal = "[" + ",".join(str(x) for x in query_embedding) + "]"

    dense_sql = text(f"""
        SELECT rd.id::text
        FROM document_embeddings de
        JOIN retrieval_documents rd ON rd.id = de.document_id
        WHERE {where_clause}
        ORDER BY de.embedding <=> cast(:query_vec as vector)
        LIMIT 50
    """)
    dense_result = await db.execute(dense_sql, {**filter_params, "query_vec": vec_literal})
    dense_ids = [row[0] for row in dense_result.all()]

    # Step 4: Sparse search (tsvector full-text)
    sparse_sql = text(f"""
        SELECT rd.id::text,
               ts_rank(rd.search_vector, plainto_tsquery('english', :search_query)) as rank
        FROM retrieval_documents rd
        WHERE rd.search_vector @@ plainto_tsquery('english', :search_query)
          AND {where_clause}
        ORDER BY rank DESC
        LIMIT 50
    """)
    sparse_result = await db.execute(sparse_sql, {**filter_params, "search_query": resolved_query})
    sparse_ids = [row[0] for row in sparse_result.all()]

    # Step 5: RRF fusion
    fused_ids = _reciprocal_rank_fusion(dense_ids, sparse_ids)

    # Step 6: Fetch full documents for top results
    page_ids = fused_ids[offset : offset + limit]
    if not page_ids:
        return []

    # Preserve RRF order
    placeholders = ",".join(f":id_{i}" for i in range(len(page_ids)))
    doc_sql = text(f"""
        SELECT rd.id::text, rd.doc_type, rd.title, rd.body, rd.show_date::text,
               rd.song_name, rd.venue_name, rd.year, rd.era, rd.is_jamchart,
               rd.duration, rd.tags, rd.has_recording, rd.rating,
               rd.set_number, rd.position_in_set
        FROM retrieval_documents rd
        WHERE rd.id::text IN ({placeholders})
    """)
    id_params = {f"id_{i}": doc_id for i, doc_id in enumerate(page_ids)}
    doc_result = await db.execute(doc_sql, id_params)
    docs_by_id = {}
    for row in doc_result.all():
        docs_by_id[row[0]] = {
            "id": row[0],
            "doc_type": row[1],
            "title": row[2],
            "snippet": row[3][:300],
            "show_date": row[4],
            "song_name": row[5],
            "venue": row[6],
            "year": row[7],
            "era": row[8],
            "is_jamchart": row[9],
            "duration": row[10],
            "tags": row[11],
            "has_recording": row[12],
            "rating": row[13],
        }

    # Return in RRF order
    results = [docs_by_id[doc_id] for doc_id in page_ids if doc_id in docs_by_id]

    logger.info(
        "Search: '%s' -> %d dense, %d sparse, %d fused, returning %d",
        query,
        len(dense_ids),
        len(sparse_ids),
        len(fused_ids),
        len(results),
    )
    return results
