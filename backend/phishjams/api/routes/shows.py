"""Show detail API endpoint."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from phishjams.db.session import get_db
from phishjams.models.performances import Performance
from phishjams.models.recordings import Recording
from phishjams.models.shows import Show
from phishjams.models.songs import Song
from phishjams.models.venues import Venue

router = APIRouter()


class SongInSetlist(BaseModel):
    """A single song in a setlist."""

    song_name: str
    position: int
    duration: int | None = None
    duration_formatted: str | None = None
    transition_in: str | None = None
    transition_out: str | None = None
    is_jamchart: bool = False
    jamchart_description: str | None = None
    gap: int | None = None
    is_debut: bool = False
    tags: list[str] = []
    phishin_track_url: str | None = None
    footnote: str | None = None


class SetlistSet(BaseModel):
    """A set within a show."""

    set_number: int
    set_label: str
    songs: list[SongInSetlist]


class RecordingInfo(BaseModel):
    """Recording metadata."""

    source_type: str | None = None
    phishin_url: str | None = None
    duration_seconds: int | None = None


class ShowDetail(BaseModel):
    """Full show detail response."""

    show_date: str
    venue: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    tour: str | None = None
    era: str
    rating: float | None = None
    num_ratings: int = 0
    show_notes: str | None = None
    setlist: list[SetlistSet]
    recordings: list[RecordingInfo]


SET_LABELS = {
    1: "Set 1",
    2: "Set 2",
    3: "Set 3",
    4: "Set 4",
    5: "Set 5",
    10: "Encore",
    11: "Encore 2",
    12: "Encore 3",
}


def _format_duration(seconds: int | None) -> str | None:
    if not seconds:
        return None
    m = seconds // 60
    s = seconds % 60
    return f"{m}:{s:02d}"


@router.get("/shows/{date}", response_model=ShowDetail)
async def get_show(date: str, db: AsyncSession = Depends(get_db)) -> ShowDetail:  # noqa: B008
    """Get full show detail by date (YYYY-MM-DD)."""
    from datetime import date as date_type

    try:
        show_date = date_type.fromisoformat(date)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=f"Invalid date format: {date}") from err

    # Find show
    result = await db.execute(
        select(Show, Venue.name, Venue.city, Venue.state, Venue.country)
        .outerjoin(Venue, Show.venue_id == Venue.id)
        .where(Show.show_date == show_date)
        .limit(1)
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail=f"No show found for {date}")

    show = row[0]
    venue_name, city, state, country = row[1], row[2], row[3], row[4]

    # Get tour name
    tour_name = None
    if show.tour_id:
        from phishjams.models.tours import Tour

        tour_result = await db.execute(select(Tour.name).where(Tour.id == show.tour_id))
        tour_name = tour_result.scalar_one_or_none()

    # Get performances with songs and tags
    perf_result = await db.execute(
        select(Performance, Song.name.label("song_name"))
        .join(Song, Performance.song_id == Song.id)
        .where(Performance.show_id == show.id)
        .order_by(Performance.set_number, Performance.position_in_set)
    )
    performances = perf_result.all()

    # Get tags for all performances in this show
    tag_sql = text("""
        SELECT pt.performance_id::text, t.name
        FROM performance_tags pt
        JOIN tags t ON pt.tag_id = t.id
        JOIN performances p ON pt.performance_id = p.id
        WHERE p.show_id = cast(:show_id as uuid)
    """)
    tag_result = await db.execute(tag_sql, {"show_id": str(show.id)})
    tags_by_perf: dict[str, list[str]] = {}
    for perf_id, tag_name in tag_result.all():
        tags_by_perf.setdefault(perf_id, []).append(tag_name)

    # Build setlist grouped by set
    sets_dict: dict[int, list[SongInSetlist]] = {}
    for perf, song_name in performances:
        set_num = perf.set_number
        if set_num not in sets_dict:
            sets_dict[set_num] = []

        perf_tags = tags_by_perf.get(str(perf.id), [])

        sets_dict[set_num].append(
            SongInSetlist(
                song_name=song_name,
                position=perf.position_in_set,
                duration=perf.duration,
                duration_formatted=_format_duration(perf.duration),
                transition_in=perf.transition_in,
                transition_out=perf.transition_out,
                is_jamchart=perf.is_jamchart,
                jamchart_description=perf.jamchart_description,
                gap=perf.gap,
                is_debut=perf.is_debut,
                tags=perf_tags,
                phishin_track_url=perf.phishin_track_url,
                footnote=perf.footnote,
            )
        )

    setlist = [
        SetlistSet(
            set_number=set_num,
            set_label=SET_LABELS.get(set_num, f"Set {set_num}"),
            songs=songs,
        )
        for set_num, songs in sorted(sets_dict.items())
    ]

    # Get recordings
    rec_result = await db.execute(select(Recording).where(Recording.show_id == show.id))
    recordings = [
        RecordingInfo(
            source_type=r.source_type,
            phishin_url=r.phishin_url,
            duration_seconds=r.duration_seconds,
        )
        for r in rec_result.scalars().all()
    ]

    return ShowDetail(
        show_date=date,
        venue=venue_name,
        city=city,
        state=state,
        country=country,
        tour=tour_name,
        era=show.era,
        rating=show.rating,
        num_ratings=show.num_ratings,
        show_notes=show.show_notes,
        setlist=setlist,
        recordings=recordings,
    )
