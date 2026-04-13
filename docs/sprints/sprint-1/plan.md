# Sprint 1 — Data Ingestion

> **Preceding sprint:** Sprint 0 (complete — repo, schema, migrations, API exploration)
> **Stories:** US-006 through US-011 (4 P0, 2 P1)
> **Sprint goal:** Ingest the entire Phish catalog from both APIs into the canonical schema with full provenance, rate limiting, and data quality validation.

---

## Sprint Goals

1. **Ingest 100% of Phish shows, setlists, songs, venues, and jam charts** from Phish.net API v5 into the canonical Postgres schema.
2. **Ingest recording metadata and Tagin' Project tags** from Phish.in, matched to Phish.net shows by date.
3. **Build production-grade ingestion infrastructure** — rate limiting, checkpoint/resume, idempotent upserts, and data quality validation.

---

## Key Learnings from Sprint 0 API Exploration

These discoveries from US-004/US-005 directly affect implementation:

| Discovery | Impact |
|-----------|--------|
| Transition is integer (1=stop, 2=segue, 3=transition, 4/5/6=end) with `trans_mark` | Build transition mapping function |
| `position` is show-global, not per-set | Must compute `position_in_set` per set during setlist parsing |
| No `/v5/tours` endpoint | Extract unique tours from show/setlist data (`tourid`, `tourname`, `tourwhen`) |
| No aggregate show rating | Compute from review scores after review ingestion |
| Kasvot Vaxt songs stored as originals with "Debut" footnotes | No special handling needed — they're already originals in the API |
| Big Cypress midnight set = just "Set 2" with 37 songs | Add `set_label = "Midnight Set"` for known festivals post-ingestion |
| Phish.in durations in milliseconds | Convert to seconds on ingestion |
| Phish.in track URLs: `https://phish.in/{date}/{slug}` | Build URL during ingestion and store in `performances.phishin_track_url` |
| Review `score` is helpfulness votes, not 1-5 rating | Store as-is; no 1-5 rating available |
| Show notes are HTML (`setlist_notes`) | Strip HTML tags during ingestion |
| `songs.abbr` field mostly empty | Confirms we need our own alias table (Sprint 2) |

---

## Selected Stories & Task Breakdowns

### US-010: Rate Limiting & Error Handling (build first — used by everything)

**Complexity:** Medium
**Dependencies:** US-001 (repo)
**Why first:** Every other story needs the rate-limited client.

| # | Task | Description | Est. |
|---|------|-------------|------|
| 10.1 | Implement TokenBucket | Async token bucket rate limiter (configurable req/sec) | M |
| 10.2 | Implement ExponentialBackoff | Backoff with jitter: base 2s, max 120s, max 5 retries | S |
| 10.3 | Implement CircuitBreaker | Opens after 5 failures/60s, half-open after 30s | M |
| 10.4 | Build RateLimitedClient | Wraps httpx.AsyncClient with bucket + backoff + breaker | M |
| 10.5 | Implement content_hash utility | `compute_content_hash(data)` → SHA-256 of sorted JSON | S |
| 10.6 | Implement checkpoint manager | Read/update `ingestion_checkpoints` table; resume from cursor | M |
| 10.7 | Implement progress logging | Log "ingested N/M records" at configurable intervals | S |
| 10.8 | Write tests for rate limiter | Token bucket timing, backoff sequences, circuit breaker states | M |
| 10.9 | Write tests for content hash | Deterministic hashing, volatile field exclusion | S |

**Definition of done:** `RateLimitedClient` tested and working. Checkpoint manager reads/writes checkpoints. Content hash is deterministic.

---

### US-006: Phish.net Show & Setlist Ingestion

**Complexity:** Large (biggest story of the sprint)
**Dependencies:** US-003, US-004, US-010

