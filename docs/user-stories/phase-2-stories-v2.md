# Phase 2 User Stories v2 — Editorial-Quality Retrieval

> Sprints 4-6 | 14 stories | Last updated: 2026-04-12
> Revision: v2 — incorporates Phase 1 learnings and customer review feedback

---

## Phase 1 Learnings That Shape This Plan

1. **Vibe/style queries are the biggest gap.** Embeddings match literal word overlap ("cowfunk" returns Funky Bitch) instead of jam style. The Tagin' Project's 22 tags are about recording/event metadata (Bustout, Debut, SBD), NOT jam vibes. There is no "Funky", "Dark", "Ambient" tag in the source data. We need to generate vibe classifications ourselves.
2. **Type I vs Type II is a known gap.** The data doesn't distinguish them, but this is the single most important vocabulary in how fans describe jams.
3. **Retrieval document quality drives everything.** The AI synthesizes jam chart descriptions well, but needs richer source documents that describe vibes, energy arcs, and jam style.
4. **Nickname resolution is partially working** via year+song filters but not formalized with a curated lookup table.
5. **Gap/bustout data already exists** in the `performances.gap` field from Phish.net API — just needs UI surfacing and query support, not computation.
6. **Segue edges already exist** in the database — jam suite detection is simpler than originally scoped.
7. **Side project noise.** 4,482 shows in DB includes TAB, Mike Gordon, etc. — these pollute results for Phish-specific queries.
8. **Cohere reranking was deferred** from Sprint 3 and needs to be scheduled.

---

## Personas

| Persona | Description |
|---------|-------------|
| **The Vet** | 20+ year fan, 100+ shows, knows the catalog deeply, wants overlooked gems and data-backed opinions |
| **The Explorer** | Newer fan (1-5 years), overwhelmed by the catalog, wants curated entry points and guided discovery |
| **The Archivist** | Obsessed with details — dates, setlists, transitions, teases. Wants precise factual answers with citations |
| **The Vibes Seeker** | Searches by mood/energy — "dark ambient," "peak bliss," "cowfunk." Wants jams that match a feeling |
| **Dev Team** | The engineering team building and operating the platform |

---

## Sprint 4 — Retrieval Quality & Data Enrichment

Sprint 4 is the highest-leverage sprint in the entire roadmap. Phase 1 proved the search pipeline works for specific queries (song + year), but vibe-based retrieval is broken because the source documents lack vibe vocabulary. This sprint fixes the foundation.

### US-040: LLM-Derived Vibe Classification for Performances (NEW)

**Story:** As a Vibes Seeker, I want performances classified by jam style and mood so that searching for "dark ambient" or "cowfunk" returns genuinely matching results instead of literal keyword matches.

**Why now:** This is the #1 gap from Phase 1. Vibe queries are the app's differentiator and they don't work yet. The Tagin' Project tags cover recording metadata, not jam style. We need to generate our own vibe vocabulary.

**Acceptance Criteria:**
- An LLM pipeline reads each jam-charted performance's existing data (jam chart description, show notes, song notes, review excerpts, duration, tags) and produces a structured vibe classification
- Vibe classification schema includes:
  - **Primary style** (1-2): Funky, Dark, Ambient, Bliss, Type II, Rager, Hose, Melodic, Psychedelic, Tension-and-Release, Groove, Machine-Gun Trey, Ethereal, Chaotic
  - **Energy arc**: text description of the jam's shape (e.g., "slow build to peak bliss", "immediate rager", "patient groove that dissolves into space")
  - **Mood tags** (1-4): free-form mood descriptors (e.g., "joyful", "menacing", "transcendent", "hypnotic")
  - **Intensity** (1-5 scale): average energy level
  - **Confidence** (high/medium/low): how much source material informed the classification
- Classifications are stored in a `vibe_classifications` table linked to performances
- At minimum, all jam-charted performances (~1,200) are classified
- Vibe terms are injected into retrieval documents so embeddings capture them
- Retrieval documents are re-embedded after enrichment
- Validation: 10 representative vibe queries tested before/after enrichment:
  - "dark ambient jams" should NOT return Funky Bitch
  - "cowfunk groove" should return jams described as funky/groovy, not just songs with "funk" in the name
  - "hose" should return locked-in groove jams
  - "machine gun Trey" should return aggressive, fast-picking peak jams
  - "bliss jam" should return euphoric, soaring jams
  - "slow build to peak" should return tension-and-release jams
  - "deep space exploration" should favor long (15+ min) ambient jams
  - "rager" should return high-energy aggressive jams
  - "chill road trip jams" should return mellow, melodic performances
  - "I want to feel like I'm floating" should return ethereal/ambient jams

