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

### Mobile / UX Polish (session of 2026-04-18/19)
- AI Answer now renders full Markdown via `react-markdown`: headers, bullet/numbered lists, blockquotes, code spans, styled inline via the `components` prop (no dependency on `@tailwindcss/typography`). Citation markers `[N]` are rewritten to markdown links `[N](#result-N)` *before* parsing so they flow through the standard pipeline.
- Search bar converted from `<input>` to auto-growing `<textarea>` — long queries now wrap to multiple lines on mobile instead of running underneath the Search button. Enter still submits; Shift+Enter inserts a newline.
- Added right padding (`pr-28`/`pr-20`) to reserve space for the absolute-positioned Search button so neither the placeholder nor typed text hides under it on narrow viewports.
- Placeholder shortened to `'Try "best Ghost 1997"'` so it fits the squeezed header search bar on mobile.
- Resubmit nonce: clicking Search with the same query now appends `&r=<timestamp>` to force the results effect to refetch; fresh-query URLs stay clean. Fixes a latent "click Search and nothing happens" bug on the results page.
- AI Answer: `max_tokens` raised 1024 → 4096 so answers no longer cut off mid-sentence.

### Backend Observability — phase-timer primitive
- New `phishjams/api/timing.py`: `phase(name)` context manager that logs `phase=<name> elapsed_ms=<N>` at INFO.
- Instrumented the full `/ask` pipeline: `parse_query`, `resolve_nickname`, `resolve_aliases`, `hybrid_search` (with sub-phases `embed_query`, `dense_sql`, `sparse_sql`, `fetch_candidates`, `rerank`), `rehydrate_bodies`, `generate_answer` (with per-attempt `answer_call[<model>]`).
- Added `logging.basicConfig(level=INFO)` in `api/app.py` so application loggers actually surface (uvicorn's default config was silencing them).
- First use: profiled a 28-second `/ask` and found Claude Opus 4.7 was 93% of latency (~26s). Motivated the multi-provider work below.

### Multi-Provider Answer + User-Selectable Model
- Renamed `CLAUDE_MODEL` → `ANSWER_MODEL` (config + `.env.example`). The name is now provider-agnostic — model prefix determines the provider (`gpt-*` → OpenAI, `claude-*` → Anthropic).
- Refactored `ai/answer.py` around two pure helpers: `_build_request(model, user_msg)` returns `(url, headers, payload)`; `_parse_response(model, data)` returns `(text, input_tokens, output_tokens)`. The retry loop is provider-agnostic.
- Default model is now `gpt-5.4-mini` (benchmarked at ~5s/call vs Opus's ~26s on the same payload — roughly 4× faster end-to-end).
- Cross-provider fallback retained: any primary model falls back to `claude-haiku-4-5` if it exhausts retries, giving provider diversity on the critical path.
- Opus 4.7 specifically: `temperature` is omitted (the API rejects it). `temperature=0.3` applied to all other Claude models. OpenAI path omits temperature entirely.
- 4xx response bodies from both providers are now logged (previously we only saw HTTP status; a 400 "temperature is deprecated" went undiagnosed for a session).
- `AskRequest.model: str | None` added; validated against `ALLOWED_MODELS` at the route (returns 400 with the allowlist on mismatch).
- Frontend: new `ModelSelector` component (localStorage-persisted, five models — `gpt-5.4-mini`, `claude-haiku-4-5`, `claude-sonnet-4`, `gemini-2.5-flash`, `claude-opus-4-7`). Mounted at the top of the search results area and below the homepage example chips. Model change applies to the next search (the resubmit-nonce trick makes same-query clicks re-run with the new model cleanly). Allowlist is duplicated client- and server-side with a comment on each noting the sync requirement.
- Third provider: **Google Gemini 2.5 Flash** added as the first test that the prefix-dispatch abstraction generalizes beyond the two providers it was designed for. Uses `x-goog-api-key` header auth (not the `?key=` URL param form) to keep keys out of logged URLs. Requires `GEMINI_API_KEY`; when unset, `/ask` returns HTTP 503 with a clear message at the route boundary. End-to-end latency ~10s — slower than GPT-5.4-mini (~5s) and Haiku (~7s), but gives provider diversity.
- Cross-provider fallback correctness fix: non-transient errors (4xx from any provider, `ValueError` from Gemini's empty-parts safety-filter case) now break the attempt loop cleanly so the outer model loop can fall through to Claude Haiku, rather than escaping as an uncaught exception that turned into `ai_unavailable`. The Haiku fallback was always in the code but only triggered on transient 429/5xx errors until now.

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