| # | Task | Description | Est. |
|---|------|-------------|------|
| 6.1 | Build Phish.net API client | Thin wrapper using RateLimitedClient; methods per endpoint | M |
| 6.2 | Implement venue ingestion | Fetch `/v5/venues`, normalize, upsert to `venues` table | M |
| 6.3 | Implement tour extraction | Extract unique tours from show data (no tours endpoint); upsert to `tours` | S |
| 6.4 | Implement show ingestion | Fetch `/v5/shows` paginated by year; normalize, compute era, upsert | L |
| 6.5 | Implement song ingestion | Fetch `/v5/songs`; normalize `is_cover` from artist field; upsert | M |
| 6.6 | Build transition mapper | Map API integer codes (1→",", 2→">", 3→"->", 4/5/6→null) | S |
| 6.7 | Build position_in_set calculator | Convert show-global position to per-set position | S |
| 6.8 | Implement setlist ingestion | Fetch `/v5/setlists/showdate/{date}` per show; parse into performances with transitions, gap, footnotes | L |
| 6.9 | Build HTML stripper for notes | Strip HTML tags from `setlist_notes` → `shows.show_notes` | S |
| 6.10 | Build setlist_raw generator | Construct human-readable setlist text from performance data | S |
| 6.11 | Create edge records for segues | When transition is `>` or `->`, create `segue_to` edge | M |
| 6.12 | Wire up CLI commands | `phishjams ingest phishnet --step {venues,shows,songs,setlists}` | M |
| 6.13 | Implement `phishjams ingest all` | Run all steps in dependency order with checkpoints | S |
| 6.14 | Spot-check landmark shows | Verify 12/31/95, 12/31/99, 8/17/97, 10/31/94, Baker's Dozen dates | M |
| 6.15 | Write ingestion tests | Test normalizers, transition mapper, position calculator with real API sample data | L |

**Definition of done:** All shows, venues, songs, tours, and setlists ingested. Re-running is idempotent. Landmark shows verified correct. Segue edges created.

---

### US-007: Phish.net Jam Chart & Notes Ingestion

**Complexity:** Medium
**Dependencies:** US-006

| # | Task | Description | Est. |
|---|------|-------------|------|
| 7.1 | Implement jamcharts ingestion | Fetch `/v5/jamcharts`; match to existing performances by `uniqueid`; set `is_jamchart=True` and `jamchart_description` | M |
| 7.2 | Implement show notes ingestion | Extract `setlist_notes` from show data (already fetched in US-006); create `notes` records with `note_type='show_note'` | S |
| 7.3 | Implement song notes ingestion | Extract `footnote` from setlist data; create `notes` records with `note_type='song_note'` for non-empty footnotes | S |
| 7.4 | Wire up CLI | `phishjams ingest phishnet --step jamcharts` and `--step notes` | S |
| 7.5 | Write tests | Verify jamchart matching, notes creation, HTML stripping | M |

**Note from API exploration:** The jamcharts endpoint returns full setlist rows with `isjamchart=1`. We already get `isjamchart` and `jamchart_description` inline with setlist data in US-006. Task 7.1 may be a validation/update pass rather than a separate fetch. The bulk jamcharts endpoint is useful for catching any performances missed in per-show setlist fetching.

**Definition of done:** All jam chart performances flagged. Show notes and song notes stored. Notes are HTML-stripped.

---

### US-008: Phish.net Review Ingestion

**Complexity:** Medium
**Dependencies:** US-006

| # | Task | Description | Est. |
|---|------|-------------|------|
| 8.1 | Implement review ingestion | Fetch `/v5/reviews/showid/{id}` per show; upsert to `reviews` table | M |
| 8.2 | Prioritize review fetching | Fetch reviews for jam-charted shows first, then remaining shows | S |
| 8.3 | Compute aggregate show rating | After review ingestion, update `shows.rating` with average review score and `shows.num_ratings` with count | S |
| 8.4 | Wire up CLI | `phishjams ingest phishnet --step reviews` | S |
| 8.5 | Write tests | Review parsing, rating aggregation | M |

