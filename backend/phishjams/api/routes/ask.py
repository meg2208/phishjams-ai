"""Unified search + AI answer endpoint.

Single call returns both search results AND AI-generated answer.
Citations in the answer are guaranteed to reference the returned results.
If the LLM is unavailable, results still return with answer=null.
"""

import logging
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text as sql_text
from sqlalchemy.ext.asyncio import AsyncSession

from phishjams.ai.answer import ALLOWED_MODELS, generate_answer
from phishjams.ai.query_understanding import parse_query
from phishjams.api.middleware.rate_limit import limiter
from phishjams.api.timing import phase
from phishjams.config import settings
from phishjams.db.session import get_db
from phishjams.search.hybrid import hybrid_search, resolve_aliases, resolve_nickname

logger = logging.getLogger(__name__)

router = APIRouter()

_DEFAULT_LIMIT = 10
_LISTING_LIMIT = 50
_LISTING_INTENT = re.compile(r"\b(all|list|every|each)\b", re.IGNORECASE)


def _result_limit(question: str, filters: dict) -> int:
    """Bigger result set when the user wants a list AND the filter is a category.

    A specific-show filter ("show_date") returns ≤2 docs by definition, so the
    listing-intent words don't matter there. Category filters (tags) can match
    dozens of shows and deserve more headroom.
    """
    if filters.get("tags") and _LISTING_INTENT.search(question):
        return _LISTING_LIMIT
    return _DEFAULT_LIMIT


class AskRequest(BaseModel):
    """Unified search + ask request."""

    question: str = Field(..., max_length=1000)
    filters: dict = Field(default_factory=dict)
    model: str | None = None  # Optional override; validated against ALLOWED_MODELS.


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
    # Validate optional model override.
    if body.model is not None and body.model not in ALLOWED_MODELS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported model '{body.model}'. Allowed: {sorted(ALLOWED_MODELS)}",
        )
    # Gemini requires GEMINI_API_KEY; hard-fail with a clear message when absent.
    if body.model and body.model.startswith("gemini-") and not settings.gemini_api_key:
        raise HTTPException(
            status_code=503,
            detail=(
                "Gemini not configured on this server — add GEMINI_API_KEY to "
                "backend/.env and restart."
            ),
        )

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
    with phase("parse_query"):
        parsed = parse_query(body.question)
        auto_filters = parsed.to_filters()
        merged_filters = {**auto_filters, **body.filters}

    # 2. Resolve nicknames. The resolver returns whichever filter applies —
    #    {"show_date": ...} for show-pinned nicknames, {"tags": [...]} for
    #    category nicknames like "Tweezerfest". Category matches override any
    #    song-narrowing filter (e.g., from JAM_SUITES) so the whole show
    #    surfaces, not just one song's performances within it.
    with phase("resolve_nickname"):
        nickname_filters = await resolve_nickname(body.question, db)
        if nickname_filters:
            merged_filters.update(nickname_filters)
            if "tags" in nickname_filters:
                merged_filters.pop("song", None)

    # 3. Resolve aliases and build search query
    with phase("resolve_aliases"):
        resolved = await resolve_aliases(body.question, db)

    # 4. Build the best search query
    if parsed.is_vibe_query:
        # Full vibe rewrite (e.g., "cowfunk" → "funky groove rhythmic...")
        search_query = parsed.to_search_query()
    else:
        # Strip "jam/jams" from query to avoid matching the song "Jam"
        search_query = re.sub(r"\bjams?\b", "", body.question, flags=re.IGNORECASE).strip()
        if not search_query:
            search_query = body.question
    logger.info("Search query: '%s' (vibe=%s)", search_query, parsed.is_vibe_query)

    # 4. Search — this ALWAYS runs
    with phase("hybrid_search"):
        results = await hybrid_search(
            db=db,
            query=search_query,
            filters=merged_filters,
            limit=_result_limit(body.question, merged_filters),
        )

    # 4. Fetch full document bodies for the LLM context
    with phase("rehydrate_bodies"):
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
        with phase("generate_answer"):
            answer_data = await generate_answer(
                question=sanitized_q,
                search_results=full_results,
                model=body.model,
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
