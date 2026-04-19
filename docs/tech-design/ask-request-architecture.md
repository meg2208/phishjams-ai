# `/api/ask` — Request Processing Architecture

**Status:** Draft for review
**Scope:** How a single `POST /api/ask` request flows from the browser to an AI answer + ranked search results.
**Audience:** Engineers onboarding to the retrieval + answer path, tech-lead review, and the next person who has to debug "why did this query return that?".

This document reflects the code as of the current `main`. If the code and this doc ever disagree, the code is authoritative — please update the doc.

---

## 1. What `/api/ask` is (and isn't)

`/api/ask` is the **single user-facing retrieval entry point**. It owns the whole experience for "user types a question and expects answer + ranked sources."

- **One call in, two things out:** a ranked list of `SearchResultItem`s (the cards) **and** a grounded AI answer with citations that index into that same list.
- **Results-before-answer guarantee:** results are always returned even if the LLM call fails. A `null` `answer` field means "AI was unavailable"; the UI still renders the cards.
- **Not** `/api/search`. That endpoint exists for structured filter-first queries (e.g., future faceted search UI). It does *not* run nickname resolution or call the LLM. Most product surfaces should route through `/api/ask`.

### Request / Response contracts

```
POST /api/ask
{
  "question": "<=1000 chars, required",
  "filters":  { ... optional caller-supplied overrides ... }
}

200 OK
{
  "question":       "<echoed>",
  "resolved_query": "<alias-resolved form, for display>",
  "results":        [ SearchResultItem, ... ],
  "answer":         "string | null",
  "citations":      [ { index, doc_type, show_date, song_name, venue, url } ],
  "metadata":       { candidates_used, model, input_tokens, output_tokens, error? }
}
```

Response file: `backend/phishjams/api/routes/ask.py` (`AskResponse`).

---

## 2. The pipeline at a glance