**Sprint:** 4
**Priority:** P0
**Dependencies:** US-013 (performance documents), US-014 (embeddings)
**Estimate:** Large — LLM pipeline, new table, re-embedding

---

### US-041: Type I / Type II Jam Classification (NEW)

**Story:** As a Vet, I want performances classified as Type I (stays in the song's key/structure) or Type II (leaves the song's structure entirely) so that I can search specifically for deep exploratory jams vs. tight composed jams.

**Why now:** Type I/II is the most fundamental vocabulary fans use to describe jams. Phase 1 has no way to distinguish them.

**Acceptance Criteria:**
- LLM classification pipeline (can share infrastructure with US-040) assigns Type I, Type II, or Hybrid to each jam-charted performance
- Classification considers: duration (Type II jams tend to be longer), jam chart description language, song identity (some songs almost always go Type II — Ghost, Tweezer, DWD — while others rarely do)
- A heuristic baseline is established: performances over 15 minutes on known "vehicle" songs default to Type II candidate; performances under 8 minutes on traditionally composed songs default to Type I candidate
- LLM refines heuristic using jam chart descriptions
- Type I/II classification is stored on the performance or vibe_classifications table
- Query understanding (US-019) recognizes "Type I" and "Type II" as filter terms
- Search for "Type II Ghost" returns extended exploratory Ghosts, not standard versions
- Type I/II is displayed on performance cards and show detail pages

**Sprint:** 4
**Priority:** P0
**Dependencies:** US-040 (shared classification infrastructure)
**Estimate:** Medium — piggybacks on US-040's pipeline

---

### US-042: Retrieval Document Enrichment (NEW)

**Story:** As a Dev Team member, I want retrieval documents to include vibe classifications, Type I/II labels, energy arc descriptions, and richer contextual language so that semantic search captures the full character of each performance.

**Why now:** Phase 1 proved that retrieval quality is the bottleneck. The AI synthesizes well from good documents, but the documents themselves lack the vocabulary fans use.

**Acceptance Criteria:**
- Performance retrieval documents (US-013) are regenerated to include:
  - Vibe style tags and mood tags from US-040
  - Energy arc description from US-040
  - Type I/II classification from US-041
  - Duration context ("extended 23-minute exploration" vs "tight 7-minute version")
  - Bustout context when gap > 50 ("first time played in 147 shows")
- Show summary documents (US-012) are regenerated to include:
  - Aggregated vibe summary ("this show features dark, exploratory jamming in the second set")
  - Highlight of any Type II jams
  - Bustout callouts
- All retrieval documents are re-embedded after regeneration
- A/B comparison on 10 test queries shows measurably better results with enriched documents
- Document token counts remain within bounds (performance: 300-800, show: 500-1200)

**Sprint:** 4
**Priority:** P0
**Dependencies:** US-040, US-041
**Estimate:** Medium — document templates + re-embedding pipeline

---

### US-043: Phish-Only Show Filtering (NEW)

**Story:** As a Vet, I want search results to default to Phish shows only, with an option to include side projects (TAB, Mike Gordon Band, Trey Anastasio Band, etc.) so that results are not polluted by non-Phish performances.

**Why now:** The DB contains 4,482 shows including side projects. These add noise to every query. Quick win with high impact.

**Acceptance Criteria:**
- Shows are tagged with an `artist` or `is_phish` flag distinguishing Phish from side projects
- Search API defaults to Phish-only results
- An explicit filter `include_side_projects=true` returns all artists
- Side project shows are identified by artist name or tour association from the source data
- Show detail pages display the artist when it is not Phish
- Side project count: document how many of the 4,482 shows are non-Phish

**Sprint:** 4
**Priority:** P1
**Dependencies:** US-006 (show data)
**Estimate:** Small — data tagging + filter addition

---

### US-044: Cohere Reranking Integration (DEFERRED from Sprint 3)

