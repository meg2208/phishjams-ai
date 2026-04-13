# Phish.net API v5 — Exploration Notes

> Explored: 2026-04-12
> API Key: Provisioned, stored in backend/.env

## Base URL & Authentication

```
Base URL: https://api.phish.net/v5/
Auth: API key passed as `apikey` query parameter
Response: JSON with { error: bool, error_message: string, data: [...] }
```

## Endpoints

### GET /v5/shows/showdate/{date}.json
Returns show metadata for a specific date.

**Key fields:**
- `showid` — unique show ID (integer)
- `showdate` — YYYY-MM-DD format
- `venueid`, `venue`, `city`, `state`, `country`
- `tourid`, `tour_name`
- `setlist_notes` — HTML-formatted show notes
- `showyear`, `showmonth`, `showday`

**Notes:** No `rating` field on shows endpoint. Reviews have individual scores.

### GET /v5/setlists/showdate/{date}.json
Returns per-song setlist data. **This is the richest endpoint** — one row per song performance.

**Key fields per row:**
- `showid`, `showdate`, `uniqueid` (performance ID)
- `songid`, `song`, `nickname`, `slug`, `is_original`
- `set` — "1", "2", "3", "e" (encore), "e2" (2nd encore)
- `position` — position within the SHOW (not the set)
- `transition` — integer code for transition type
- `trans_mark` — display string for the transition
- `isjamchart`, `jamchart_description` — jam chart data inline!
- `gap` — shows since the song was last played
- `footnote` — performance-specific notes (teases, debuts, guests)
- `tracktime` — often empty, sometimes has duration
- `isjam`, `isreprise`
- Venue and tour data are denormalized on every row

### Transition Encoding (CRITICAL)

| `transition` | `trans_mark` | Meaning |
|-------------|-------------|---------|
| 1 | `, ` | Pause (standard stop between songs) |
| 2 | ` > ` | Segue (connected without pause) |
| 3 | ` -> ` | Transition (brief pause, then connected) |
| 4 | `` | End of set (last song in set) |
| 5 | `` | End of set (last song, alternate?) |
| 6 | `` | End of show (last song of encore/show) |

**NOTE:** `transition` is the transition TO THE NEXT song. Trans_mark 4/5/6 are empty because there is no next song in the set/show.

### GET /v5/songs.json
Returns all songs (975 total).

**Key fields:**
- `songid`, `song`, `slug`, `abbr` (often empty)
- `artist` — original artist for covers, "Phish" for originals
- `debut`, `last_played` — dates
- `times_played`, `gap`
- `is_original` not present — infer from `artist` field

### GET /v5/venues.json
Returns all venues (~500+).

**Key fields:**
- `venueid`, `venuename`, `city`, `state`, `country`
- `alias` — links to another venue ID if this is an alias/renamed venue
- `short_name`, `venuenotes`

**NOTE:** No latitude/longitude. Will need geocoding or Phish.in venue data for coordinates.

### GET /v5/jamcharts.json
Returns ALL jam chart entries (5,170 total). Each entry is a full setlist row with `isjamchart=1`.

**Same format as setlists endpoint.** This is effectively "all setlist rows where isjamchart=1" across all shows.

### GET /v5/reviews/showid/{showid}.json
Returns reviews for a specific show.

**Key fields:**
- `reviewid`, `uid`, `username`
- `review_text` — full review body
- `posted_at` — timestamp
- `score` — numeric score (seems to be an aggregate/vote count, not a 1-5 rating)
- Show metadata denormalized

### Tours Endpoint
`GET /v5/tours.json` returns "Invalid Table" — may not be a valid endpoint. Tour data is available denormalized on setlist/show rows (`tourid`, `tourname`, `tourwhen`). We can extract unique tours from show data.

## Edge Cases & Observations