```
┌────────────────────────────────────────────────────────────────────────┐
│                         POST /api/ask                                  │
└────────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌────────────────────────────────────────────────────────────────────────┐
│  0. Rate-limit gate (slowapi: 10/minute per IP)                        │
│     – 429 JSONResponse if exceeded. Shared limiter instance.           │
└────────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌────────────────────────────────────────────────────────────────────────┐
│  1. Prompt-injection sanitization → `sanitized_q`                      │
│     – strips "ignore (all) (previous) instructions", "system prompt",  │
│       "you are now", "pretend you are", "disregard (all) rules".       │
│     – `sanitized_q` is used ONLY as the LLM `question`. The ORIGINAL   │
│       `body.question` is used for query understanding, nickname lookup │
│       and the search query (so we don't accidentally strip meaning).   │
└────────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌────────────────────────────────────────────────────────────────────────┐
│  2. Query understanding (rule-based, <10ms)                            │
│     phishjams/ai/query_understanding.py :: parse_query                 │
│     – regexes + dict lookups extract: years, year_range, era, songs,   │
│       jam suites, jam descriptors (vibe), structural terms             │
│       (segue/encore/bustout/jamchart), superlatives, positional        │
│       (opener/closer/set N), comparison markers.                       │
│     – `ParsedQuery.to_filters()` translates to a filter dict.          │
│     – `is_vibe_query` flag drives the semantic-rewrite branch below.   │
│                                                                        │
│     Note: "tweezerfest" was REMOVED from JAM_SUITES. It lives in       │
│     nickname_lookup as a category nickname (step 3) so it fans out to  │
│     a tag filter instead of narrowing to a single song.                │
└────────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌────────────────────────────────────────────────────────────────────────┐
│  3. Nickname resolution                                                │
│     phishjams/search/hybrid.py :: resolve_nickname                     │
│     – Exact match first, then longest-n-gram (up to 4 words) against   │
│       nickname_lookup.nickname (ILIKE, case-insensitive).              │
│     – A nickname row resolves to EXACTLY ONE of:                       │
│         • show_id   → returns {"show_date": "YYYY-MM-DD"}              │
│         • tag       → returns {"tags": ["<category>"]}                 │
│         • (perf_id) → reserved; not currently used by the resolver     │
│     – DB CHECK constraint guarantees at least one target is set        │
│       (migration fc86757adc34).                                        │
│                                                                        │
│     merged_filters = { **auto_filters, **body.filters, **nickname }    │
│     If nickname returned "tags": drop any "song" narrowing from        │
│     step 2 (category → whole-show view, not one song's perfs).         │
└────────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌────────────────────────────────────────────────────────────────────────┐
│  4. Alias resolution (display + search-query rewrite)                  │
│     phishjams/search/hybrid.py :: resolve_aliases                      │
│     – Replaces known song aliases (song_aliases table) with canonical  │
│       names. Longest-n-gram wins.                                      │
│     – Result used twice:                                               │
│         • `resolved_query` on the response (for UI display)            │
│         • inside hybrid_search as the embedded + tsvector search text  │
│                                                                        │
│     Search-query construction:                                         │
│       • is_vibe_query?  → ParsedQuery.to_search_query() expands        │
│                           descriptors ("cowfunk" → "funky groove       │
│                           rhythmic bass-driven funk jam ...") to bias  │
│                           embeddings toward jam descriptions rather    │
│                           than song-name matches.                      │
│       • else            → strip bare "jam"/"jams" so "best jams"       │
│                           doesn't match the song named "Jam".          │
└────────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌────────────────────────────────────────────────────────────────────────┐
│  5. Hybrid search                                                      │
│     phishjams/search/hybrid.py :: hybrid_search                        │
│     limit = _result_limit(question, merged_filters)                    │
│        – 10 by default                                                 │
│        – 50 when filters has "tags" AND question contains              │
│          all/list/every/each (listing-intent bump)                     │
│                                                                        │
│     5a. Dense (pgvector HNSW): embed the search query with             │
│         text-embedding-3-small (1536d), ORDER BY embedding <=> qvec,   │
│         LIMIT 50. Filters pre-applied via WHERE clause.                │
│                                                                        │
│     5b. Sparse (Postgres tsvector): plainto_tsquery('english', ...)    │
│         against retrieval_documents.search_vector; ts_rank DESC,       │
│         LIMIT 50. Same WHERE filters applied.                          │
│                                                                        │
│     5c. Reciprocal Rank Fusion of the two id lists. Weights from       │
│         settings.dense_weight / settings.sparse_weight; k=60.          │
│                                                                        │
│     5d. Fetch top min(30, |fused|) candidates' full rows.              │
│                                                                        │
│     5e. Cohere rerank (phishjams/search/reranker.py). Returns top_n    │
│         = final `limit`. Falls through gracefully if unavailable.      │
│                                                                        │
│     5f. Strip body from returned dicts; keep snippet only (cards       │
│         don't need the full body).                                     │
└────────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌────────────────────────────────────────────────────────────────────────┐
│  6. Re-hydrate full bodies for the LLM                                 │
│     – For each returned result, SELECT body FROM retrieval_documents.  │
│     – Cards use snippet (300 chars); the LLM gets the full body so it  │
│       can cite jamchart descriptions and reviews verbatim.             │
└────────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌────────────────────────────────────────────────────────────────────────┐
│  7. Grounded answer generation                                         │
│     phishjams/ai/answer.py :: generate_answer                          │
│     – Builds numbered context `[1] title\nbody\n\n[2] ...`             │
│     – Calls Claude (primary: settings.claude_model; fallback Haiku     │
│       4.5) with a strict system prompt: cite shows with [N]; never     │
│       fabricate dates/songs/venues; attribute opinions.                │
│     – Retries 429/500/502/503/529 with exponential backoff, then       │
│       fails over to the fallback model.                                │
│     – If both fail, returns a "temporarily unavailable" answer + the   │
│       full citation list. The outer try/except in ask.py catches any   │
│       remaining exception and returns answer=null with                 │
│       metadata={"error": "ai_unavailable"}.                            │
│     – Strips HTML from the LLM output (XSS defense; DOMPurify on the   │
│       client is the second line).                                      │
└────────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
                  AskResponse (pydantic validation)
```

---

## 3. Data model touched by this request