**Story:** As a Dev Team member, I want a Cohere-based reranking stage that rescores retrieval candidates so that the final results presented to users are more precisely relevant to their query.

**Why now:** Deferred from Sprint 3 (US-020). With enriched documents from US-040-042, reranking will be even more effective because there is more signal for the reranker to work with.

**Acceptance Criteria:**
- After initial retrieval returns top 50 candidates, Cohere Rerank API rescores them
- Reranker model: Cohere `rerank-v3.5` or latest available
- Final top-K results (default 10) are returned after reranking
- Reranking adds no more than 500ms to total response time
- A/B comparison shows reranked results are subjectively better on at least 10 test queries (the same 10 from US-040 validation)
- Reranking can be disabled via API parameter for comparison/debugging
- Cost per query is tracked and logged
- Fallback: if Cohere API is unavailable, results are returned without reranking (graceful degradation)

**Sprint:** 4
**Priority:** P1
**Dependencies:** US-015 (search API), US-042 (enriched documents)
**Estimate:** Medium — API integration + evaluation

---

## Sprint 5 — Catalog Intelligence & Exploration

Sprint 5 builds user-facing features on top of Sprint 4's enriched data. These are the features that make the app feel like it truly understands Phish.

### US-031: Song Gap / Bustout Surfacing (REVISED)

**Story:** As a Vet, I want to see how many shows elapsed between performances of a song so that I can identify bustouts and appreciate their significance.

**Revision notes:** Original story assumed gap data needed to be computed. Phase 1 revealed that the `gap` field already exists on performances from the Phish.net API. This is now a UI + query story, not a data pipeline story. Significantly reduced scope.

**Acceptance Criteria:**
- Show detail page displays the gap count next to each performance (e.g., "Gap: 147 shows")
- Performances with gap > 50 are visually highlighted as bustouts
- AI answers reference bustout significance when relevant ("this was the first Harpua in 147 shows")
- Dedicated bustout queries work: "biggest bustouts of 2023", "when was the last Fluffhead before Baker's Dozen"
- Query understanding (US-019) recognizes "bustout" as a filter/intent term
- Bustout data is already in retrieval documents (from US-042 enrichment)
- A "bustouts" sort option: results can be sorted by gap size

**Sprint:** 5
**Priority:** P0
**Dependencies:** US-042 (bustout context in retrieval docs), US-006 (gap field in performances)
**Estimate:** Small-Medium — UI work + query understanding update

---

### US-032: Multi-Song Jam Suites (REVISED)

