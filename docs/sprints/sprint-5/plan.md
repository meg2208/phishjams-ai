# Sprint 5 — Exploration Features

> **Preceding sprint:** Sprint 4 (complete — vibe classification, review enrichment, re-embedding)
> **Stories:** US-031, US-032, US-033, US-036
> **Sprint goal:** Give fans tools to explore the catalog beyond search — bustouts, jam suites, positional queries, and similarity discovery.
> **Status:** Complete

---

## Sprint Scope

Four stories from the Phase 2 backlog, plus post-sprint hardening work (CI enforcement, security, tag-based queries).

**Descoped:** US-034 (Guest Sit-In Search, P2) and US-035 ("Start Here" Guided Discovery, P1) were not picked up this sprint.

---

## Stories Delivered

### US-031 — Song Gap / Bustout Tracking (P0)

**Commit:** `2a95e7f`

- "Bustout" keyword in queries triggers `min_gap=50` filter
- Results sorted by gap size (longest gaps first)
- Leverages existing `show_gap` data on performances

### US-032 — Multi-Song Jam Vehicles / Suites (P1)

**Commit:** `a31a3d2`

- 8 known jam suites defined (Mike's Groove, Forbin > Mockingbird, etc.)
- "Best Mike's Groove" searches Mike's Song with jam chart filter
- Suite names detected in query understanding layer

### US-033 — Positional / Setlist Structure Queries (P1)

**Commit:** `a31a3d2`

- Parses positional terms: opener, closer, opened, closed, first/last song
- Set filters: first set, second set, set 1/2/3, encore
- Combined queries: "second set opener", "first set closer 1997"
- Closer detection via subquery (max position in set)

### US-036 — "More Like This" Similarity Search (P1)

**Commit:** `2a95e7f`

- `POST /api/search/similar` endpoint
- Uses source document's embedding as query vector (dense-only)
- Excludes source doc, returns performances with similar vibes/style
- "More Like This" button on every search result card
- Frontend handles `?similar=` URL parameter

**Follow-up polish (post-initial commit):**
- Fixed to show different songs with similar vibes, not same-song results (`ca05afa`)
- Added header with context on similarity results page (`139029b`)
- Improved header readability, added vibe tags display (`5f87ef2`)
- Fixed listen links to use track-level Phish.in URLs for auto-play (`10ee267`)
- Added pointer cursor to More Like This button (`0251889`)

---

## Post-Sprint Work (after `a31a3d2`)

Work continued after the sprint was marked complete, focused on hardening and a new feature area:

### CI & Quality Enforcement
- `scripts/check.sh` — local CI mirror script (`f8d7a21`)
- Pre-push hook enforcement (`f8d7a21`)
- Quality gates added to CLAUDE.md (`f8d7a21`)
- Frontend TypeScript and lint fixes (`a5791d7`, `b6d72d4`)
- vitest `--passWithNoTests` flag (`2788136`)

### Security Hardening
- Rate limiting with slowapi (`0be68fc`)
- Deployment security measures (`6e06f6f`)

### Tag-Based Queries (Tweezerfest)
- Tag qualifying shows + route bare query to tag filter (`5443134`)
- `nickname_lookup.tag` column refactor — makes `/ask` handler generic (`5ba7c27`)
- Rank-bias confident shows via tiered body augmentation (`38f6876`)

### Roadmap
- Updated roadmap to reflect actual progress through Phase 2 (`24b796c`)

---

## Files Changed (sprint stories only)

| File | Stories |
|------|---------|
| `backend/phishjams/ai/query_understanding.py` | US-031, US-032, US-033 |
| `backend/phishjams/api/routes/search.py` | US-031, US-036 |
| `backend/phishjams/search/hybrid.py` | US-031, US-033 |
| `frontend/src/app/search/page.tsx` | US-036 |
| `frontend/src/components/result-card.tsx` | US-036 |
| `frontend/src/lib/api.ts` | US-036 |

---

## Retrospective Notes

- Sprint shipped without a plan doc — this plan was written retroactively from git history.
- All four stories were backend-light, layering onto the existing query understanding and search infrastructure built in Sprints 2-4.
- "More Like This" required the most iteration — 5 follow-up commits to get the UX right.
- Post-sprint work (CI enforcement, security, Tweezerfest) was significant but unplanned. Consider capturing this kind of work in sprint scope going forward.