### 3.1 What gets read per request

Tables read, in the order they're first accessed during the pipeline:

| Table | Row count (current) | What for |
|---|---:|---|
| `song_aliases`, `songs` | 78 aliases, 962 songs | Alias resolution (step 4) — every alias is loaded once per call |
| `nickname_lookup` | 111 | Nickname resolution (step 3); `tag` column added in migration `fc86757adc34` |
| `shows` | 4,482 | Joined from nicknames to get `show_date` |
| `document_embeddings` (pgvector) | 42,291 | Dense retrieval (step 5a); 1,536-d vectors, HNSW-indexed |
| `retrieval_documents` | 42,291 (39,092 performance + 3,199 show_summary) | Sparse retrieval (5b), candidate hydration (5d), body re-hydration (6) |
| (OpenAI Embeddings API) | — | Query embedding (step 5a) |
| (Cohere Rerank API) | — | Step 5e |
| (Anthropic Messages API) | — | Answer generation (step 7) |

**No writes on the `/ask` path.** All mutation happens in ingestion / generation / backfill jobs (see §6).

### 3.2 Canonical data (what we ingested)

| Entity | Count | Source | Notes |
|---|---:|---|---|
| `shows` | 4,482 | Phish.net API v5 | 1983-10-30 → 2026-09-06; era split: 1.0=1,710 · 2.0=220 · 3.0=1,118 · 4.0=636 |
| `performances` | 46,747 | Phish.net | One row per song-in-a-set. 35,541 have duration (76%), 39,924 have transition_out (85%) |
| `songs` | 962 | Phish.net | Canonical names only |
| `song_aliases` | 78 | Manually curated | e.g., "YEM" → "You Enjoy Myself" |
| `venues` | 1,670 | Phish.net | Name, city, country |
| `tours` | 205 | Phish.net | Derived from show data (no direct tours endpoint) |
| `reviews` | 16,194 | Phish.net | Free-form fan reviews on shows |
| `recordings` | 2,112 | Phish.in | Links to phish.in audio + SBD/AUD metadata |
| `nickname_lookup` | 111 | Curated + Tweezerfest backfill | Show-pinned (Tahoe Tweezer etc.) + category (Tweezerfest aliases) |
| `jam_segments` | 0 | — | Schema exists; not yet extracted |
| `notes` | 0 | — | Schema exists; not yet extracted |

### 3.3 Enrichment data (derived by our pipelines)

| Entity | Count | Producer | Notes |
|---|---:|---|---|
| `edges` (`segue_to`) | 35,193 | Ingestion | Polymorphic edge table; currently only segues populated |
| `tags` (catalog) | 22 | Phish.in | Canonical tag definitions; `performance_tags` links 22,938 performances |
| `performances.vibe_tags` | 5,043 (11%) | Claude classifier | Multi-label: spacey, psychedelic, peak, raging, bliss, melodic, groovy, dark, etc. |
| `performances.jam_type` | 5,043 | Claude classifier | 4 distinct values (Type I, Type II, etc.) |
| `performances.jamchart_description` | ~5,043 | Phish.net jamcharts | Expert-written notes on notable jams |
| `performances.is_jamchart` | 5,043 | Phish.net jamcharts | Boolean, indexed (partial index WHERE true) |
| `document_embeddings` | 42,291 | OpenAI | `text-embedding-3-small`, 1,536d, stored in pgvector |

### 3.4 `retrieval_documents` — the retrieval substrate

Every searchable thing is projected into `retrieval_documents` at generation time. This is the only table that dense and sparse retrieval query against.

**Columns that matter for retrieval:**