### Halloween Costumes (10/31/2018 — Kasvot Vaxt)
- Costume set songs are stored as **Phish originals** (`is_original=1`)
- Song names are the Kasvot Vaxt fictional names (e.g., "Turtle in the Clouds")
- All marked "Debut." in `footnote`
- Costume set is just `set=2` — no special set identifier from the API
- Show notes (in setlist_notes) describe the costume concept

### Big Cypress (12/31/1999)
- The epic midnight set is just `set=2` with 37 songs
- No special "midnight set" label from the API
- Position is sequential across the entire show (1-51), NOT per-set
- We need to add `set_label` ourselves for non-standard sets

### Transition values
- `position` is show-global, not set-relative. We compute `position_in_set` ourselves.
- `trans_mark` includes spaces (` > `, ` -> `, `, `). Strip when storing.
- End-of-set transitions (4, 5, 6) have empty trans_mark.

### Song abbreviations
- The `abbr` field on songs is almost always empty. We maintain our own alias table.
- The `nickname` field on setlist rows sometimes differs from `song` (e.g., "Makisupa" vs "Makisupa Policeman")

### No rating aggregation
- Shows don't have an aggregate rating field. We'll compute from review scores.
- Review `score` appears to be a helpfulness/vote count, not a 1-5 star rating.

### Show notes are HTML
- `setlist_notes` and `setlistnotes` contain HTML entities and tags. Need HTML-to-text conversion during ingestion.

## Field Mapping: Phish.net → Canonical Schema

### shows
| API Field | Schema Column | Notes |
|-----------|--------------|-------|
| showid | source_entity_id | |
| showdate | show_date | |
| venueid | venue_id (FK) | Lookup by source_entity_id |
| tourid | tour_id (FK) | Lookup by source_entity_id |
| showyear | year | |
| (computed) | era | compute_era(show_date) |
| setlist_notes | show_notes | Strip HTML |
| (from setlist) | setlist_raw | Build from setlist data |
| (computed) | rating | Aggregate from reviews |

### performances (from setlists endpoint)
| API Field | Schema Column | Notes |
|-----------|--------------|-------|
| uniqueid | source_entity_id | |
| showid | show_id (FK) | |
| songid | song_id (FK) | |
| set | set_number | Map: "1"→1, "2"→2, "3"→3, "e"→4, "e2"→5 |
| position | (not directly) | API position is show-global; compute position_in_set per set |
| transition | transition_out | Map: 1→",", 2→">", 3→"->", 4/5/6→null |
| (prev row trans) | transition_in | Transition from previous song |
| isjamchart | is_jamchart | |
| jamchart_description | jamchart_description | |
| footnote | footnote | |
| gap | gap | |
| tracktime | duration | Often empty; prefer Phish.in track durations |

### songs
| API Field | Schema Column | Notes |
|-----------|--------------|-------|
| songid | source_entity_id | |
| song | name | |
| slug | slug | |
| artist | original_artist | If not "Phish" |
| (computed) | is_cover | True if artist != "Phish" |
| debut | debut_date | |
| last_played | last_played_date | |
| times_played | times_played | |

### venues
| API Field | Schema Column | Notes |
|-----------|--------------|-------|
| venueid | source_entity_id | |
| venuename | name | |
| city | city | |
| state | state | |
| country | country | |
| (need geocoding) | latitude, longitude | Not available from Phish.net; use Phish.in |

## Rate Limits

- Not documented in API response headers
- Conservative approach: 1 request/second with token bucket
- Observed: No throttling at moderate request rates during exploration
- Plan: Respect 1 req/sec and implement exponential backoff on 429/5xx

## Sample Responses Saved

- `show-1997-11-17.json` — show endpoint
- `setlist-1997-11-17.json` — setlist (Denver, landmark Fall 97 show)
- `setlist-1995-12-31.json` — NYE MSG
- `setlist-1999-12-31.json` — Big Cypress
- `setlist-2018-10-31.json` — Halloween Kasvot Vaxt