**Note:** Reviews are fetched per-show (1 API call per show with reviews). With ~2000 shows at 1 req/sec, this is ~30-40 minutes. The checkpoint system handles resume if interrupted.

**Definition of done:** Reviews ingested for all shows (or at minimum all jam-charted shows). Show ratings computed.

---

### US-009: Phish.in Recording & Tag Ingestion

**Complexity:** Medium
**Dependencies:** US-003, US-005, US-006

| # | Task | Description | Est. |
|---|------|-------------|------|
| 9.1 | Build Phish.in API client | Thin wrapper using RateLimitedClient | S |
| 9.2 | Implement tag vocabulary ingestion | Fetch `/api/v2/tags`; upsert all 22 tags to `tags` table | S |
| 9.3 | Implement recording ingestion | Fetch show list from Phish.in; match to Phish.net shows by date; create `recordings` records | M |
| 9.4 | Implement track-level enrichment | For each matched show, extract track durations (ms→sec) and Phish.in track URLs; update `performances.duration` and `performances.phishin_track_url` | L |
| 9.5 | Implement performance tag ingestion | For each track, extract tags and create `performance_tags` join records | M |
| 9.6 | Handle unmatched shows | Log Phish.in shows that don't match a Phish.net show by date | S |
| 9.7 | Wire up CLI | `phishjams ingest phishin --step recordings` and `--step tags` | S |
| 9.8 | Write tests | Show matching, duration conversion, tag linking | M |

**Critical:** Track-to-performance matching (task 9.4) matches Phish.in tracks to Phish.net performances by show date + song slug/name. This may require fuzzy matching for song name differences between the two APIs.

**Definition of done:** Recordings linked to shows. Track durations and Phish.in URLs populated on performances. Tags linked to performances.

---

### US-011: Data Quality Validation

**Complexity:** Medium
**Dependencies:** US-006, US-009

| # | Task | Description | Est. |
|---|------|-------------|------|
| 11.1 | Implement validation framework | `phishjams validate` command; rule runner that reports PASS/WARN/ERROR per rule | M |
| 11.2 | Rule 1: Shows have performances | `shows LEFT JOIN performances WHERE performances.id IS NULL` | S |
| 11.3 | Rule 2: Performances have songs | `performances WHERE song_id IS NULL` | S |
| 11.4 | Rule 3: No orphaned venues/tours | LEFT JOIN check for venues and tours with no shows | S |
| 11.5 | Rule 4: Date format and range | All `show_date` between 1983-01-01 and today | S |
| 11.6 | Rule 5: No unexpected date duplicates | `GROUP BY show_date HAVING COUNT(*) > 1` minus known exceptions | S |
| 11.7 | Rule 6: Sequential set/position | Per-show check that set numbers and positions are sequential | M |
| 11.8 | Rule 7: Provenance populated | NULL check on `source_system`, `content_hash` for all source tables | S |
| 11.9 | Rule 8: Jamchart references valid | `performances WHERE is_jamchart AND id NOT IN valid set` | S |
| 11.10 | Rule 9: Landmark show spot-check | Verify specific landmark shows exist with correct setlists | M |
| 11.11 | Rule 10: Halloween costume metadata | Verify 10/31 shows have correct set_label and song data | S |
| 11.12 | Document known edge cases | Festival sets, multi-night runs, expected anomalies | S |
| 11.13 | Write validation tests | Test each rule with known-good and known-bad data | M |

**Definition of done:** `phishjams validate` runs all rules and produces a clear report. ERRORs block pipeline. WARNs are logged. Edge cases documented.

---

## Dependencies & Ordering

