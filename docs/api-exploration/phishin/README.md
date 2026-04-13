# Phish.in API v2 — Exploration Notes

> Explored: 2026-04-12
> Authentication: None required

## Base URL

```
Base URL: https://phish.in/api/v2/
Auth: None
Headers: Accept: application/json
Response: JSON object (structure varies by endpoint)
```

## Endpoints

### GET /api/v2/shows/{date}
Returns detailed show data including tracks, tags, and venue.

**Key fields:**
- `id` — Phish.in show ID (integer)
- `date` — YYYY-MM-DD
- `duration` — total show duration in milliseconds
- `venue_name`, `tour_name`
- `venue` — nested object with slug, name, latitude, longitude, city, state, country
- `likes_count`
- `tags` — show-level tags (array)
- `tracks` — full track listing (array, see below)
- `taper_notes` — recording source info
- `album_zip_url` — download link for full show
- `cover_art_urls` — large/medium/small artwork

### Track Objects (within show response)
Each track in the `tracks` array:

- `id` — track ID
- `slug` — URL-safe song name
- `title` — song name
- `position` — position in show (1-indexed)
- `duration` — track duration in milliseconds
- `set_name` — "Set 1", "Set 2", "Set 3", "Encore", "Encore 2"
- `mp3_url` — direct MP3 URL for playback
- `waveform_image_url` — waveform visualization
- `likes_count`
- `tags` — per-track tags (array of tag objects with name, description, color, notes, starts_at_second, ends_at_second)
- `show_date` — parent show date
- `jam_starts_at_second` — timestamp where the jam starts (often null)
- `exclude_from_stats` — boolean

**Track URL for "Listen" links:** `https://phish.in/{date}/{slug}` (e.g., `https://phish.in/1997-11-17/tweezer`)

### GET /api/v2/tags
Returns the full Tagin' Project tag vocabulary.

**22 tags total:**

| Tag | Description |
|-----|-------------|
| A Cappella | Sung without accompaniment |
| Acoustic | Played on acoustic instruments |
| Alt Lyric | Atypical lyric or keyword variant |
| Alt Rig | Band member using atypical gear |
| Alt Version | Variation on a song's basic elements |
| Audience | Contribution from audience during performance |
| Banter | Spoken interaction between band members or audience |
| Bustout | First performance of a song in at least 100 shows |
| Costume | Musical costume sequence |
| CUT | Cut or glitch in recording |
| Debut | First live performance (cover or original) |
| Gamehendge | Live performance of The Story of Gamehendge |
| Guest | Other artists joining the band |
| Jamcharts | Phish.net Jam Charts selections |
| Lore | Physical/theatrical elements, props, costumes, skits |
| Narration | Spoken word conveying narrative content |
| RMSTR | Remastered audio |
| SBD | Soundboard recording |
| Signal | Secret Language invocation |
| Tease | Transient musical reference |
| Tease (Song) | *(if separate from Tease)* |
| *(other)* | *(check full response for any additional tags)* |

**Note:** Tags on tracks include `starts_at_second` and `ends_at_second` for time-stamped annotations, plus `notes` for descriptive text (e.g., jam chart descriptions). The `Jamcharts` tag carries the Phish.net jam chart description as its `notes` field.

### GET /api/v2/songs
Returns the full song catalog.

### GET /api/v2/shows (paginated)
Returns paginated show listing.

## Key Observations

### Show Matching
- Phish.in shows are identified by date (`YYYY-MM-DD`)
- Matches Phish.net shows by exact date
- Both APIs use the same date format
- Some shows may exist in one API but not the other (e.g., very early shows without recordings)

### Track-Level URLs
Direct links to specific tracks: `https://phish.in/{date}/{slug}`
- Example: `https://phish.in/1997-11-17/tweezer`
- These can be used for "Listen on Phish.in" links in search result cards

### Durations
- Track durations are in **milliseconds** (not seconds)
- Show duration is also in milliseconds
- Convert: `duration_ms / 1000` for seconds, `/ 60000` for minutes

### Set Names
Phish.in uses human-readable set names:
- "Set 1", "Set 2", "Set 3", "Encore", "Encore 2"
- These map to our `set_number`: 1, 2, 3, 4, 5
- Useful for `set_label` column

### Venue Coordinates
Phish.in provides `latitude` and `longitude` on venue objects — **Phish.net does not**. Use Phish.in as the source for venue coordinates.

### Tag Structure on Tracks
Tags on tracks have rich metadata:
```json
{
    "name": "Jamcharts",
    "description": "Phish.net Jam Charts selections",
    "color": "#888888",
    "priority": 4,
    "notes": "Very popular version...",
    "starts_at_second": null,
    "ends_at_second": null,
    "transcript": null
}
```

The `notes` field often contains the jam chart description. The `starts_at_second`/`ends_at_second` fields enable time-stamped tagging (valuable for Phase 2 jam segment work).

## Field Mapping: Phish.in → Canonical Schema

### recordings
| API Field | Schema Column | Notes |
|-----------|--------------|-------|
| id | phishin_id | |
| date | show_id (FK) | Match by date to Phish.net show |
| duration | duration_seconds | Convert from ms |
| tracks.length | num_tracks | |
| taper_notes | (informational) | Source description |
| (inferred) | source_type | From taper_notes |
| (derived) | phishin_url | `https://phish.in/{date}` |
| (computed) | is_default | First/only recording per show |

### performances (track-level data)
| API Field | Schema Column | Notes |
|-----------|--------------|-------|
| tracks[].duration | duration | Convert from ms to seconds |
| tracks[].slug | (part of) phishin_track_url | `https://phish.in/{date}/{slug}` |
| tracks[].set_name | set_label | Human-readable set name |

### tags + performance_tags
| API Field | Schema Column | Notes |
|-----------|--------------|-------|
| tags[].name | tags.name | |
| tags[].description | tags.description | |
| tags[].color | (not stored) | UI-only |
| tags[].priority | (not stored) | UI-only |
| track.tags[] | performance_tags join | Link performance to tag |

### venues (coordinate enrichment)
| API Field | Schema Column | Notes |
|-----------|--------------|-------|
| venue.latitude | venues.latitude | |
| venue.longitude | venues.longitude | |

## Licensing / Terms

- Phish.in describes itself as "a legal, live audio Phish archive"
- Recordings are audience-sourced with taper permission
- API is public with no authentication required
- No explicit rate limit documentation found
- Reasonable to store metadata (track titles, durations, tags, URLs)
- We link TO Phish.in for playback — we do not host or redistribute audio
- `rights_class` for all Phish.in data: `api_authorized`

## Sample Responses Saved

- `show-1997-11-17.json` — full show with tracks and tags
- `tags.json` — full Tagin' Project vocabulary
