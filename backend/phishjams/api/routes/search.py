"""Search API endpoint."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from phishjams.db.session import get_db
from phishjams.search.hybrid import hybrid_search, resolve_aliases

router = APIRouter()


class SearchFilters(BaseModel):
    """Search filter parameters."""

    year: int | None = None
    year_range: list[int] | None = Field(None, min_length=2, max_length=2)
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

    query: str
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
async def search(request: SearchRequest, db: AsyncSession = Depends(get_db)) -> SearchResponse:  # noqa: B008
    """Hybrid search over Phish performance and show documents."""
    # Resolve aliases for display
    resolved = await resolve_aliases(request.query, db)

    # Build filter dict
    filters = request.filters.model_dump(exclude_none=True)
    if not filters.get("jamchart_only"):
        filters.pop("jamchart_only", None)
    if not filters.get("has_recording"):
        filters.pop("has_recording", None)

    results = await hybrid_search(
        db=db,
        query=request.query,
        filters=filters,
        limit=request.limit,
        offset=request.offset,
    )

    return SearchResponse(
        query=request.query,
        resolved_query=resolved,
        results=[SearchResult(**r) for r in results],
        total=len(results),
        limit=request.limit,
        offset=request.offset,
    )
