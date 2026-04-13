# Sprint 3 — AI Answer Service & Frontend MVP

> **Preceding sprint:** Sprint 2 (complete — 42K docs embedded, search API working)
> **Stories:** US-019, US-020, US-021, US-022, US-023, US-024, US-025, US-026, US-027, US-028, US-030
> **Sprint goal:** Add AI-powered answers with citations on top of search, and ship a working frontend.

---

## Sprint Goals

1. **AI answer generation** — Claude Sonnet reads search results and writes grounded answers with citations
2. **Query understanding** — parse dates, extract entities, resolve nicknames
3. **Frontend MVP** — Next.js search interface with AI answers, filters, and show detail pages

---

## CEO Conditions (from Phase 1 sign-off)

- US-017 bumped to P0 — DONE in Sprint 2
- US-025 bumped to P0 — show detail page this sprint
- Sprint 3 must define "core shippable" vs deferrable
- 15 day-one test queries: at least 11/15 must return credible results
- LLM hallucination testing mandatory

## Core Shippable (must ship)

| Story | What |
|-------|------|
| US-019 | Query understanding (date parsing, entity extraction) |
| US-021 | Grounded answer generation with citations (Claude Sonnet) |
| US-022 | Frontend search interface |
| US-023 | AI answer display with clickable citations |
| US-025 | Show detail page (SSR) |
| US-026 | Empty results & error handling |

## Can Defer if Sprint Runs Hot

| Story | What |
|-------|------|
| US-020 | Cohere reranking (search works without it) |
| US-024 | Filter controls (can use API filters directly) |
| US-027 | Nickname resolution (partial — works with year filter) |
| US-028 | Vibes search validation (already works via embeddings) |
| US-030 | Rating sort (already in API) |

---

## Task Breakdown

### US-019: Query Understanding (P0)

1. Rule-based date parser (12/31/95 → 1995-12-31, "fall 97" → year_range)
2. Song/alias extraction from query
3. Era extraction ("3.0", "2.0 era")
4. Jam descriptor detection (dark, ambient, funky, hose, type I/II)
5. Wire into search pipeline

### US-021: Grounded Answer Generation (P0)

1. Build answer endpoint `POST /api/ask`
2. System prompt with citation rules
3. Pass top 10 search results as context to Claude Sonnet
4. Return structured response with answer + citations
5. Hallucination test: fabricated shows, wrong dates

### US-022-026: Frontend MVP (P0)

1. Landing page with search bar
2. Search results page with result cards
3. AI answer panel above results
4. Show detail page (SSR via /shows/{date})
5. Empty/error states
6. Mobile responsive (Tailwind)

---

## Execution Order

1. **US-019** — query understanding (improves search quality)
2. **US-021** — answer generation (the "G" in RAG)
3. **US-022-026** — frontend (makes it real)

---

## Definition of Done — Sprint 3

- [ ] Query understanding parses dates, extracts songs/aliases, detects vibes
- [ ] `POST /api/ask` returns AI-generated answers with citations
- [ ] Citations reference specific shows/performances with links
- [ ] Frontend search page works on desktop and mobile
- [ ] AI answer displays above search results with clickable citations
- [ ] Show detail page renders full setlist with transitions
- [ ] 11/15 day-one test queries return credible results
- [ ] Hallucination tests pass (AI refuses to fabricate data)
