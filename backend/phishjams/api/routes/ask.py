"""Unified search + AI answer endpoint.

Single call returns both search results AND AI-generated answer.
Citations in the answer are guaranteed to reference the returned results.
If the LLM is unavailable, results still return with answer=null.
"""

import logging

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import text as sql_text
from sqlalchemy.ext.asyncio import AsyncSession

from phishjams.ai.answer import generate_answer
from phishjams.ai.query_understanding import parse_query
from phishjams.api.middleware.rate_limit import limiter
from phishjams.db.session import get_db
from phishjams.search.hybrid import hybrid_search, resolve_aliases

logger = logging.getLogger(__name__)

router = APIRouter()


class AskRequest(BaseModel):
    """Unified search + ask request."""

    question: str = Field(..., max_length=1000)
    filters: dict = Field(default_factory=dict)


class SearchResultItem(BaseModel):
    """Search result displayed as a card."""

    id: str
    doc_type: str
    title: str
    snippet: str
    show_date: str | None = None
    song_name: str | None = None
    venue: str | None = None
    year: int | None = None
    era: str | None = None
    is_jamchart: bool = False
    duration: int | None = None
    tags: list[str] | None = None
    has_recording: bool = False
    rating: float | None = None


class Citation(BaseModel):
    """Citation linking answer text to a search result."""

    index: int
    doc_type: str | None = None
    show_date: str | None = None
    song_name: str | None = None
    venue: str | None = None
    url: str | None = None


class AskResponse(BaseModel):
    """Unified response with results AND answer."""

    question: str
    resolved_query: str
    results: list[SearchResultItem]
    answer: str | None = None  # null if LLM unavailable — results still returned
    citations: list[Citation] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)


@router.post("/ask", response_model=AskResponse)
@limiter.limit("10/minute")
async def ask(
    request: Request,
    body: AskRequest,
    db: AsyncSession = Depends(get_db),  # noqa: B008
) -> AskResponse:
    """Unified search + AI answer. Always returns results. Answer may be null on LLM failure."""
    import re

    # Basic prompt injection filter — strip common injection patterns
    sanitized_q = re.sub(
        r"(ignore\s+(all\s+)?(previous\s+)?instructions|"
        r"system\s*prompt|you\s+are\s+now|pretend\s+you\s+are|"
        r"disregard\s+(all\s+)?rules)",
        "",
        body.question,
        flags=re.IGNORECASE,
    ).strip()
    if not sanitized_q:
        sanitized_q = body.question  # fallback if everything was stripped

    # 1. Parse query and build filters
    parsed = parse_query(body.question)
    auto_filters = parsed.to_filters()
    merged_filters = {**auto_filters, **body.filters}

    # 2. Check for nickname match (e.g., "Tahoe Tweezer" → 2013-07-31)
    from phishjams.search.hybrid import resolve_nickname

    nickname_filters = await resolve_nickname(body.question, db)
    if nickname_filters:
        merged_filters.update(nickname_filters)

    # 2b. "Tweezerfest" is one-to-many (many shows qualify), so the nickname
    #     system can't anchor it. Route tweezerfest queries through the tag
    #     filter so every qualifying show surfaces. The query_understanding
    #     JAM_SUITES entry would otherwise pin the search to Tweezer perfs
    #     only — strip that narrowing when the tag filter takes over.
    is_tweezerfest_query = bool(
        re.search(r"\btweezer\s*fests?\b", body.question, flags=re.IGNORECASE)
    )
    if is_tweezerfest_query:
        existing = list(merged_filters.get("tags") or [])
        if "Tweezerfest" not in existing:
            existing.append("Tweezerfest")
        merged_filters["tags"] = existing
        merged_filters.pop("song", None)

    # 3. Resolve aliases and build search query
    resolved = await resolve_aliases(body.question, db)

    # 4. Build the best search query
    if parsed.is_vibe_query:
        # Full vibe rewrite (e.g., "cowfunk" → "funky groove rhythmic...")
        search_query = parsed.to_search_query()
    else:
        # Strip "jam/jams" from query to avoid matching the song "Jam"
        import re

        search_query = re.sub(r"\bjams?\b", "", body.question, flags=re.IGNORECASE).strip()
        if not search_query:
            search_query = body.question
    logger.info("Search query: '%s' (vibe=%s)", search_query, parsed.is_vibe_query)

    # 4. Search — this ALWAYS runs
    # "List all tweezerfests" needs more than 10 results to actually be a list.
    wants_full_listing = is_tweezerfest_query and bool(
        re.search(r"\b(all|list|every|each)\b", body.question, flags=re.IGNORECASE)
    )
    search_limit = 50 if wants_full_listing else 10
    results = await hybrid_search(
        db=db,
        query=search_query,
        filters=merged_filters,
        limit=search_limit,
    )

    # 4. Fetch full document bodies for the LLM context
    full_results = []
    for r in results:
        doc_result = await db.execute(
            sql_text("SELECT body FROM retrieval_documents WHERE id::text = :doc_id"),
            {"doc_id": r["id"]},
        )
        doc_body = doc_result.scalar_one_or_none()
        full_results.append({**r, "body": doc_body or r["snippet"]})

    # 5. Generate AI answer — if this fails, we still return results
    answer_text = None
    citations: list[dict] = []
    metadata: dict = {}

    try:
        answer_data = await generate_answer(
            question=sanitized_q,
            search_results=full_results,
        )
        answer_text = answer_data["answer"]
        citations = answer_data["citations"]
        metadata = answer_data["metadata"]
    except Exception:
        logger.exception("AI answer generation failed — returning results without answer")
        metadata = {"error": "ai_unavailable"}

    return AskResponse(
        question=body.question,
        resolved_query=resolved,
        results=[SearchResultItem(**r) for r in results],
        answer=answer_text,
        citations=[Citation(**c) for c in citations],
        metadata=metadata,
    )