| Column | Type | Purpose |
|---|---|---|
| `doc_type` | varchar(50) | `performance` (39,092) or `show_summary` (3,199). Dictates body template. |
| `title` | varchar(500) | Human-readable, shown on cards. e.g., `"Tweezer — 1994-05-07 at The Bomb Factory, Dallas, TX"` |
| `body` | text | **The indexed content.** What tsvector tokenizes, what the embedding is computed from, what the LLM reads verbatim. |
| `search_vector` | tsvector | Generated by `trg_search_vector` trigger on insert/update; GIN-indexed |
| `tags` | text[] | GIN-indexed; drives the `tags` filter. Per-doc tag counts: Jamcharts 6,336 · SBD 6,568 · Tweezerfest 1,344 · vibe tags (groovy/melodic/peak/etc.) thousands each |
| `show_date`, `year`, `era` | date / smallint / varchar | Denormalized facets, b-tree indexed |
| `song_name`, `venue_name` | varchar | Denormalized for filter + display |
| `is_jamchart` | bool | Partial index `WHERE is_jamchart IS TRUE` |
| `duration`, `rating` | int / float | `rating` indexed `DESC NULLS LAST` for best-of queries |
| `has_recording` | bool | Whether a phish.in recording is linked |
| `festival_name` | varchar | E.g., "Big Cypress", "IT Festival"; filter-only (not in body by default) |

**Indexes** (all currently exist on the table):
- Primary key on `id`
- GIN: `search_vector`, `tags`
- B-tree: `era`, `show_date`, `year`, `song`, `doc_type`, `rating DESC NULLS LAST`
- Partial B-tree: `is_jamchart WHERE is_jamchart IS TRUE`