**Story:** As a Vet, I want to search for multi-song suites (Mike's Groove, Forbin > Mockingbird) as unified jam vehicles so that the system understands these are single musical experiences.

**Revision notes:** Original story proposed a `jam_suites` reference table with suite detection logic. Phase 1 revealed that segue edges already exist in the database, making suite detection simpler — we just need a reference list of known suite patterns and can match against existing edge data.

**Acceptance Criteria:**
- A configuration file or seed table defines known multi-song vehicles:
  - Mike's Groove = Mike's Song > I Am Hydrogen > Weekapaug Groove
  - Forbin > Mockingbird = Colonel Forbin's Ascent > Fly Famous Mockingbird
  - Tweezer ... Tweezer Reprise (bookend pattern, may have songs between)
  - Curtain > Curtain With (The Curtain > The Curtain With)
  - Other community-recognized suites (at least 8 total)
- Suite detection uses existing `edges` table `segue_to` relationships to verify consecutive appearances
- Searching "best Mike's Groove" returns results spanning the full suite
- Suite instances are identified in show data and linked in retrieval documents
- Show detail page visually groups suite songs together (bracket, background color, or indentation)
- A retrieval document is generated per suite instance that describes the full arc

**Sprint:** 5
**Priority:** P1
**Dependencies:** US-006 (setlist data), edges table
**Estimate:** Medium — suite detection logic + retrieval doc generation

---

### US-045: Nickname Lookup Seeding (NEW)

**Story:** As a Vet, I want famous performance nicknames (Tahoe Tweezer, Went Gin, IT Ghost) to resolve correctly and completely so that the app speaks the community's language.

**Why now:** Phase 1 implemented partial nickname resolution via year+song heuristics, but it's unreliable. A curated, seeded lookup table is needed for the nicknames that matter most.

**Acceptance Criteria:**
- A `nickname_lookup` table or configuration maps community nicknames to specific (show_date, song) pairs
- Seeded with at least 50 famous performance nicknames, sourced from:
  - Phish.net jam chart entries (which frequently use location-based names)
  - Community consensus lists from Reddit r/phish, Phantasy Tour
  - Known named jams: Tahoe Tweezer, Went Gin, IT Ghost, Providence Bowie, Cypress Tweezer, Tower Jam, Prague Ghost, Amsterdam Gin, Riverport Gin, Deer Creek Disease, Fukuoka Jam, Bomb Factory Tweeprise, Island Tour [songs], Baker's Dozen [songs], etc.
- Nickname detection in query understanding boosts the matching performance to the top of results
- Nicknames work in combination with other queries ("jams like Tahoe Tweezer", "compare Went Gin to Amsterdam Gin")
- Nickname table is extensible — easy to add new entries as they emerge
- Validation: all 50 seeded nicknames resolve correctly in search

**Sprint:** 5
**Priority:** P0
**Dependencies:** US-018 (song alias resolution), US-019 (query understanding)
**Estimate:** Medium — data curation + lookup integration

---

### US-033: Positional / Setlist Structure Queries (UNCHANGED)

**Story:** As a Vet, I want to query by setlist position ("shows where Antelope closed the second set" or "what did they play after Hood in fall 97") so that I can explore set construction patterns.

**Acceptance Criteria:**
- Query understanding extracts positional terms: opener, closer, encore, "after [song]", "before [song]", set 1/2/3
- Search filters support: set number, position (opener/closer), and relative position (after/before a specific song)
- Results show full set context so the positional relationship is visible
- Common patterns are handled: "second set opener", "encore", "first set closer"

**Sprint:** 5
**Priority:** P1
**Dependencies:** US-019 (query understanding), US-006 (position_in_set data)
**Estimate:** Medium — query understanding extension + filter logic

---

### US-036: "More Like This" Similarity Search (UNCHANGED)

**Story:** As a Vibes Seeker, I want to click "more like this" on any search result to find similar performances so that I can go deeper into a vibe once I've found something I love.

**Acceptance Criteria:**
- Each search result card has a "More like this" action
- Clicking it runs a similarity search using the selected performance's embedding as the query vector
- Results are filtered to exclude the source performance
- Works in combination with active filters (e.g., "more like this, but from 1997")
- Results feel genuinely similar in mood/style, not just same-song results (enabled by vibe-enriched embeddings from Sprint 4)

**Sprint:** 5
**Priority:** P1
**Dependencies:** US-014 (embeddings), US-042 (enriched docs make similarity meaningful)
**Estimate:** Small — embedding lookup + UI button

---

## Sprint 6 — Discovery, Comparison & Evaluation

Sprint 6 delivers the features that make the app a daily destination, plus the evaluation infrastructure to measure and improve quality systematically.

### US-035: "Start Here" Guided Discovery (REVISED)

**Story:** As an Explorer, I want curated entry points on the landing page ("New to Phish?", "Essential Jams", "Best of Each Era") so that I don't have to know what to search for.

**Revision notes:** Original story assumed static editorial content. Phase 1 proved the AI generates great synthesis from good retrieval docs. Discovery paths can be powered by curated queries executed against the search backend, making them dynamic and self-updating as data improves.

**Acceptance Criteria:**
- Landing page includes 4-6 curated discovery paths below the search bar
- Each path is a pre-built query executed against the search API:
  - "New to Phish? Start here" -- curated first-timer shows (query: "best shows for someone new to Phish")
  - "Essential Jams" -- the consensus greatest performances (query: jam-charted, highest-rated, filtered to known vehicle songs)
  - "Best of Each Era" -- one standout show per era (1.0, 2.0, 3.0, 4.0)
  - "Deep Cuts & Sleepers" -- highly-rated performances of less popular songs
  - "Tonight's Vibe" -- rotating vibe-based query (dark ambient, cowfunk, bliss, etc.)
- Discovery paths are visually inviting — cards with imagery or color themes, not just text links
- Each path leads to a results page with a contextual header explaining the collection
- Results are cached and refreshed periodically (not computed on every page load)
- At least one path specifically targets the Explorer persona with explanatory language

**Sprint:** 6
**Priority:** P1
**Dependencies:** US-022 (search frontend), US-042 (enriched retrieval docs)
**Estimate:** Medium — UI design + curated query configuration

---

### US-037: Comparison Mode (REVISED)

**Story:** As a Vet, I want to compare two specific performances side-by-side so that I can see the differences in duration, ratings, notes, tags, and community consensus.

**Revision notes:** Now depends on US-045 (nickname seeding) for reliable nickname resolution in comparison queries. Vibe classifications from Sprint 4 make comparisons richer.

**Acceptance Criteria:**
- Query patterns like "compare X to Y" or "X vs Y" trigger comparison mode
- Comparison displays both performances with: date, venue, duration, rating, jam chart notes, tags, vibe classification (from US-040), Type I/II label (from US-041), energy arc description, review excerpts
- Differences are visually highlighted (which is longer, higher rated, darker/lighter vibe, etc.)
- Works with nicknames: "compare Tahoe Tweezer to Went Gin" (via US-045 lookup)
- Works with dates: "compare 12/31/95 Tweezer to 6/14/00 Tweezer"
- Comparison results include the AI's synthesis of what makes each version distinct, drawing on vibe and style data
- Comparison is shareable via URL (e.g., `/compare?a=1997-08-17-bathtub-gin&b=2013-07-31-tweezer`)

**Sprint:** 6
**Priority:** P0
**Dependencies:** US-019 (query understanding), US-045 (nickname lookup), US-040 (vibe data)
**Estimate:** Large — new UI mode + comparison logic + AI synthesis

---

### US-034: Guest Sit-In Search (UNCHANGED)

**Story:** As an Archivist, I want to search for shows where specific guests sat in so that I can track collaborations and special appearances.

**Acceptance Criteria:**
- Guest appearances are surfaced from the `edges` table (`guest_on` type) and show notes
- Search query "shows with [guest name]" returns shows where that guest appeared
- Show detail page lists guest performers when present
- Guest names are normalized (handle variations like "Carlos Santana" vs "Santana")
- Top guests are browsable (a list of known guests with show counts)

**Sprint:** 6
**Priority:** P2
**Dependencies:** US-007 (notes ingestion — guest info in show notes), edges table
**Estimate:** Medium — data extraction + search integration

---

### US-046: Gold Query Evaluation Set & Quality Metrics (NEW)

**Story:** As a Dev Team member, I want a gold standard evaluation set with expected results so that we can measure retrieval and answer quality objectively and track improvements over time.

**Why now:** Phase 1 was evaluated subjectively. Phase 2 adds significant retrieval changes (vibe enrichment, reranking, enriched documents). We need to measure whether these changes actually improve results, not just hope they do.

**Acceptance Criteria:**
- A gold evaluation set of at least 30 queries with expected results:
  - 10 specific queries (song + year/date): "best Tweezer 1997", "12/31/95 setlist"
  - 10 vibe/style queries: "dark ambient jams", "cowfunk groove", "hose", "machine gun Trey"
  - 5 nickname queries: "Tahoe Tweezer", "Went Gin", "IT Ghost"
  - 5 complex queries: "compare X to Y", "biggest bustouts of 2023", "Type II Ghost"
- Each query has 3-5 expected results (performances that MUST appear in top 10) and 1-2 anti-results (performances that should NOT appear)
- Automated evaluation script computes:
  - Recall@10 (what % of expected results appear in top 10)
  - nDCG@10 (are expected results ranked highly)
  - Anti-result hit rate (how often wrong results appear)
- Evaluation runs against the search API and produces a report
- Baseline metrics are established before Sprint 4 changes, then re-measured after each sprint
- Results are stored historically for trend tracking

**Sprint:** 6
**Priority:** P0
**Dependencies:** US-015 (search API)
**Estimate:** Medium — evaluation infrastructure + query curation

---

## Sprint-Story Summary

| Sprint | Story | Title | Priority | Estimate | Status |
|--------|-------|-------|----------|----------|--------|
| 4 | US-040 | LLM-Derived Vibe Classification | P0 | Large | NEW |
| 4 | US-041 | Type I / Type II Classification | P0 | Medium | NEW |
| 4 | US-042 | Retrieval Document Enrichment | P0 | Medium | NEW |
| 4 | US-043 | Phish-Only Show Filtering | P1 | Small | NEW |
| 4 | US-044 | Cohere Reranking Integration | P1 | Medium | DEFERRED from S3 |
| 5 | US-031 | Bustout Surfacing | P0 | Small-Med | REVISED |
| 5 | US-032 | Multi-Song Jam Suites | P1 | Medium | REVISED |
| 5 | US-045 | Nickname Lookup Seeding | P0 | Medium | NEW |
| 5 | US-033 | Positional / Setlist Queries | P1 | Medium | UNCHANGED |
| 5 | US-036 | "More Like This" Similarity | P1 | Small | UNCHANGED |
| 6 | US-035 | "Start Here" Guided Discovery | P1 | Medium | REVISED |
| 6 | US-037 | Comparison Mode | P0 | Large | REVISED |
| 6 | US-034 | Guest Sit-In Search | P2 | Medium | UNCHANGED |
| 6 | US-046 | Gold Query Eval Set & Metrics | P0 | Medium | NEW |

---

## Key Decisions & Rationale

### Why Sprint 4 is all about data enrichment (no user-facing features)

Sprint 4 has zero user-facing features. This is intentional. Phase 1 proved that retrieval quality is the constraint — the search pipeline and AI synthesis work well when the source documents are good. Sprint 4 invests entirely in making the source documents better. Every user-facing feature in Sprints 5-6 benefits from this foundation. Shipping flashy features on top of broken vibe search would disappoint users and waste the opportunity.

### Why vibe classification (US-040) is the top priority

The customer review identified vibes search as the #1 differentiator: "Phish.net already does factual lookup. Relisten and Phish.in already do recording access. The thing that does not exist yet is an AI that understands 'dark spacey jam' or 'peak bliss'." Phase 1 proved this doesn't work with current data. Fixing it is existential for the product.

### Why evaluation (US-046) is in Sprint 6, not Sprint 4

We need the enriched data from Sprint 4 to establish a meaningful baseline. Building eval infrastructure before the data improvements would measure the wrong thing. Sprint 6 timing lets us measure the cumulative impact of Sprints 4-5 changes.

### What moved out of Phase 2

- **Timeline/era browsing** (from original roadmap Sprint 5): Deferred to Phase 3. Nice-to-have UI feature that doesn't address core retrieval quality gaps.
- **Admin/editorial UI for data corrections** (from original roadmap Sprint 6): Deferred to Phase 3. We'll use direct database tools for corrections during Phase 2.
- **Jam segment generation** (from original roadmap Sprint 4): Partially absorbed into US-040 (energy arc descriptions) and US-042 (enriched documents). A dedicated segment-level retrieval system is deferred to Phase 3 audio integration.
- **Graph expansion in retrieval** (from original roadmap Sprint 4): Deferred. Current retrieval + reranking should be evaluated first before adding graph-based expansion.

### What was added based on Phase 1 learnings

| Story | Learning that prompted it |
|-------|--------------------------|
| US-040 (Vibe Classification) | Vibe queries return literal keyword matches instead of style matches |
| US-041 (Type I/II) | No way to distinguish exploratory vs. composed jams |
| US-042 (Doc Enrichment) | Retrieval docs lack the vocabulary fans actually use |
| US-043 (Phish-Only Filter) | Side project shows pollute results |
| US-044 (Cohere Rerank) | Deferred from Sprint 3 for timeline reasons |
| US-045 (Nickname Seeding) | Partial nickname resolution is unreliable |
| US-046 (Eval Set) | Phase 1 quality was evaluated subjectively — need metrics |

---

## Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| LLM vibe classification is inconsistent or wrong | Vibe search stays broken | Validate on 50 known performances with fan-consensus vibes before full pipeline run. Use structured output with constrained vocabulary. |
| Type I/II classification is subjective | Fans disagree with labels | Frame as "exploratory" vs "composed" rather than strict Type I/II. Include confidence scores. Mark borderline cases as "Hybrid." |
| Cohere reranking cost scales with usage | Unexpected API costs | Monitor cost per query. Set budget alerts. Design fallback to work without reranking. |
| Enriched documents exceed token limits | Embedding quality degrades | Strict token budgets per document type. Prioritize highest-signal content. |
| Nickname list is never complete enough | Vets find gaps immediately | Ship with 50, build a contribution mechanism, and communicate that the list grows over time. |