```
US-010 (Rate Limiting) ← build first, everything depends on it
  │
  ├──> US-006 (Shows & Setlists) ← biggest story, start right after US-010
  │      │
  │      ├──> US-007 (Jam Charts & Notes)
  │      ├──> US-008 (Reviews)
  │      └──> US-009 (Phish.in Recordings & Tags)
  │             │
  │             v
  └──────> US-011 (Data Quality Validation) ← runs after all ingestion
```

**Execution order:**
1. **US-010** — rate limiting, content hash, checkpoint manager
2. **US-006** — shows, venues, songs, tours, setlists (the big one)
3. **US-007 + US-008 + US-009** — can run in parallel once US-006 is done
4. **US-011** — validation after all ingestion completes

**First full ingestion run:** After all stories are implemented, run `phishjams ingest all` end-to-end. Expected time: ~5-6 hours at 1 req/sec. This is the sprint's integration test.

---

## Risks

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Phish.net API rate limits hit during bulk ingestion | Medium | Delays ingestion | Conservative 1 req/sec + backoff. Checkpoint resume handles interruptions. |
| Song name mismatch between Phish.net and Phish.in | High | Broken track→performance linking | Fuzzy matching + normalization. Log unmatched tracks for manual review. |
| Review ingestion takes very long (2000 API calls) | High | Sprint time pressure | Prioritize jam-charted shows first. Remainder can continue into Sprint 2. |
| Halloween costume sets need special handling | Medium | Data incorrectness | Kasvot Vaxt is straightforward (they're originals). Real covers (10/31/96 Remain in Light) need `set_label` + `is_cover` on songs. |
| Big Cypress / festival sets don't match standard structure | Low | Missing set labels | Post-ingestion enrichment pass to add `set_label` for known festivals. |
| API key gets rate-limited or revoked | Low | Blocks all Phish.net work | Respectful rate limiting from day 1. Have API key description documented. |

---

## Definition of Done — Sprint 1

Sprint 1 is complete when:

- [ ] Rate-limited client with token bucket, backoff, and circuit breaker — tested
- [ ] Content hash utility — deterministic, tested
- [ ] Checkpoint/resume system — tested
- [ ] All Phish.net venues ingested (~500)
- [ ] All Phish.net tours extracted and stored (~80)
- [ ] All Phish.net shows ingested (~2,050) with correct era mapping
- [ ] All Phish.net songs ingested (~975) with cover/original classification
- [ ] All setlists parsed into performances with correct set_number, position_in_set, transitions, gap, footnotes
- [ ] Segue edges created for all `>` and `->` transitions
- [ ] All jam chart performances flagged with descriptions
- [ ] Show notes and song notes stored (HTML-stripped)
- [ ] Reviews ingested (at minimum for all jam-charted shows)
- [ ] Show ratings computed from review data
- [ ] Phish.in recordings matched to shows by date
- [ ] Track durations (converted from ms) and Phish.in URLs populated on performances
- [ ] Tagin' Project tags ingested and linked to performances
- [ ] `phishjams validate` passes with no ERRORs
- [ ] Landmark shows spot-checked for correctness
- [ ] All ingestion re-runnable (idempotent upserts)
- [ ] Full pipeline runs via `phishjams ingest all`

---

## Testing Strategy

### Unit Tests
- Transition mapper: integer codes → symbols
- Position-in-set calculator: show-global → per-set
- Content hash: deterministic, excludes volatile fields
- HTML stripper: converts Phish.net notes to plain text
- Duration converter: Phish.in ms → seconds
- Era mapping: (already tested in Sprint 0)

### Integration Tests
- Rate limiter: token bucket timing, backoff sequences, circuit breaker states
- Checkpoint manager: create, resume, complete lifecycle
- Normalizers: parse real API sample responses → canonical model instances
- Upsert: verify idempotency (same data → no-op, changed data → update)

### End-to-End Validation
- `phishjams ingest all` → `phishjams validate` → all rules pass
- Spot-check landmark shows against Phish.net website
- Count verification: shows, songs, venues, performances match expected ranges
