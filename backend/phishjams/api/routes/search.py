"""Search API endpoint."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from phishjams.api.middleware.rate_limit import limiter
from phishjams.db.session import get_db
from phishjams.search.hybrid import hybrid_search, resolve_aliases

router = APIRouter()


class SearchFilters(BaseModel):
    """Search filter parameters."""

    year: int | None = None
    year_range: list[int] | None = Field(default=None, min_length=2, max_length=2)
    era: str | None = None
    song: str | None = None
    venue: str | None = None
    jamchart_only: bool = False
    has_recording: bool = False
    min_rating: float | None = None
    tags: list[str] | None = None
    doc_type: str | None = None


class SearchRequest(BaseModel):
    """Search request body."""

    query: str = Field(..., max_length=500)
    filters: SearchFilters = SearchFilters()
    limit: int = Field(10, ge=1, le=50)
    offset: int = Field(0, ge=0)


class SearchResult(BaseModel):
    """Individual search result."""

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


class SearchResponse(BaseModel):
    """Search response."""

    query: str
    resolved_query: str
    results: list[SearchResult]
    total: int
    limit: int
    offset: int


@router.post("/search", response_model=SearchResponse)
@limiter.limit("30/minute")
async def search(
    request: Request,
    body: SearchRequest,
    db: AsyncSession = Depends(get_db),  # noqa: B008
) -> SearchResponse:
    """Hybrid search over Phish performance and show documents."""
    # Resolve aliases for display
    resolved = await resolve_aliases(body.query, db)

    # Build filter dict
    filters = body.filters.model_dump(exclude_none=True)
    if not filters.get("jamchart_only"):
        filters.pop("jamchart_only", None)
    if not filters.get("has_recording"):
        filters.pop("has_recording", None)

    results = await hybrid_search(
        db=db,
        query=body.query,
        filters=filters,
        limit=body.limit,
        offset=body.offset,
    )

    return SearchResponse(
        query=body.query,
        resolved_query=resolved,
        results=[SearchResult(**r) for r in results],
        total=len(results),
        limit=body.limit,
        offset=body.offset,
    )


class SimilarRequest(BaseModel):
    """Request for "More Like This" similarity search."""

    document_id: str
    limit: int = Field(10, ge=1, le=50)


@router.post("/search/similar", response_model=SearchResponse)
@limiter.limit("30/minute")
async def similar(
    request: Request,
    body: SimilarRequest,
    db: AsyncSession = Depends(get_db),  # noqa: B008
) -> SearchResponse:
    """Find performances similar to a given document using embedding similarity."""
    # Get the embedding for the source document
    emb_result = await db.execute(
        text("""
            SELECT de.embedding, rd.title
            FROM document_embeddings de
            JOIN retrieval_documents rd ON rd.id = de.document_id
            WHERE de.document_id::text = :doc_id
        """),
        {"doc_id": body.document_id},
    )
    row = emb_result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")

    source_embedding = row[0]
    source_title = row[1]

    # Get the song name so we can exclude same-song results
    song_result = await db.execute(
        text("SELECT song_name FROM retrieval_documents WHERE id::text = :doc_id"),
        {"doc_id": body.document_id},
    )
    source_song = song_result.scalar_one_or_none()

    # Use sequential scan for filtered similarity — HNSW can't pre-filter on joined cols
    # This is slightly slower but necessary to exclude same-song results
    if source_song:
        await db.execute(text("SET LOCAL enable_indexscan = off"))
        results_sql = text("""
            SELECT rd.id::text, rd.doc_type, rd.title,
                   LEFT(rd.body, 300) as snippet, rd.show_date::text,
                   rd.song_name, rd.venue_name, rd.year, rd.era,
                   rd.is_jamchart, rd.duration, rd.tags,
                   rd.has_recording, rd.rating,
                   de.embedding <=> cast(:src_emb as vector) as distance
            FROM document_embeddings de
            JOIN retrieval_documents rd ON rd.id = de.document_id
            WHERE rd.song_name IS NOT NULL AND rd.song_name != :src_song
            ORDER BY distance
            LIMIT :lim
        """)
    else:
        results_sql = text("""
            SELECT rd.id::text, rd.doc_type, rd.title,
                   LEFT(rd.body, 300) as snippet, rd.show_date::text,
                   rd.song_name, rd.venue_name, rd.year, rd.era,
                   rd.is_jamchart, rd.duration, rd.tags,
                   rd.has_recording, rd.rating,
                   de.embedding <=> cast(:src_emb as vector) as distance
            FROM document_embeddings de
            JOIN retrieval_documents rd ON rd.id = de.document_id
            WHERE de.document_id::text != :doc_id
            ORDER BY de.embedding <=> cast(:src_emb as vector)
            LIMIT :lim
        """)

    # source_embedding may be a pgvector string or list — ensure it's a proper vector literal
    if isinstance(source_embedding, str):
        vec_str = source_embedding  # already in pgvector format
    else:
        vec_str = "[" + ",".join(str(x) for x in source_embedding) + "]"
    result = await db.execute(
        results_sql,
        {
            "src_emb": vec_str,
            "doc_id": body.document_id,
            "src_song": source_song or "",
            "lim": body.limit,
        },
    )

    results = []
    for r in result.all():
        results.append(
            SearchResult(
                id=r[0],
                doc_type=r[1],
                title=r[2],
                snippet=r[3] or "",
                show_date=r[4],
                song_name=r[5],
                venue=r[6],
                year=r[7],
                era=r[8],
                is_jamchart=r[9] or False,
                duration=r[10],
                tags=r[11],
                has_recording=r[12] or False,
                rating=r[13],
            )
        )

    return SearchResponse(
        query=f"Similar to: {source_title}",
        resolved_query=source_title,
        results=results,
        total=len(results),
        limit=body.limit,
        offset=0,
    )
