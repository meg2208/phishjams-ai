# Phase 2 Technical Design: Retrieval Quality, Exploration & Evaluation

> **Author:** Tech Lead (Claude)
> **Status:** Draft
> **Last updated:** 2026-04-12
> **Sprints covered:** 4-6
> **User stories covered:** US-031 through US-037

---

## Table of Contents

1. [Context & Problem Statement](#1-context--problem-statement)
2. [Retrieval Quality Improvements](#2-retrieval-quality-improvements)
3. [Data Enrichments](#3-data-enrichments)
4. [New Features Technical Design](#4-new-features-technical-design)
5. [Evaluation Framework](#5-evaluation-framework)
6. [Architecture Changes](#6-architecture-changes)
7. [Sprint Mapping](#7-sprint-mapping)

---

## 1. Context & Problem Statement

Phase 1 delivered a working RAG pipeline with hybrid search (dense + sparse + RRF), Claude Sonnet answer generation, and a functional frontend. Key metrics at the end of Phase 1:

- **42,291 retrieval documents** with embeddings in pgvector (HNSW index)
- **Performance docs average 46 tokens** — mostly metadata, sparse on vibe/style content
- **Show summary docs average 327 tokens** — better, but still missing vibe descriptions
- **Vibe queries are weak** — "dark ambient jams" and "cowfunk" return inconsistent results because the underlying documents lack style vocabulary
- **Rule-based query understanding** works for structured queries but misses nuance
- **Cohere reranking was deferred** from Sprint 3
- **78 song aliases seeded**, but the `nickname_lookup` table is empty
- **Tagin' Project tags are event-based** (Bustout, Debut, Tease), not vibe-based — no Funky, Dark, Ambient tags from the source

The core problem: **retrieval documents are too thin to support the queries fans actually ask.** A performance doc that says "Tweezer — 1997-11-22 at Hampton Coliseum, Set 2, position 3, Duration: 25:37, Jam Chart: Yes" tells the embedding model nothing about *why* this is a legendary jam. The jam chart description is the richest signal we have, but only ~2,500 performances have one.

Phase 2 focuses on three things:
1. **Make retrieval documents richer** so embeddings actually capture what fans care about
2. **Add domain knowledge** (nicknames, suites, bustouts, positional data)
3. **Build exploration features** that let fans go deeper once they find something

### Design Priority: Minimum Work, Maximum Quality

Every section below is ordered by impact-to-effort ratio. The first item in each section is the one that moves the needle most.

---

## 2. Retrieval Quality Improvements

### 2.1 LLM-Derived Vibe/Style Descriptions (Highest Impact)

**Problem:** Performance docs average 46 tokens. The embedding model has almost nothing to work with for vibe-based similarity.

**Solution:** Use an LLM to generate a 2-4 sentence "vibe description" for each jam-charted performance, then append it to the retrieval document body before re-embedding.

**Approach:**

1. **Input to the LLM:** For each jam-charted performance, send:
   - Song name, date, venue
   - Duration
   - Jam chart description (the richest existing signal)
   - Transition in/out context (segue context matters for vibe)
   - Any tags from Tagin' Project
   - Set position (opener energy vs. deep-set-2 exploration)

2. **Prompt template:**
   ```
   You are a Phish music expert. Given the following information about a live
   performance, write a 2-4 sentence description of the jam's musical character,
   mood, and style. Use vocabulary that Phish fans use to describe jams: type I,
   type II, bliss, dark, ambient, funky, cowfunk, hose, raging, peak, spacey,
   melodic, machine-gun, etc. Be specific about what makes this version notable.

   Song: {song_name}
   Date: {show_date}
   Venue: {venue_name}
   Duration: {duration}
   Set {set_number}, position {position_in_set}
   Transitions: {transition_in} -> {song_name} -> {transition_out}
   Jam Chart Notes: {jamchart_description}
   Tags: {tags}

   Vibe description:
   ```

3. **Model choice:** Claude Haiku for cost efficiency. At ~2,500 jam-charted performances and ~200 input tokens + ~100 output tokens each, total cost is approximately $0.50-1.00.

4. **Storage:** New `vibe_description` TEXT column on `retrieval_documents`. Populated by a batch enrichment job, not inline at query time.

5. **Document regeneration:** After vibe descriptions are generated, regenerate the performance doc body to include the vibe text, then re-embed. The `content_hash` mechanism already handles incremental updates.

**Expected impact:** Performance docs go from ~46 to ~120 tokens. Vibe queries should improve dramatically because the embedding space now contains the vocabulary fans search with.

**Scope:** Sprint 4. Jam-charted performances only (~2,500 docs). If results are strong, extend to all performances with duration > 8 minutes in Sprint 5.

### 2.2 Type I / Type II Classification

**Problem:** Fans frequently search by jam type — "best type II Tweezers" or "type I bangers." The current system has no type classification.

**Solution:** Classify jam-charted performances as Type I, Type II, or Mixed using the LLM vibe description generation pass (piggyback on 2.1 — same LLM call).

**Approach:**

1. **Add to the vibe description prompt:**
   ```
   Also classify this jam:
   - Type I: stays in the song's structure and key, builds energy within the form
   - Type II: leaves the song's structure, explores new territory, may change key/tempo/feel
   - Mixed: starts Type I and transitions to Type II (or vice versa)

   Classification: [Type I / Type II / Mixed]
   ```

2. **Storage:** New `jam_type` VARCHAR(20) column on `retrieval_documents` and `performances`. Values: `type_i`, `type_ii`, `mixed`, `null` (unclassified).

3. **Filter integration:** Add `jam_type` to `_build_filter_sql` in `hybrid.py` and `SearchFilters` in the API.

4. **Query understanding:** Add type pattern to `JAM_DESCRIPTORS` regex:
   ```python
   # Already partially there: type.?[i1] and type.?(?:ii|2)
   # Map to filter: {"jam_type": "type_ii"}
   ```

**Expected impact:** Direct filter hit for ~15% of fan queries. Also enriches the embedding space for similarity.

### 2.3 Cohere Reranking Integration

**Problem:** RRF fusion returns decent results but ordering within the top 10 is noisy. The top result is often not the best match.

**Solution:** Add Cohere `rerank-v3.5` as a post-RRF reranking step.

**Approach:**

1. **Where it fits:** After RRF fusion produces ~50 candidates, send the top 25 to Cohere with the original query. Take the reranked top 10.

2. **Implementation in `hybrid_search`:**
   ```python
   # After RRF fusion
   rerank_candidates = fused_ids[:25]
   # Fetch bodies for reranking
   reranked = await _cohere_rerank(query, rerank_candidates, db)
   page_ids = reranked[offset:offset + limit]
   ```

3. **New function `_cohere_rerank`:**
   ```python
   async def _cohere_rerank(
       query: str, doc_ids: list[str], db: AsyncSession, top_n: int = 10
   ) -> list[str]:
       # Fetch document bodies
       docs = await _fetch_doc_bodies(doc_ids, db)
       async with httpx.AsyncClient(timeout=30.0) as client:
           response = await client.post(
               "https://api.cohere.com/v2/rerank",
               headers={"Authorization": f"Bearer {settings.cohere_api_key}"},
               json={
                   "model": "rerank-v3.5",
                   "query": query,
                   "documents": [d["body"] for d in docs],
                   "top_n": top_n,
               },
           )
           response.raise_for_status()
           results = response.json()["results"]
           return [doc_ids[r["index"]] for r in results]
   ```

4. **Fallback:** If Cohere is unavailable, fall back to RRF ordering. Same pattern as the Claude answer fallback.

5. **Config:** `COHERE_API_KEY` env var, `cohere_rerank_enabled` setting (default True).

**Expected impact:** Better top-1 and top-3 precision. Reranking is the easiest way to improve result ordering without changing the index.

**Scope:** Sprint 4. Should be a 1-2 day task.

### 2.4 Graph Expansion for Richer Context

**Problem:** A query like "best segues into Slave" needs to find the source song, then look at what preceded Slave in the setlist. The current doc-level retrieval misses this relational context.

**Solution:** After initial retrieval, expand results by pulling related performances from the `edges` table and `performances` table.

**Approach:**

1. **Segue expansion:** When a result is a performance doc, check `edges` for `segue_to` relationships. Pull the adjacent performance and include it as context for the answer (not as a separate search result).

2. **Suite expansion:** When a result matches a song that's part of a known suite (see 3.2), pull all suite performances from that show.

3. **Show context injection:** For performance results, also fetch the set context (2 songs before and after) from `performances` table. Include this as "context" metadata in the result, not in the main body.

4. **Implementation:** New `expand_results` function called after reranking, before answer generation:
   ```python
   async def expand_results(
       results: list[dict], db: AsyncSession, parsed: ParsedQuery
   ) -> list[dict]:
       """Add relational context to search results."""
       for result in results:
           if result["doc_type"] == "performance" and result.get("performance_id"):
               result["set_context"] = await _get_set_context(
                   result["performance_id"], db
               )
               if parsed.is_segue_query:
                   result["segue_context"] = await _get_segue_context(
                       result["performance_id"], db
                   )
       return results
   ```

5. **Answer prompt enrichment:** Pass the expanded context to the Claude answer prompt so the AI can reference surrounding songs, segues, and suite context.

**Expected impact:** Moderate. Most useful for segue queries, suite queries, and "what else was great that night" context. Low effort since the data already exists in canonical tables.

**Scope:** Sprint 5. Segue and set-context expansion first; suite expansion after 3.2 is built.

---

## 3. Data Enrichments

### 3.1 Nickname Lookup Seeding (US-037 dependency)

**Problem:** The `nickname_lookup` table exists but is empty. Comparison mode ("compare Tahoe Tweezer to Went Gin") requires nickname resolution.

**Solution:** Seed 40+ famous performance nicknames via a data migration.

**Seed data (initial set — 45 entries):**

| Nickname | Song | Date | Why Famous |
|----------|------|------|-----------|
| Tahoe Tweezer | Tweezer | 2013-07-31 | 36-minute genre-bending odyssey |
| Went Gin | Bathtub Gin | 1997-08-17 | The Great Went, legendary extended jam |
| Bakers Dozen Tweezer | Tweezer | 2017-08-01 | Baker's Dozen Tweezer, multi-genre exploration |
| IT Gin | Bathtub Gin | 2003-08-02 | IT Festival, massive ambient exploration |
| Cypress Runaway Jim | Runaway Jim | 1999-12-31 | Big Cypress, marathon New Year's jam |
| Providence Bowie | David Bowie | 1994-12-29 | Providence Civic Center, peak 1.0 Bowie |
| Bangor Tweezer | Tweezer | 2003-07-29 | Epic 2.0 Tweezer with dark ambient section |
| Island Tour Roses | Roses Are Free | 1998-04-05 | Nassau Coliseum, legendary funk jam |
| Bomb Factory Hood | Harry Hood | 1994-05-07 | Bomb Factory Dallas, transcendent peak |
| Reba (SPAC '04) | Reba | 2004-06-19 | Extended ambient exploration |
| Fukuoka Stash | Stash | 2000-06-14 | Japanese tour, unique energy |
| Magnaball Caspian | Prince Caspian | 2015-08-22 | Magnaball, 30+ minute journey |
| Halloween Tweez | Tweezer | 2013-10-31 | Wingsuit set closer, dark and powerful |
| Amsterdam Disease | Down with Disease | 1997-07-02 | Amsterdam, extended Type II exploration |
| Prague Ghost | Ghost | 1998-07-06 | Prague, legendary Ghost jam |
| Hampton Tweezer | Tweezer | 1997-11-22 | Hampton comeback, iconic |
| Riverport Gin | Bathtub Gin | 2003-07-17 | Extended 2.0 Gin exploration |
| SPAC Antelope | Run Like an Antelope | 2004-06-20 | SPAC, explosive |
| Deer Creek Disease | Down with Disease | 1999-07-24 | Dark, exploratory |
| Camden Chalkdust | Chalk Dust Torture | 2003-07-29 | Extended beyond recognition |

*(Full 45-entry seed list in the migration file — above is representative.)*

**Implementation:**

1. Alembic migration with `INSERT INTO nickname_lookup` statements
2. Update `resolve_aliases` in `hybrid.py` to also check `nickname_lookup`:
   ```python
   # After song alias resolution, check nickname_lookup
   nickname_result = await db.execute(
       select(NicknameLookup).where(
           NicknameLookup.nickname.ilike(f"%{candidate}%")
       )
   )
   ```
3. In query understanding, detect nickname patterns and resolve to specific performance IDs for direct lookup (bypassing embedding search when we have an exact match).

**Scope:** Sprint 4. Migration + query integration = 2-3 days.

### 3.2 Jam Suite Detection (US-032)

**Problem:** Fans think in suites — "Mike's Groove" is Mike's Song > I Am Hydrogen > Weekapaug Groove. The system treats these as three separate performances.

**Solution:** A `jam_suites` reference table + detection logic that links consecutive suite songs.

**New table: `jam_suites`**

```sql
CREATE TABLE jam_suites (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL UNIQUE,     -- "Mike's Groove"
    slug VARCHAR(255) NOT NULL UNIQUE,
    description TEXT,
    songs JSONB NOT NULL,                  -- ordered list of song names
    match_mode VARCHAR(20) NOT NULL DEFAULT 'consecutive',
        -- 'consecutive': all songs must appear in order with no gaps
        -- 'bookend': first and last song must appear, middle is flexible
        -- 'any_order': all songs must appear in same set
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

**Seed data:**

| Name | Songs | Mode |
|------|-------|------|
| Mike's Groove | ["Mike's Song", "I Am Hydrogen", "Weekapaug Groove"] | consecutive |
| Forbin > Mockingbird | ["Colonel Forbin's Ascent", "Fly Famous Mockingbird"] | consecutive |
| Tweezer Sandwich | ["Tweezer", "Tweezer Reprise"] | bookend |
| The Curtain With | ["The Curtain", "The Curtain With"] | any_order |
| Cities Trilogy | ["Cities", "La Grange", "Cities"] | consecutive |
| Harpua Storytelling | ["Harpua"] | consecutive |

**New table: `suite_instances`**

```sql
CREATE TABLE suite_instances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    suite_id UUID NOT NULL REFERENCES jam_suites(id),
    show_id UUID NOT NULL REFERENCES shows(id),
    performances UUID[] NOT NULL,           -- ordered array of performance IDs
    total_duration INTEGER,                 -- sum of performance durations
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(suite_id, show_id)
);
```

**Detection logic (batch job):**

```python
async def detect_suites(db: AsyncSession) -> int:
    """Scan setlists for suite patterns and create suite_instances."""
    suites = await db.execute(select(JamSuite))
    for suite in suites.scalars():
        song_names = suite.songs  # JSONB list
        if suite.match_mode == "consecutive":
            # Find shows where these songs appear consecutively
            # SQL: window function over performances ordered by set/position
            # Check for consecutive position_in_set values matching the suite
            ...
        elif suite.match_mode == "bookend":
            # Find shows where first and last songs appear in same set
            ...
    return count
```

**Search integration:** When query mentions a suite name (e.g., "best Mike's Groove"), resolve to the suite definition, then search for shows where the suite was detected. Return the `suite_instances` as grouped results with combined duration.

**Scope:** Sprint 4. Table creation + detection + query resolution = 3-4 days.

### 3.3 Phish-Only Show Filtering

**Problem:** The database includes some Trey Anastasio Band, Ghosts of the Forest, and other side project shows from Phish.net. These confuse results when fans ask about "Phish."

**Solution:** Add a `band` column to the `shows` table.

```sql
ALTER TABLE shows ADD COLUMN band VARCHAR(100) NOT NULL DEFAULT 'Phish';
```

**Implementation:**

1. Backfill from Phish.net API `artist_name` or `artist_id` field during ingestion
2. Default filter in hybrid search: `band = 'Phish'` unless the query explicitly mentions a side project
3. Query understanding: detect "TAB" / "Trey Anastasio Band" / "Ghosts of the Forest" and remove the Phish-only filter

**Scope:** Sprint 4. Migration + filter update = 1 day.

### 3.4 Bustout Surfacing (US-031)

**Problem:** The `performances.gap` field is already populated, but it's not surfaced in retrieval documents, query understanding, or the UI.

**Solution:** Surface gap data through the full stack.

**Implementation:**

1. **Retrieval documents:** Already partially done — `generate_performance_docs` includes gap > 20. Lower the threshold to include all gaps, and add explicit "bustout" language for gap > 50:
   ```python
   if perf.gap and perf.gap > 50:
       parts.append(f"BUSTOUT: First {song_name} in {perf.gap} shows!")
   elif perf.gap and perf.gap > 10:
       parts.append(f"Gap: {perf.gap} shows since last {song_name}.")
   ```

2. **Query understanding:** Already parses "bustout" as a structural term. Map to filter:
   ```python
   if "bustout" in parsed.structural:
       filters["min_gap"] = 50  # new filter
   ```

3. **New filter in `_build_filter_sql`:**
   ```python
   if filters.get("min_gap"):
       clauses.append("rd.gap >= :min_gap")
       params["min_gap"] = filters["min_gap"]
   ```

4. **Denormalize gap to `retrieval_documents`:** Add `gap INTEGER` column. Populate from `performances.gap` during doc generation.

5. **Frontend:** Show a "bustout" badge on result cards when gap > 50. Show detail page highlights bustouts in the setlist.

6. **AI answer context:** Include bustout significance in the answer prompt: "This was the first Harpua in 48 shows, making it a significant bustout."

**Scope:** Sprint 4. Mostly plumbing existing data through the stack = 2 days.

---

## 4. New Features Technical Design

### 4.1 "More Like This" Similarity Search (US-036)

**Problem:** Once a fan finds a jam they love, there's no way to find similar ones.

**Solution:** Use the existing embedding for a known performance as the query vector for a nearest-neighbor search.

**Approach:**

1. **New API endpoint: `POST /search/similar`**
   ```python
   class SimilarRequest(BaseModel):
       document_id: str            # ID of the source retrieval document
       filters: SearchFilters = SearchFilters()
       limit: int = Field(10, ge=1, le=50)

   @router.post("/search/similar", response_model=SearchResponse)
   async def similar(request: SimilarRequest, db: AsyncSession = Depends(get_db)):
       # 1. Fetch the source document's embedding
       embedding = await _get_embedding(request.document_id, db)
       # 2. Run dense-only search (no sparse needed — we have a real vector)
       # 3. Exclude the source document
       # 4. Apply filters
       # 5. Optionally rerank with Cohere
       return results
   ```

2. **Dense-only search function:**
   ```python
   async def vector_similarity_search(
       db: AsyncSession,
       embedding: list[float],
       exclude_id: str,
       filters: dict,
       limit: int = 10,
   ) -> list[dict]:
       """Find documents most similar to a given embedding vector."""
       where_clause, params = _build_filter_sql(filters)
       sql = text(f"""
           SELECT rd.id::text
           FROM document_embeddings de
           JOIN retrieval_documents rd ON rd.id = de.document_id
           WHERE rd.id::text != :exclude_id
             AND {where_clause}
           ORDER BY de.embedding <=> cast(:query_vec as vector)
           LIMIT :limit
       """)
       # ...
   ```

3. **Frontend:** Add a "More like this" button to each search result card. Clicking it calls `/search/similar` with the document ID and any active filters.

**Key design decision:** Use the existing embedding directly rather than re-embedding a text description. This is faster (no API call), cheaper, and semantically accurate — the embedding already encodes the performance's character.

**Scope:** Sprint 5. Backend endpoint = 1 day, frontend button + results = 1 day.

### 4.2 Comparison Mode (US-037)

**Problem:** Fans love to debate "Tahoe Tweezer vs. Went Gin." The system should support side-by-side comparisons.

**Approach:**

1. **Query understanding:** Detect comparison patterns:
   ```python
   COMPARE_PATTERN = re.compile(
       r"^compare\s+(.+?)\s+(?:to|vs?\.?|versus|with|and)\s+(.+)$",
       re.IGNORECASE
   )
   # Also detect: "X vs Y", "X versus Y"
   ```

2. **Resolution flow:**
   - Parse the two entities from the query
   - Resolve each through nickname_lookup first, then alias resolution, then embedding search
   - Fetch both performance documents with full metadata

3. **New API endpoint: `POST /compare`**
   ```python
   class CompareRequest(BaseModel):
       query: str                      # "compare Tahoe Tweezer to Went Gin"
       performance_a: str | None = None  # optional: pre-resolved document ID
       performance_b: str | None = None  # optional: pre-resolved document ID

   class CompareResponse(BaseModel):
       performance_a: PerformanceDetail
       performance_b: PerformanceDetail
       comparison: str | None = None    # AI-generated comparison
       metadata: dict = Field(default_factory=dict)
   ```

4. **PerformanceDetail model:**
   ```python
   class PerformanceDetail(BaseModel):
       id: str
       song_name: str
       show_date: str
       venue: str
       duration: int | None
       set_number: int
       position_in_set: int
       rating: float | None
       is_jamchart: bool
       jamchart_description: str | None
       vibe_description: str | None    # from 2.1
       jam_type: str | None            # from 2.2
       tags: list[str] | None
       phishin_track_url: str | None
       gap: int | None
   ```

5. **AI comparison prompt:**
   ```
   Compare these two Phish performances for a knowledgeable fan.
   Highlight what makes each version unique — the jam style, peak moments,
   musical territory explored, and why a fan might prefer one over the other.
   Be specific and opinionated. Reference concrete musical details.

   Performance A: {detail_a}
   Performance B: {detail_b}
   ```

6. **Frontend:** Side-by-side card layout with visual diff highlights (longer duration bolded, higher rating highlighted, etc.). AI comparison text below.

**Scope:** Sprint 6. Backend = 2 days, frontend = 2 days.

### 4.3 Positional Queries (US-033)

**Problem:** "Shows where Antelope closed the second set" or "what did they play after Hood in fall 97."

**Approach:**

1. **Query understanding additions:**
   ```python
   # Positional patterns
   POSITION_OPENER = re.compile(r"\bopen(?:er|ed|ing|s)?\s+(?:the\s+)?(?:first|1st|second|2nd|third|3rd)?\s*set\b", re.IGNORECASE)
   POSITION_CLOSER = re.compile(r"\bclos(?:er|ed|ing|es)?\s+(?:the\s+)?(?:first|1st|second|2nd|third|3rd)?\s*set\b", re.IGNORECASE)
   AFTER_SONG = re.compile(r"\bafter\s+(.+?)(?:\s+in|\s+during|\s+from|\s*$)", re.IGNORECASE)
   BEFORE_SONG = re.compile(r"\bbefore\s+(.+?)(?:\s+in|\s+during|\s+from|\s*$)", re.IGNORECASE)
   ```

2. **ParsedQuery extensions:**
   ```python
   @dataclass
   class ParsedQuery:
       # ... existing fields ...
       position_filter: str | None = None  # "opener", "closer"
       position_set: int | None = None     # which set
       after_song: str | None = None       # "after Hood"
       before_song: str | None = None      # "before Slave"
   ```

3. **Filter implementation:** Positional queries translate to SQL against the denormalized `set_number` and `position_in_set` columns already on `retrieval_documents`:
   ```python
   if filters.get("position") == "opener":
       clauses.append("rd.position_in_set = 1")
   if filters.get("position") == "closer":
       # Closer = last song in the set. Requires a subquery:
       clauses.append("""rd.position_in_set = (
           SELECT MAX(p2.position_in_set)
           FROM performances p2
           WHERE p2.show_id = rd.show_id AND p2.set_number = rd.set_number
       )""")
   if filters.get("position_set"):
       clauses.append("rd.set_number = :position_set")
       params["position_set"] = filters["position_set"]
   ```

4. **"After/before" queries:** These require a join against the `performances` table:
   ```python
   if filters.get("after_song"):
       # Find performances that follow the named song in the same show
       clauses.append("""EXISTS (
           SELECT 1 FROM performances p_prev
           JOIN songs s_prev ON p_prev.song_id = s_prev.id
           WHERE p_prev.show_id = rd.show_id
             AND s_prev.name = :after_song
             AND (p_prev.set_number < rd.set_number
                  OR (p_prev.set_number = rd.set_number
                      AND p_prev.position_in_set = rd.position_in_set - 1))
       )""")
       params["after_song"] = filters["after_song"]
   ```

**Scope:** Sprint 5. Query understanding + filter SQL = 2-3 days.

### 4.4 Guided Discovery / "Start Here" (US-035)

**Problem:** New fans don't know what to search for. The landing page needs curated entry points.

**Approach:**

1. **Curated collections as stored queries:** Rather than building a CMS, define collections as JSON config that maps to pre-built search queries:

   ```python
   # backend/phishjams/discovery/collections.py
   COLLECTIONS = [
       {
           "id": "essential-jams",
           "title": "Essential Jams",
           "subtitle": "The versions every fan should hear",
           "query": "best jam chart",
           "filters": {"jamchart_only": True, "min_rating": 4.0},
           "limit": 20,
           "curated_ids": [...]  # optional: hand-picked document IDs for editorial control
       },
       {
           "id": "best-of-each-era",
           "title": "Best of Each Era",
           "subtitle": "Peak performances from 1.0 through 4.0",
           "children": [
               {"title": "1.0 Classics", "filters": {"era": "1.0", "jamchart_only": True}},
               {"title": "2.0 Explorations", "filters": {"era": "2.0", "jamchart_only": True}},
               {"title": "3.0 Highlights", "filters": {"era": "3.0", "jamchart_only": True}},
               {"title": "4.0 Standouts", "filters": {"era": "4.0", "jamchart_only": True}},
           ]
       },
       {
           "id": "starter-shows",
           "title": "Great Starter Shows",
           "subtitle": "Full shows that showcase what Phish does best",
           "curated_ids": [...]  # hand-picked show summary doc IDs
       },
       {
           "id": "vibe-explorer",
           "title": "Explore by Vibe",
           "subtitle": "What are you in the mood for?",
           "children": [
               {"title": "Blissful & Uplifting", "query": "bliss peak euphoric jams"},
               {"title": "Dark & Menacing", "query": "dark evil heavy jams"},
               {"title": "Funky Grooves", "query": "funky cowfunk groovy dance jams"},
               {"title": "Ambient & Spacey", "query": "ambient spacey ethereal floating jams"},
           ]
       },
   ]
   ```

2. **New API endpoint: `GET /discovery/collections`**
   Returns the collection definitions. Frontend renders them as cards on the landing page.

3. **New API endpoint: `GET /discovery/collections/{id}`**
   Executes the collection's query/filters and returns results. For curated collections with `curated_ids`, fetches those specific documents directly.

4. **Frontend:** Landing page below the search bar shows 3-5 collection cards with icons/images. Clicking a card navigates to `/search?collection={id}` which shows results with a contextual header.

**Scope:** Sprint 5. Backend config + endpoints = 1 day, frontend cards + collection pages = 2 days.

---

## 5. Evaluation Framework

### 5.1 Gold Query Test Set

**Problem:** We have no systematic way to measure retrieval quality. Changes are evaluated by vibes.

**Solution:** Build a gold test set of 50 queries with expected results, scored automatically on every change.

**Test set design:**

| Category | Count | Examples |
|----------|-------|---------|
| Specific performance | 10 | "Tahoe Tweezer", "12/31/95 Mike's Song" |
| Song + era | 8 | "best Hood 1997", "3.0 Tweezers" |
| Vibe/style | 8 | "dark ambient jams", "cowfunk", "bliss peak jams" |
| Segue/transition | 5 | "DWD > Gin", "best segues into Slave" |
| Positional | 5 | "Antelope closers", "what opened the second set at Big Cypress" |
| Bustout/gap | 4 | "biggest bustouts 2023", "longest Fluffhead gaps" |
| Comparison | 3 | "compare Tahoe Tweezer to Went Gin" |
| Suite | 3 | "best Mike's Groove", "longest Forbin > Mockingbird" |
| Factual | 4 | "how many times has Harpua been played", "when did they debut Sigma Oasis" |

**File format:**

```json
// tests/eval/gold_queries.json
[
    {
        "id": "q001",
        "query": "Tahoe Tweezer",
        "category": "specific_performance",
        "expected_results": [
            {"show_date": "2013-07-31", "song_name": "Tweezer", "must_rank": 1}
        ],
        "expected_filters": {"song": "Tweezer"},
        "notes": "Should resolve nickname and return the specific performance"
    },
    {
        "id": "q002",
        "query": "dark ambient jams",
        "category": "vibe",
        "expected_results": [
            {"song_name": "Tweezer", "show_date": "2003-07-29", "must_rank_within": 5},
            {"song_name": "Down with Disease", "show_date": "1997-07-02", "must_rank_within": 10}
        ],
        "expected_vibes": ["dark", "ambient"],
        "notes": "Should find jam-charted performances with dark/ambient character"
    }
]
```

### 5.2 Retrieval Quality Metrics

**Metrics computed per query:**

| Metric | Definition | Target |
|--------|-----------|--------|
| **Hit@1** | Is the best expected result in position 1? | > 60% |
| **Hit@5** | Is at least one expected result in the top 5? | > 80% |
| **MRR** (Mean Reciprocal Rank) | 1/rank of the first relevant result, averaged | > 0.5 |
| **NDCG@10** | Normalized Discounted Cumulative Gain | > 0.6 |
| **Filter accuracy** | Did query understanding produce the correct filters? | > 90% |

**Implementation:**

```python
# tests/eval/retrieval_eval.py
async def evaluate_retrieval(gold_path: str = "tests/eval/gold_queries.json"):
    """Run gold queries through the search pipeline and compute metrics."""
    gold = json.load(open(gold_path))
    results = {}
    for query_spec in gold:
        search_results = await hybrid_search(db, query_spec["query"])
        results[query_spec["id"]] = {
            "hit_at_1": _check_hit(search_results, query_spec, k=1),
            "hit_at_5": _check_hit(search_results, query_spec, k=5),
            "mrr": _compute_mrr(search_results, query_spec),
            "ndcg_at_10": _compute_ndcg(search_results, query_spec, k=10),
        }
    # Aggregate and report
    ...
```

**Run cadence:** After any change to retrieval documents, embeddings, query understanding, or search logic.

### 5.3 Answer Faithfulness Evaluation

**Problem:** We need to verify the AI doesn't hallucinate dates, venues, or claims not in the retrieved context.

**Approach: LLM-as-judge with Claude Haiku:**

For each gold query that triggers an AI answer:
1. Capture the answer and the retrieved documents
2. Send to Haiku with a judge prompt:
   ```
   You are evaluating an AI answer about Phish concerts.
   Given the retrieved context and the generated answer, check:
   1. Are all dates mentioned in the answer present in the context? (Y/N)
   2. Are all venue names accurate per the context? (Y/N)
   3. Does the answer make claims not supported by the context? (list them)
   4. Overall faithfulness score: 1-5

   Context: {retrieved_docs}
   Answer: {generated_answer}
   ```
3. Store results and flag any answer with faithfulness < 4

**Target:** > 90% of answers score faithfulness 4+.

### 5.4 Automated Regression Testing

**Implementation:**

1. **CI integration:** `pytest tests/eval/` runs the gold query evaluation. Requires a test database with the full dataset (or a representative subset).

2. **Baseline snapshots:** Store metric baselines in `tests/eval/baselines.json`. The test fails if any aggregate metric drops below the baseline by more than 5%.

3. **Practical compromise for dev:** Since this requires a live database, run the eval suite as a manual command (not in CI initially):
   ```bash
   python -m phishjams.eval.run --gold tests/eval/gold_queries.json --output tests/eval/results/
   ```

4. **Report format:** Markdown report with per-category breakdowns and delta from baseline.

**Scope:** Sprint 6. Gold set curation = 2 days, eval harness = 2 days, faithfulness judge = 1 day.

---

## 6. Architecture Changes

### 6.1 New Tables

| Table | Purpose | Sprint |
|-------|---------|--------|
| `jam_suites` | Reference table of known multi-song suites | 4 |
| `suite_instances` | Detected suite occurrences in shows | 4 |

### 6.2 Schema Modifications

| Table | Change | Sprint |
|-------|--------|--------|
| `retrieval_documents` | Add `vibe_description TEXT` | 4 |
| `retrieval_documents` | Add `jam_type VARCHAR(20)` | 4 |
| `retrieval_documents` | Add `gap INTEGER` | 4 |
| `performances` | Add `jam_type VARCHAR(20)` | 4 |
| `shows` | Add `band VARCHAR(100) NOT NULL DEFAULT 'Phish'` | 4 |

### 6.3 New Indexes

```sql
-- Jam type filtering
CREATE INDEX idx_rd_jam_type ON retrieval_documents (jam_type) WHERE jam_type IS NOT NULL;

-- Gap/bustout filtering
CREATE INDEX idx_rd_gap ON retrieval_documents (gap) WHERE gap IS NOT NULL;

-- Band filtering
CREATE INDEX idx_shows_band ON shows (band);

-- Suite instance lookup
CREATE INDEX idx_suite_instances_show ON suite_instances (show_id);
CREATE INDEX idx_suite_instances_suite ON suite_instances (suite_id);
```

### 6.4 New API Endpoints

| Endpoint | Method | Purpose | Sprint |
|----------|--------|---------|--------|
| `POST /search/similar` | POST | "More like this" vector search | 5 |
| `POST /compare` | POST | Side-by-side performance comparison | 6 |
| `GET /discovery/collections` | GET | List curated discovery collections | 5 |
| `GET /discovery/collections/{id}` | GET | Get collection results | 5 |

### 6.5 Modified API Endpoints

| Endpoint | Change | Sprint |
|----------|--------|--------|
| `POST /search` | Add `jam_type`, `min_gap`, `band` filters | 4 |
| `POST /ask` | Add reranking step, graph expansion, bustout context | 4-5 |

### 6.6 New Backend Modules

| Module | Purpose | Sprint |
|--------|---------|--------|
| `phishjams/enrichment/vibe_descriptions.py` | LLM batch job for vibe descriptions | 4 |
| `phishjams/enrichment/type_classifier.py` | Type I/II classification (piggybacks on vibe job) | 4 |
| `phishjams/enrichment/suite_detector.py` | Scan setlists for suite patterns | 4 |
| `phishjams/search/rerank.py` | Cohere reranking integration | 4 |
| `phishjams/search/expansion.py` | Graph expansion (segue, suite, set context) | 5 |
| `phishjams/discovery/collections.py` | Curated collection definitions | 5 |
| `phishjams/eval/runner.py` | Gold query evaluation harness | 6 |
| `phishjams/eval/faithfulness.py` | Answer faithfulness judge | 6 |

### 6.7 New Frontend Components

| Component | Purpose | Sprint |
|-----------|---------|--------|
| `MoreLikeThisButton` | Button on result cards triggering similarity search | 5 |
| `DiscoveryCards` | Landing page curated collection cards | 5 |
| `CollectionHeader` | Contextual header for collection result pages | 5 |
| `ComparisonView` | Side-by-side performance comparison layout | 6 |
| `BustoutBadge` | Visual badge for bustout performances | 4 |
| `SuiteGroup` | Visual grouping of suite songs in setlist/results | 4 |
| `JamTypeBadge` | Type I/II/Mixed badge on result cards | 4 |

### 6.8 Environment Variables

| Variable | Purpose | Sprint |
|----------|---------|--------|
| `COHERE_API_KEY` | Cohere reranking API key | 4 |
| `COHERE_RERANK_ENABLED` | Toggle reranking (default: true) | 4 |
| `VIBE_ENRICHMENT_MODEL` | LLM model for vibe descriptions (default: claude-haiku) | 4 |

---

## 7. Sprint Mapping

### Sprint 4 — Retrieval Quality & Data Enrichment (highest impact)

| Task | Story | Estimate | Priority |
|------|-------|----------|----------|
| Vibe description enrichment batch job | — | 3 days | P0 |
| Type I/II classification (same LLM call) | — | included above | P0 |
| Cohere reranking integration | — | 2 days | P0 |
| Nickname lookup seeding (45 entries) | US-037 dep | 2 days | P0 |
| Bustout surfacing (gap -> docs, filters, UI) | US-031 | 2 days | P0 |
| Jam suite tables + detection | US-032 | 3 days | P1 |
| Phish-only show filtering | — | 1 day | P1 |
| Schema migrations (5 column adds, 2 tables) | — | 1 day | P0 |
| Re-embed enriched documents | — | 1 day | P0 |

**Sprint 4 goal:** Retrieval quality step-change. Vibe queries work. Reranking improves ordering. Nicknames resolve. Bustouts surface.

### Sprint 5 — Exploration Features

| Task | Story | Estimate | Priority |
|------|-------|----------|----------|
| "More Like This" API + frontend | US-036 | 2 days | P1 |
| Positional query understanding + filters | US-033 | 3 days | P1 |
| Graph expansion (segue, set context) | — | 2 days | P1 |
| Guided discovery collections + frontend | US-035 | 3 days | P1 |
| Guest sit-in search | US-034 | 2 days | P2 |

**Sprint 5 goal:** Fans can explore beyond search. Discovery paths for new fans. Positional queries work.

### Sprint 6 — Comparison & Evaluation

| Task | Story | Estimate | Priority |
|------|-------|----------|----------|
| Comparison mode API + frontend | US-037 | 4 days | P0 |
| Gold query test set (50 queries) | — | 2 days | P0 |
| Evaluation harness + metrics | — | 2 days | P0 |
| Answer faithfulness judge | — | 1 day | P1 |
| Baseline snapshot + regression testing | — | 1 day | P1 |

**Sprint 6 goal:** Comparison mode ships. We can measure quality and prevent regressions.

---

## Appendix A: Estimated Costs

| Item | Volume | Cost |
|------|--------|------|
| Vibe descriptions (Haiku) | ~2,500 calls x 300 tokens | ~$0.75 |
| Re-embedding enriched docs (OpenAI) | ~2,500 docs | ~$0.05 |
| Cohere reranking (per query) | 25 docs/query | ~$0.002/query |
| Answer faithfulness eval (Haiku) | 50 gold queries | ~$0.15 |
| **Monthly reranking at 1k queries/day** | 30k queries | **~$60/month** |

All costs are manageable. The most expensive ongoing cost is Cohere reranking, which can be toggled off if needed.

## Addendum: Review-Enriched Classification Strategy (2026-04-13)

> This addendum supersedes section 2.1's original LLM classification approach.

### Problem Discovered

The original vibe classification only used jam chart descriptions as input. Testing revealed:
1. Performance docs at 46 tokens are too thin for vibe-based embedding search
2. We have **16,194 reviews** with rich vibe language that we're barely using
3. Reviews mention "funk" 3,164 times, "hose" 2,993 times, "groove" 2,598 times
4. Reviews bridge the gap between editorial jam chart language and fan search language

### Revised Approach: Review-Enriched Pipeline

**Step 1: Review-enriched vibe classification**
- Input to Haiku: jam chart description + top 2 review excerpts mentioning the song
- This gives the classifier both the editorial AND fan perspectives
- Produces richer, more accurate vibe tags and descriptions

**Step 2: Inject review excerpts into performance docs**
- For each performance, extract sentences from reviews that mention the song name
- Add 1-2 most vibe-relevant review sentences to the performance retrieval doc
- Performance docs go from ~46 tokens to ~150+ tokens

**Step 3: Generate show-level review summaries (new doc type)**
- For shows with 5+ reviews, use Haiku to generate a ~200-token "fan consensus"
- New `review_summary` retrieval doc type
- Helps with queries like "what's the consensus on 12/2/97"

**Step 4: Re-embed all enriched documents**
- Regenerate all 42K+ retrieval docs with new content
- Re-embed with OpenAI text-embedding-3-small
- Cost: ~$0.10

### Data Analysis

| Metric | Value |
|--------|-------|
| Total reviews | 16,194 |
| Shows with reviews | 2,395 |
| Median reviews per show | 5 |
| Avg review length | 1,510 chars (~300 tokens) |
| Reviews mentioning "funk" | 3,164 (20%) |
| Reviews mentioning "hose" | 2,993 (18%) |
| Reviews mentioning "groove" | 2,598 (16%) |
| Reviews mentioning "space/spacey" | 1,928 (12%) |
| Reviews mentioning "dark" | 1,562 (10%) |
| Reviews mentioning "type II" | 830 (5%) |

### Cost Estimate

| Item | Cost |
|------|------|
| Vibe classification (5,043 calls with reviews) | ~$1.00 |
| Review summaries (2,395 shows) | ~$0.50 |
| Re-embedding | ~$0.10 |
| **Total** | **~$1.60** |

---

## Appendix B: Risk Register

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| LLM vibe descriptions hallucinate styles not in the original jam | Medium | Medium | Prompt constrains output to information derivable from jam chart notes; human spot-check 50 samples |
| Type I/II classification disagrees with community consensus | Medium | Low | Classification is advisory, not authoritative. Show "AI-classified" label. Allow community corrections in Phase 3 |
| Cohere reranking adds latency | Low | Medium | 25-doc rerank adds ~200ms. Acceptable for search. Can be disabled per-query |
| Nickname seeding misses popular names | High | Low | Start with 45, add more based on user feedback. Easy to extend via migration |
| Suite detection false positives | Low | Low | Conservative matching — require exact consecutive songs. Manual review of edge cases |