**Provenance columns** (required by architecture principle #3):
`source_system`, `source_url`, `source_entity_id`, `content_hash`, `extracted_at`, `rights_class`, `confidence`. These are not used by `/ask` directly but block inserts that don't declare them.

**Body templates** (authoritative versions in `backend/phishjams/generation/templates/` and `documents.py`):

`performance` (39,092 rows) — what the LLM sees for a single song take:
```
Tweezer — 1994-05-07 at The Bomb Factory, Dallas, TX
Set 2, position 3
Duration: 25:31
Transition in: >
Transition out: ->
Jam Chart: Yes
Tags: SBD, Jamcharts
Listen: https://phish.in/1994-05-07/tweezer
Vibe: spacey, psychedelic, groovy, frenetic, peak, raging
Jam Type: Type II

Jam Chart Notes:
Tweezerfest! An excellent, improvisational "Tweezer" jam precedes a number of
other great, jammed-out tunes, with frequent musical references to the
underlying and all-encompassing "Tweezer" theme. -> "Mind Left Body Jam."
```

`show_summary` (3,199 rows) — aggregate view of a show, with the full setlist in canonical notation:
```
Show: 1994-05-07 — The Bomb Factory, Dallas, TX
Era: 1.0
Rating: 7.3 (11 ratings)
Recording: https://phish.in/1994-05-07

Setlist:
Set 1: Llama [4:04], Horn [4:28] > Divided Sky [14:39], ...
Set 2: Loving Cup [6:12] > Sparkle [3:32] > Tweezer [25:31] -> Mind Left Body Jam -> Sparks ...

(fan reviews appended, if any)

(Tweezerfest classification: Widely regarded as a definitive Tweezerfest…
 — appended by the Tweezerfest backfill for tier=definitive/widely_cited shows)
```

Both types carry the same facet columns; the `doc_type` filter is the main lever for narrowing to one or the other (currently `/ask` doesn't filter by doc_type — both are searchable together).

### 3.5 `document_embeddings` — dense index

- 1:1 with `retrieval_documents` (unique constraint on `document_id`).
- Separate table on purpose: swapping embedding models (e.g., OpenAI → BGE-M3 per the ideation doc) does not touch document data.
- Current model: `text-embedding-3-small` (`model_name` + `model_version` stored per row for future multi-model coexistence).
- Index: pgvector HNSW on `embedding`. Filters are applied in the WHERE clause, not pre-filtered into the index, so highly selective filters (e.g., single `show_date`) can briefly disable index scan (see `/search/similar` for that pattern).
- Re-embedding is done via `regenerate_embeddings_for(doc_ids)` in `phishjams/generation/embeddings.py`: DELETE the row, re-SELECT the (possibly mutated) body, re-call OpenAI, INSERT. This is how the Tweezerfest backfill keeps dense retrieval honest after body augmentation.

### 3.6 What's *not* in retrieval_documents

Things you might expect to be searchable but aren't (yet):
- `reviews.body` is joined into show summaries at generation time (appended to the summary body), but individual reviews are not their own `retrieval_documents` rows. A query like "shows with reviews mentioning the word tweezerfest" works because the review text is in the show summary body, but we can't return "review-as-result."
- `edges` (segue chains) — used at ingestion/generation time to produce the `>`/`->` setlist notation, but not directly queryable through `/ask`.
- `jam_segments` and `notes` — schema present, unpopulated.
- `performance_tags` — fully populated (22,938 rows) but its data is already flattened into `retrieval_documents.tags`, which is what search filters on.

---

## 4. The nickname system — conceptual model

The resolver has **one contract**, two shapes:

```python
# Show-pinned (exactly one show):
"Tahoe Tweezer"                  → {"show_date": "2013-07-31"}
"The Bomb Factory Tweezerfest (1994-05-07)" → {"show_date": "1994-05-07"}

# Category (fans out to many shows via tag filter):
"Tweezerfest" / "Tweezerfests" / "Tweezer Fest" → {"tags": ["Tweezerfest"]}

# No match:
"some random query"              → None
```

The route merges whichever dict comes back and doesn't need to know which kind matched. This is why `/api/ask` contains **no** string literal for "Tweezerfest" — the concept lives entirely in data (one row per alias, and one tag value on the affected docs).

### Why category nicknames exist

One-show nicknames can't encode "Tweezerfest", because ~61 shows qualify. The `tag` column on `nickname_lookup` gives us a one-row-to-many-shows pointer: the nickname resolves to a tag filter, and the tag lives on every qualifying `retrieval_documents` row (applied by the Tweezerfest backfill; see §6).

Adding a new category is data-only:

1. Backfill writes the literal tag value into `retrieval_documents.tags` for every qualifying show's docs.
2. Insert one `nickname_lookup(nickname=<surface form>, tag=<same literal>)` row per alias (including plurals/spacings).
3. No code change in `/ask` or the resolver.

---

## 5. Ranking: what actually drives the order

The retrieval filter decides **which** docs are eligible. Rank decides **which rise to the top.**

Three signals contribute, in order of priority:

1. **Reranker (Cohere)** — last-mile, the dominant effect once candidates are fetched.
2. **RRF fusion** — blends dense and sparse; weights from settings. Neither leg dominates alone.
3. **Body content** — indirectly biases both legs. See "Tiered body augmentation" below.

### Tiered body augmentation (Tweezerfest example)

All 61 Tweezerfest-tagged shows pass the filter equally. To bias the *rank* toward confident matches without building category-aware ranking machinery, the backfill appends a tier-keyed sentence to the show-summary body:

| Tier | Condition | Appended phrase |
|---|---|---|
| `definitive`   | `jamchart_marked` OR `review_mentions ≥ 3` | "Tweezerfest classification: Widely regarded as a definitive Tweezerfest…" |
| `widely_cited` | `review_mentions ≥ 2` | "Tweezerfest classification: Considered a Tweezerfest by multiple reviewers." |
| `structural`   | otherwise | (none — still tagged, but we don't claim endorsement that isn't there) |

Both retrieval legs pick this up for free: sparse sees "Tweezerfest" more times, dense sees "definitive"/"widely regarded". Embeddings must be **refreshed** after body mutation (the backfill does this for touched docs via `regenerate_embeddings_for`), otherwise dense retrieval ranks on stale vectors.

The augmentation is idempotent: a line-anchored category-scoped marker regex strips any prior augmentation before appending, so running the backfill twice is a no-op. Unit tests guard this contract (`tests/test_generation/test_tweezerfest.py`).

---

## 6. Offline pipelines that feed this request

`/ask` is the read path. None of these run during a request:

| Pipeline | Produces | CLI |
|---|---|---|
| `ingest` | canonical `songs`, `shows`, `performances`, `venues`, `reviews`, `recordings` (Phish.net + Phish.in) | `phishjams ingest` |
| `generate` | `retrieval_documents` (templated bodies per doc_type) | `phishjams generate` |
| `classify` | vibe tags on performances | `phishjams classify` |
| `embed` | `document_embeddings` (text-embedding-3-small, 1536d) | `phishjams embed` (or `generate_embeddings` / `regenerate_embeddings_for`) |
| `backfill-tweezerfest` | Tweezerfest tag on docs, nickname rows, body augmentation, targeted re-embed | `phishjams backfill-tweezerfest` |

Ordering matters for categories like Tweezerfest: **tag → seed nicknames → augment bodies → re-embed affected docs** (in a single atomic-ish backfill). See `phishjams/generation/tweezerfest.py :: backfill`.

---

## 7. Failure modes and their observable shape

| Failure | User sees | Diagnosis |
|---|---|---|
| Rate limit hit (11th request in a minute from one IP) | HTTP 429 JSON `{"error":"Rate limit exceeded"}` | Expected; slowapi |
| Query > 1000 chars | HTTP 422 Pydantic error | Expected; AskRequest validation |
| OpenAI embeddings API down | HTTP 5xx from `/ask` | Dense retrieval is required; request fails. Fallback would be sparse-only — not implemented. |
| Cohere rerank down | HTTP 200, pre-rerank order | Reranker catches its own errors and returns RRF order |
| Claude primary overloaded | HTTP 200, answered by Haiku fallback | `metadata.model` shows which model was used |
| Both Claude models fail | HTTP 200, `answer=null`, `metadata.error="ai_unavailable"`, results still present | UI hides the AI Answer card when `answer` is null or errored |
| Postgres down | HTTP 5xx connection refused | Not graceful; request fails |
| Nickname matches but show_id is NULL | Silent fall-through: returns None, no category match | Defensive; shouldn't happen under the CHECK constraint |
| Results empty | HTTP 200, `answer` explains "not enough info", results = `[]` | Handled inside `generate_answer` |

---

## 8. Cross-cutting concerns

- **Security / prompt-injection:** sanitized question only reaches the LLM; original question reaches query understanding, nickname, search (where prompt-injection tokens are harmless and may be real text). HTML stripped from LLM output server-side; DOMPurify applied client-side.
- **Rate limiting:** slowapi, per-IP, 10/min on `/ask`, 30/min on `/search` and `/search/similar`.
- **Observability:** `logger.info` at nickname match, search query rewrite, dense/sparse/fused counts, model used. No structured tracing yet.
- **Caching:** none. Every request re-embeds the query, re-queries Postgres, re-calls Cohere and Claude. Consider query-embedding cache and LLM response cache before Phase 3 scale.
- **Cost per request (typical):** 1 OpenAI embedding call (~$0.00002), 1 Cohere rerank (~$0.001), 1 Claude Sonnet call (~$0.003-0.01 depending on context size). ~1-2¢ per `/ask`.

---

## 9. Limitations and architectural trade-offs

Two categories: **deliberate deferrals** (we chose the simpler stack and know when we'd graduate) and **sharp edges** (things that are genuinely debt and should be paid down).

### 9.1 Infrastructure choices we deferred vs. the reference stack

The ideation doc specifies an end-state stack (Qdrant, BGE-M3, BAAI reranker, S3). We picked a deliberately simpler v1. Each row below names what we're using now, what the reference stack says, why we deferred, and the signal that would flip the decision.

| Area | Now | Reference / Phase 2+ | Why we deferred | Graduation signal |
|---|---|---|---|---|
| **Vector DB** | Postgres + pgvector (HNSW) | Qdrant (or Weaviate / Milvus) | One DB means one ops surface, one backup, one auth story, one transaction boundary. 42k vectors is nowhere near Postgres's pain point. | p95 dense-search > ~150ms with filters, or we need multi-tenancy / named collections / payload filters pgvector can't express. |
| **Embedding model** | OpenAI `text-embedding-3-small` (closed, 1,536d, ~$0.02 / 1M tokens) | BGE-M3 (open, self-hostable, multi-lingual, dense+sparse+ColBERT from one model) | Zero infra to stand up an inference server; embeddings are cheap relative to LLM calls (~$0.00002/req). | Privacy requirement (embeddings leaving our network), per-request cost scaling into the dollars, or a need for multi-vector (ColBERT-style) retrieval. Full re-embed of 42k docs on model swap. |
| **Reranker** | Cohere `rerank-v3.5` (cloud, ~$0.001/call) | BAAI `bge-reranker-v2-m3` (open, self-hostable) | Same reason — one fewer service to run. Cohere is fast and state-of-the-art; the cost is negligible at current volume. | When Cohere becomes a meaningful fraction of per-request cost, or a hard data-locality requirement lands. |
| **Raw artifact storage** | None — we don't store raw API payloads or audio | S3-compatible object storage (principle #3 in ideation) | We re-fetch from Phish.net / Phish.in on demand; the APIs are stable and rate-limits are generous. | If rights class or provenance needs to preserve exactly what was fetched, or if an upstream API changes and we need the old copy, we lose it. |
| **OLTP vs analytics split** | Single Postgres doing canonical + tsvector + pgvector + (implicit) analytics | Separate OLAP store for analytics queries | The analytics surface is one engineer running ad-hoc SQL; no need for ClickHouse/DuckDB yet. | Recurring heavy analytics queries (gold eval, retrieval quality dashboards) starving OLTP connections. |
| **Query understanding** | Rule-based regex + dict lookups | Small LLM tier 2 fallback for ambiguous queries (called out in the file header comment) | <10ms rule-based tier covers the top-50 query shapes we've seen. A tier 2 adds latency + cost we haven't justified. | A measurable retrieval-quality ceiling that's clearly caused by misparses — needs a gold eval set first. |
| **Observability** | stdlib `logger.info` at key stages | Structured tracing (OpenTelemetry), per-stage latency histograms | No multi-service topology yet; local dev gets away with log-tailing. | Hitting a performance cliff we can't diagnose from logs, or needing to correlate embeddings-API latency with tail p99s. |

### 9.2 Consequences of the "simpler stack" we should be honest about

Each of the deferrals above has a specific cost we pay today:

- **pgvector HNSW + filters:** HNSW can't natively pre-filter on joined columns, so highly selective filters (one `show_date`) sometimes force a `SET LOCAL enable_indexscan = off` fallback to a sequential scan (see `/search/similar`). On `/ask` this hasn't bitten because filters are moderate; a single-show `show_date` filter on `/ask` would face the same cliff if the working set grew.
- **Three vendor dependencies on the hot path:** OpenAI (embed query) + Cohere (rerank) + Anthropic (answer) all sit synchronously inside one `/ask`. Any one of them dropping caps our availability ceiling at ~their SLA * ~their SLA * ~their SLA. Cohere + Anthropic have graceful degradation wired in; OpenAI does not (see §7).
- **Embedding model lock-in has real switching cost:** moving off `text-embedding-3-small` means re-embedding all 42,291 docs. At current volume this is ~$0.50 and ~5 minutes of wall-clock; at 10× the volume it's still trivial. We should not grow dependent on specific 1,536-d vector shapes elsewhere (we don't today).
- **No on-device / air-gapped mode:** fans without network (e.g., at a show) can't use the app at all. Not a goal for v1, but flag it explicitly.

### 9.3 Retrieval quality limitations

- **No gold-query evaluation loop.** We can't quantify whether a change to RRF weights, the reranker, the prompt, or the tweezerfest backfill improves retrieval. Sprint 6 was intended to close this; it's deferred. Until we have one, every "this feels better" claim is vibes-based.
- **Body mutation for rank biasing is search-optimized prose.** The Tweezerfest tier-augmentation (§5) injects `"Widely regarded as a definitive Tweezerfest..."` into show bodies so both retrieval legs rank confident matches higher. Fine for a handful of categories; a smell if we ever have dozens. Graduation path: a `show_categories(show_id, category, confidence)` table + a ranker-aware confidence boost (previously drafted as Option 2).
- **Individual reviews are not separately retrievable.** They're concatenated into show summary bodies at generation time. A query like "find reviews that use the word tweezerfest" returns *shows*, not *reviews*. To change this we'd emit a third `doc_type` (`review`) in `retrieval_documents` and re-embed.
- **Reranker is unaware of metadata we have.** Cohere sees titles + snippets, not ratings, jam_type, jamchart status, or duration. A user asking for "long Type II Tweezer jams" can miss perfectly-good matches ranked by the reranker's general relevance rather than the structural facets we already have. A metadata-aware rerank pass would help but needs the evaluation loop first.
- **Vibe classifier coverage is 11%** (5,043 of 46,747 performances). Queries leaning on vibe tags ("cowfunk", "blissful", "dark ambient") implicitly filter to that 11% without saying so. The other 89% could match structurally but don't surface.
- **No cross-show temporal reasoning.** "Best tweezers of 2014-2016" works because of the `year_range` filter; "how did Tweezers evolve between 3.0 and 4.0" is a question whose answer is longer than any single doc body and we have no mechanism to synthesize it across docs beyond what the reranked top-10 + LLM prompt can do in-context.
- **Dense retrieval embeds the query verbatim once.** No query expansion, no HyDE, no multi-query ensembling. For vibe queries we rewrite the search text (step 4); for everything else, one query → one embedding.

### 9.4 `/ask`-specific sharp edges (tech debt)

- **No pagination.** Listing intent bumps `limit` to 50; queries with >50 matches silently truncate. No `offset` on `/ask`. Acceptable at current scale because our widest category ("Tweezerfest") has 61 shows; any category substantially larger would need pagination.
- **No sparse-only fallback.** If OpenAI embeddings are down, `/ask` fails entirely. Sparse (tsvector) could answer most queries alone; wiring a fallback is ~20 lines.
- **No result / query-embedding caching.** Every request re-embeds and re-calls Cohere + Claude. A tiny LRU on query-embedding by query string + a short-TTL cache on `(query, filters) → results` would cut typical latency and cost substantially for repeated queries.
- **`/api/search` has drifted from `/api/ask`.** `/search` doesn't apply nickname resolution or category tags. A product surface that uses `/search` expecting Tweezerfest fan-out won't get it. Fix: a shared pre-filter helper, or deprecate `/search` once no UI surface needs it.
- **Nickname resolution is 1-5 SQL roundtrips** (exact match + up to 4 n-gram buckets). Trivial at 111 rows; should be a single in-memory map with a periodic DB refresh.
- **Body re-hydration is N+1.** Step 6 does one `SELECT body` per result. A batched `IN (...)` is one trivial PR away.
- **No UI smoke test post-deploy.** The Docker-daemon outage we just hit would have been caught by a `./scripts/smoke.sh` hitting `/ask` with canonical queries and asserting tag coverage — ~2 seconds of CI or a git hook.
- **`sanitized_q` is a string-level defense only.** Real prompt-injection attacks against the LLM happen through the retrieved context (shows whose reviews or bodies contain adversarial text). We don't scan retrieved content. Low risk given the sources are Phish.net/Phish.in moderated text, but flagging it.

---

## 10. Appendix — file index for this request path

```
backend/phishjams/api/routes/ask.py              # the endpoint + pipeline
backend/phishjams/api/middleware/rate_limit.py   # shared limiter
backend/phishjams/ai/query_understanding.py      # rule-based parsing
backend/phishjams/ai/answer.py                   # Claude call + prompt
backend/phishjams/search/hybrid.py               # dense + sparse + RRF, filter builder, resolvers
backend/phishjams/search/reranker.py             # Cohere rerank
backend/phishjams/generation/embeddings.py       # generate + regenerate_embeddings_for
backend/phishjams/generation/tweezerfest.py      # category backfill (tag + nickname + body augmentation + re-embed)
backend/phishjams/models/nickname_lookup.py      # show_id | tag target
backend/phishjams/models/retrieval_documents.py  # the retrieval substrate
frontend/src/lib/api.ts                          # askAndSearch() — what the UI calls
frontend/src/app/search/page.tsx                 # renders results + AIAnswer
frontend/src/components/result-card.tsx          # card + tag pills
frontend/src/components/ai-answer.tsx            # citation-linked answer rendering
```
