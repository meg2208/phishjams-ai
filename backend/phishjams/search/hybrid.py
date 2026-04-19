"""Hybrid search: dense vector + sparse tsvector with Reciprocal Rank Fusion."""

import logging

import httpx
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from phishjams.api.timing import phase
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


async def _find_nickname(query: str, db: AsyncSession):
    """Match the longest n-gram in the query against nickname_lookup."""
    from phishjams.models.nickname_lookup import NicknameLookup

    # Exact match first (covers single-token queries like "Tweezerfest").
    result = await db.execute(
        select(NicknameLookup).where(NicknameLookup.nickname.ilike(query.strip()))
    )
    nick = result.scalar_one_or_none()
    if nick:
        return nick

    # Longest n-gram wins so "Bomb Factory Tweezerfest" beats "Tweezerfest".
    words = query.split()
    for word_count in range(min(4, len(words)), 0, -1):
        for start in range(len(words) - word_count + 1):
            candidate = " ".join(words[start : start + word_count])
            result = await db.execute(
                select(NicknameLookup).where(NicknameLookup.nickname.ilike(candidate))
            )
            nick = result.scalar_one_or_none()
            if nick:
                return nick
    return None


async def resolve_nickname(query: str, db: AsyncSession) -> dict | None:
    """Resolve a nickname in the query to a search filter dict.

    Returns one of:
      - {"show_date": "YYYY-MM-DD"} for show-pinned nicknames
      - {"tags": ["<tag>"]} for category nicknames (e.g., "Tweezerfest")
      - None if no nickname matched

    The route caller merges the returned dict directly into its filter set —
    it does not need to know which kind of nickname matched.
    """
    nick = await _find_nickname(query, db)
    if nick is None:
        return None

    if nick.tag:
        logger.info("Nickname '%s' → category tag '%s'", nick.nickname, nick.tag)
        return {"tags": [nick.tag]}

    if nick.show_id:
        from phishjams.models.shows import Show

        show_date = await db.scalar(select(Show.show_date).where(Show.id == nick.show_id))
        if show_date:
            logger.info("Nickname '%s' → show %s", nick.nickname, show_date)
            return {"show_date": show_date.isoformat()}

    return None


def _build_filter_sql(filters: dict) -> tuple[str, dict]:
    """Build SQL WHERE clause from filter parameters."""
    clauses = []
    params: dict = {}

    if filters.get("show_date"):
        clauses.append("rd.show_date::text = :show_date")
        params["show_date"] = filters["show_date"]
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
        # asyncpg wants a Python list for text[] params, not a "{a,b}" literal.
        clauses.append("rd.tags && cast(:filter_tags as text[])")
        params["filter_tags"] = list(filters["tags"])
    if filters.get("doc_type"):
        clauses.append("rd.doc_type = :doc_type")
        params["doc_type"] = filters["doc_type"]
    if filters.get("min_gap"):
        clauses.append("rd.doc_type = 'performance'")
        clauses.append("""
            rd.performance_id IN (
                SELECT id FROM performances WHERE gap >= :min_gap
            )
        """)
        params["min_gap"] = filters["min_gap"]
    if filters.get("set_number"):
        clauses.append("rd.set_number = :set_number")
        params["set_number"] = filters["set_number"]
    if filters.get("position_in_set"):
        clauses.append("rd.position_in_set = :position_in_set")
        params["position_in_set"] = filters["position_in_set"]
    if filters.get("is_closer"):
        # Closer = last song in set (highest position)
        clauses.append("""
            rd.performance_id IN (
                SELECT p.id FROM performances p
                WHERE p.position_in_set = (
                    SELECT MAX(p2.position_in_set) FROM performances p2
                    WHERE p2.show_id = p.show_id AND p2.set_number = p.set_number
                )
            )
        """)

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
    with phase("embed_query"):
        query_embedding = await _embed_query(resolved_query)
    vec_literal = "[" + ",".join(str(x) for x in query_embedding) + "]"

    with phase("dense_sql"):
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
    with phase("sparse_sql"):
        sparse_sql = text(f"""
            SELECT rd.id::text,
                   ts_rank(rd.search_vector, plainto_tsquery('english', :search_query)) as rank
            FROM retrieval_documents rd
            WHERE rd.search_vector @@ plainto_tsquery('english', :search_query)
              AND {where_clause}
            ORDER BY rank DESC
            LIMIT 50
        """)
        sparse_result = await db.execute(
            sparse_sql, {**filter_params, "search_query": resolved_query}
        )
        sparse_ids = [row[0] for row in sparse_result.all()]

    # Step 5: RRF fusion
    fused_ids = _reciprocal_rank_fusion(dense_ids, sparse_ids)

    # Step 6: Fetch top candidates for reranking (more than final limit)
    rerank_count = min(30, len(fused_ids))
    candidate_ids = fused_ids[:rerank_count]

    # Step 6b: Fetch candidate docs
    if not candidate_ids:
        return []

    with phase("fetch_candidates"):
        placeholders_c = ",".join(f":cid_{i}" for i in range(len(candidate_ids)))
        candidate_sql = text(f"""
            SELECT rd.id::text, rd.doc_type, rd.title, rd.body, rd.show_date::text,
                   rd.song_name, rd.venue_name, rd.year, rd.era, rd.is_jamchart,
                   rd.duration, rd.tags, rd.has_recording, rd.rating
            FROM retrieval_documents rd
            WHERE rd.id::text IN ({placeholders_c})
        """)
        cid_params = {f"cid_{i}": doc_id for i, doc_id in enumerate(candidate_ids)}
        candidate_result = await db.execute(candidate_sql, cid_params)
        candidates_by_id = {}
        for row in candidate_result.all():
            candidates_by_id[row[0]] = {
                "id": row[0],
                "doc_type": row[1],
                "title": row[2],
                "body": row[3],
                "snippet": row[3][:300] if row[3] else "",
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

    # Preserve RRF order for candidates
    candidates = [candidates_by_id[cid] for cid in candidate_ids if cid in candidates_by_id]

    # Step 7: Cohere reranking (if available)
    from phishjams.search.reranker import rerank_results

    with phase("rerank"):
        reranked = await rerank_results(query=resolved_query, results=candidates, top_n=limit)

    # Apply offset/limit
    results = reranked[offset : offset + limit]
    # Strip body from results (keep snippet only)
    for r in results:
        r.pop("body", None)

    logger.info(
        "Search: '%s' -> %d dense, %d sparse, %d fused, returning %d",
        query,
        len(dense_ids),
        len(sparse_ids),
        len(fused_ids),
        len(results),
    )
    return results
