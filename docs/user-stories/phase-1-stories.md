# Phase 1 User Stories — Text-First RAG MVP

> Sprints 0-3 | 30 stories | Last updated: 2026-04-12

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

## Sprint 0 — Project Setup & Foundation

### US-001: Repository & CI Setup

**Story:** As a Dev Team member, I want a properly scaffolded monorepo with CI so that all contributors can develop, test, and merge code with confidence from day one.

**Acceptance Criteria:**
- Repository is initialized with a clear directory structure (services, frontend, shared libs, docs, migrations)
- Python project uses a dependency manager (Poetry or uv) with pinned dependencies
- Next.js frontend project is initialized with TypeScript
- CI pipeline runs linting (ruff/black), type checking (mypy), and tests on every PR
- A `.env.example` file documents all required environment variables (no secrets committed)
- README covers local dev setup in under 5 minutes
- Pre-commit hooks enforce formatting and lint rules

**Sprint:** 0
**Priority:** P0
**Dependencies:** None

---

### US-002: Canonical Postgres Schema Design & Implementation

**Story:** As a Dev Team member, I want a canonical Postgres schema that models the Phish universe (shows, songs, venues, tours, performances, notes, reviews, recordings, tags, edges) so that all downstream services have a reliable relational foundation.

**Acceptance Criteria:**
- Schema includes tables: `shows`, `venues`, `tours`, `songs`, `performances`, `jam_segments`, `notes`, `reviews`, `recordings`, `tags`, `edges`
- Every table includes provenance columns: `source_system`, `source_url`, `source_entity_id`, `content_hash`, `extracted_at`, `rights_class`, `confidence`, `parent_id`
- `performances` links a song to a show/set with `position_in_set`, `set_number`, `duration`, and `transition_in`/`transition_out` fields
- `edges` table supports relationship types: `segue_to`, `teases`, `guest_on`, `jamchart_entry_for`, `follows`, `contains`
- `tags` table supports Phish.in Tagin' Project tag vocabulary
- All foreign keys, indexes, and constraints are defined
- An ER diagram or schema documentation is produced
- Schema reviewed and approved by Tech Lead

**Sprint:** 0
**Priority:** P0
**Dependencies:** US-001

---

### US-003: Database Migrations Setup

**Story:** As a Dev Team member, I want Alembic migrations managing all schema changes so that database evolution is versioned, repeatable, and safe across environments.

**Acceptance Criteria:**
- Alembic is configured and integrated with the project
- Initial migration creates the full canonical schema from US-002
- Migrations can be run forward and rolled back
- CI validates that migrations are in sync with model definitions
- Seed data script exists for local development (at minimum, a handful of shows/songs for testing)

**Sprint:** 0
**Priority:** P0
**Dependencies:** US-002

---

### US-004: Phish.net API Exploration & Key Provisioning

**Story:** As a Dev Team member, I want to understand the Phish.net API v5 capabilities, rate limits, and data shapes so that Sprint 1 ingestion work can begin without discovery delays.

**Acceptance Criteria:**
- API key is provisioned and stored securely (not in code)
- Documentation of all relevant endpoints: shows, setlists, songs, venues, tours, jamcharts, reviews, songdata, shownotes
- Sample responses saved for each endpoint (in `docs/api-exploration/`)
- Rate limits, authentication requirements, and pagination behavior are documented
- Known data gaps or inconsistencies are noted
- Mapping from API response fields to canonical schema columns is drafted

**Sprint:** 0
**Priority:** P0
**Dependencies:** US-002

---

### US-005: Phish.in API Exploration

**Story:** As a Dev Team member, I want to understand the Phish.in API capabilities and the Tagin' Project tag vocabulary so that we can plan recording and tag ingestion.

**Acceptance Criteria:**
- Documentation of relevant Phish.in endpoints: shows, tracks, tags
- Sample responses saved for each endpoint
- Tagin' Project tag vocabulary is cataloged (list of all tag types with descriptions)
- Mapping from Phish.in fields to canonical schema columns is drafted
- Rate limits and access patterns are documented
- Licensing terms for API data usage are reviewed and documented

**Sprint:** 0
**Priority:** P0
**Dependencies:** US-002

---

## Sprint 1 — Data Ingestion

### US-006: Phish.net Show & Setlist Ingestion

**Story:** As a Dev Team member, I want to ingest all shows and setlists from the Phish.net API into the canonical schema so that the platform has a complete catalog of every Phish performance.

**Acceptance Criteria:**
- All shows from Phish.net are ingested into the `shows` table with date, venue, tour, and notes
- Setlists are parsed into `performances` records with correct set number, position, and transitions
- Venue and tour records are created/linked in `venues` and `tours` tables
- Song records are created/linked in `songs` table with canonical names
- Ingestion is idempotent — re-running does not create duplicates (upsert on source_entity_id)
- Provenance columns are populated on every record
- Ingestion logs show count of created/updated/skipped records
- 100% of shows available through the Phish.net API are ingested
- Any shows not available via the API are documented with the reason
- Spot-check validation against known landmark shows: 12/31/95, 12/31/99 (Big Cypress), 8/17/97 (Went), 10/31/94 (first Halloween costume), all Baker's Dozen nights

**Sprint:** 1
**Priority:** P0
**Dependencies:** US-003, US-004

---

### US-007: Phish.net Jam Chart & Notes Ingestion

**Story:** As a Dev Team member, I want to ingest jam chart entries, show notes, and song notes from Phish.net so that the platform has the richest possible annotations on notable performances.

**Acceptance Criteria:**
- Jam chart entries are ingested and linked to the corresponding `performances` records
- Show notes are ingested into the `notes` table with `note_type = 'show_note'`
- Song notes (performance-specific) are ingested with `note_type = 'song_note'`
- Jam chart descriptions/blurbs are stored as searchable text
- `jamchart` boolean flag is set on qualifying `performances` records
- Provenance is tracked for all ingested notes and jam chart data

**Sprint:** 1
**Priority:** P0
**Dependencies:** US-006

---

### US-008: Phish.net Review Ingestion

**Story:** As a Dev Team member, I want to ingest show reviews from Phish.net so that fan perspectives and consensus opinions are available for retrieval.

**Acceptance Criteria:**
- Reviews are ingested into the `reviews` table with author, date, score/rating, and body text
- Reviews are linked to their parent show
- Review text is stored in full (not truncated)
- Ingestion respects Phish.net API terms — only data returned by authorized API calls is stored
- Provenance columns are populated
- At minimum, reviews for shows that have jam chart entries are ingested

**Sprint:** 1
**Priority:** P1
**Dependencies:** US-006

---

### US-009: Phish.in Recording & Tag Ingestion

**Story:** As a Dev Team member, I want to ingest recording metadata and Tagin' Project tags from Phish.in so that users can discover recordings and search by tag vocabulary.

**Acceptance Criteria:**
- Recording metadata (source type, duration, track listing) is ingested into the `recordings` table
- Recordings are linked to their corresponding `shows` by date
- Tags from the Tagin' Project are ingested into the `tags` table and linked to performances/tracks
- Tag names are normalized to a consistent vocabulary
- When a Phish.in show cannot be matched to a Phish.net show, it is flagged for manual review
- Provenance columns are populated on all records

**Sprint:** 1
**Priority:** P0
**Dependencies:** US-003, US-005, US-006

---

### US-010: Rate Limiting & Error Handling for Source APIs

**Story:** As a Dev Team member, I want robust rate limiting and error handling on all API ingestion so that we respect source API limits and can recover gracefully from failures.

**Acceptance Criteria:**
- Rate limiter enforces documented limits for both Phish.net and Phish.in APIs
- Exponential backoff with jitter on 429/5xx responses
- Failed requests are logged with enough context to retry them
- Ingestion can be resumed from the last successful checkpoint after a crash
- A circuit breaker prevents hammering a failing API
- Ingestion progress is logged (e.g., "ingested 1200/1800 shows")

**Sprint:** 1
**Priority:** P0
**Dependencies:** US-006, US-009

---

### US-011: Data Quality Validation

**Story:** As a Dev Team member, I want automated validation checks on ingested data so that downstream retrieval and answers are built on a trustworthy foundation.

**Acceptance Criteria:**
- Validation checks run after each ingestion batch:
  - No shows without at least one performance
  - No performances without a linked song
  - No orphaned venue or tour records
  - Date formats are consistent (YYYY-MM-DD)
  - No duplicate shows for the same date (except known multi-night venue cases)
- Validation report is generated with counts of warnings and errors
- Critical validation failures block the ingestion pipeline from marking a batch as "complete"
- Known edge cases are documented (e.g., festival sets, special events, Halloween musical costumes)
- Halloween musical costume sets are ingested with both the original artist/album context AND the Phish performance data (e.g., 10/31/96: both "Talking Heads - Remain in Light" context and individual song performances)
- Kasvot Vaxt (10/31/18) songs are stored under both fictional names and a note linking to the costume concept
- Festival shows with non-standard set structures (Big Cypress midnight set, Magnaball drive-in, etc.) use flexible set naming (not just numeric)
- Multi-night festivals are linked as a group while maintaining individual show identity

**Sprint:** 1
**Priority:** P1
**Dependencies:** US-006, US-009

---

## Sprint 2 — Retrieval Document Generation & Search

### US-012: Show Summary Document Generation

**Story:** As a Dev Team member, I want to generate one retrieval document per show that combines structured metadata with notes and highlights so that show-level queries return rich, contextual results.

**Acceptance Criteria:**
- One document is generated per show containing: date, venue, city/state, tour, setlist summary, show notes, standout jams (jam chart entries), notable teases, guests, and average rating
- Documents are stored in a `retrieval_documents` table linked to their source show
- Document text is 500-1200 tokens as specified in the ideation doc
- Documents include all metadata fields needed for filtering: `show_date`, `year`, `era`, `tour`, `venue`
- Documents are regenerated when upstream data changes (content hash comparison)

**Sprint:** 2
**Priority:** P0
**Dependencies:** US-007, US-008

---

### US-013: Performance Document Generation

**Story:** As a Dev Team member, I want to generate one retrieval document per notable song performance that includes show context, transitions, notes, and review excerpts so that performance-level queries are precise and informative.

**Acceptance Criteria:**
- One document per performance that is either jam-charted, has song notes, or appears in a show with reviews
- Document includes: song name, show date, venue, set/position, transition in/out, duration, jam chart status, song notes, relevant review excerpts, and tags
- Documents are 300-800 tokens
- Metadata fields include: `show_date`, `year`, `song`, `set`, `position_in_set`, `jamchart`, `duration`, `tags`, `recording_available`
- Edge cases handled: songs with no notes get a minimal document with structural metadata only

**Sprint:** 2
**Priority:** P0
**Dependencies:** US-012

---

### US-014: Embedding Generation with pgvector

**Story:** As a Dev Team member, I want to generate embeddings for all retrieval documents and store them in pgvector so that semantic search is available from within Postgres.

**Acceptance Criteria:**
- pgvector extension is installed and configured
- Embeddings are generated for all show summary and performance documents
- Embedding model choice is documented (BGE-M3 or a simpler model for v1)
- Embedding dimensions and model version are stored alongside vectors for future migration
- Batch embedding pipeline processes all documents in a reasonable time (< 2 hours for full corpus)
- Approximate nearest neighbor index (HNSW or IVFFlat) is created for search performance
- A simple test query ("best Tweezer 1997") returns semantically relevant results

**Sprint:** 2
**Priority:** P0
**Dependencies:** US-012, US-013

---

### US-015: Basic Search API

**Story:** As an Explorer, I want to type a natural language question and get relevant Phish performances back so that I can discover great jams without knowing the exact catalog.

**Acceptance Criteria:**
- FastAPI endpoint `POST /api/search` accepts a query string and optional filters
- Returns top-K results (default 10) with title, show date, song, snippet, and relevance score
- Response time is under 2 seconds for typical queries
- API returns structured JSON with pagination support
- OpenAPI/Swagger docs are auto-generated
- Health check endpoint exists at `GET /api/health`

**Sprint:** 2
**Priority:** P0
**Dependencies:** US-014

---

### US-016: Metadata Filtering

**Story:** As an Archivist, I want to filter search results by year, song, venue, era, and tags so that I can narrow results to exactly the slice of the catalog I care about.

**Acceptance Criteria:**
- Search API accepts optional filter parameters: `year`, `year_range`, `song`, `venue`, `tour`, `era`, `tags`, `jamchart_only`
- Filters are applied as pre-filters before vector search (not post-filters)
- Multiple filter values are supported (e.g., `song=["Tweezer", "Ghost"]`)
- Era mapping is defined:
  - 1.0: 1983-2000 (with sub-eras: 1983-1987 early, 1988-1992 growth, 1993-2000 peak)
  - Hiatus: 2000-2002
  - 2.0 / Reunion: 2003-2004
  - gap2: 2004-2009
  - 3.0: 2009-2020
  - 4.0: 2021-present
- Festival filter option supported (Clifford Ball, Great Went, Lemonwheel, Camp Oswego, IT, Coventry, Super Ball, Magnaball, Curveball, Mondegreen)
- Filter values are returned in the response so the client can display active filters
- Invalid filter values return a clear error message

**Sprint:** 2
**Priority:** P0
**Dependencies:** US-015

---

### US-017: Hybrid Search (Dense + Sparse)

**Story:** As a Vet, I want search to combine semantic understanding with keyword matching so that queries like "Tahoe Tweezer" match on the keyword even if the embedding misses it, and vibe queries like "dark ambient jam" match semantically.

**Acceptance Criteria:**
- Search combines dense vector similarity with sparse/lexical matching (BM25 or equivalent)
- Hybrid scoring weights are configurable
- A query for "DWD > Groove" returns results even though the abbreviation may not embed perfectly
- A query for "blissful peak jam" returns semantically appropriate results even without exact keyword matches
- Hybrid search performs within the 2-second response time target
- Search method (dense, sparse, hybrid) is logged for future analysis

**Sprint:** 2
**Priority:** P1
**Dependencies:** US-014, US-015

---

### US-018: Song Name Normalization for Search

**Story:** As a Vet, I want common Phish abbreviations and shorthand to resolve correctly in search so that typing "DWD," "YEM," "CDT," "NMINML," "Reba," or "Hood" returns the right songs.

**Acceptance Criteria:**
- A song alias table or lookup maps common abbreviations to canonical song names:
  - DWD -> Down with Disease
  - YEM -> You Enjoy Myself
  - CDT -> Chalk Dust Torture
  - NMINML -> No Men In No Man's Land
  - Hood -> Harry Hood
  - Mikes/Mike's -> Mike's Song
  - Antelope -> Run Like an Antelope
  - Slim -> Slim Shady (aka The Slim)
  - PYITE -> Punch You In the Eye
  - Bag -> AC/DC Bag
  - Lizards -> The Lizards
  - Bowie -> David Bowie
  - SOAM -> Split Open and Melt
  - Melt -> Split Open and Melt
  - Fluff -> Fluffhead
  - Drowned -> Drowned
  - Piper -> Piper
  - Simple -> Simple
  - Caspian -> Beneath a Sea of Stars Part 1 / Prince Caspian
  - Fuego -> Fuego
  - Rift -> Rift
  - Stash -> Stash
  - Possum -> Possum
  - Julius -> Julius
  - Wilson -> Wilson
  - Fee -> Fee
  - Sample -> Sample in a Jar
  - Suzy -> Suzy Greenberg
  - Slave -> Slave to the Traffic Light
  - Maze -> Maze
  - Llama -> Llama
  - Reba -> Reba
  - Gin -> Bathtub Gin
  - Tweeprise -> Tweezer Reprise
  - Tweezer Reprise -> Tweezer Reprise
  - Foam -> Foam
  - Forbin -> Colonel Forbin's Ascent
  - Mockingbird -> Fly Famous Mockingbird
  - 2001 -> Also Sprach Zarathustra
  - BBFCFM -> Big Black Furry Creature from Mars
  - Crosseyed -> Crosseyed and Painless
  - BOAF -> Birds of a Feather
  - Moma -> Moma Dance
  - Wolfmans -> Wolfman's Brother
  - Scents -> Scent of a Mule
  - Squirming Coil -> The Squirming Coil
  - Guyute -> Guyute
  - (at least 60 common aliases)
- Alias table seeded from a curated list covering all commonly used abbreviations on Phantasy Tour, Reddit r/phish, and Phish.net forums
- Alias resolution is applied during query preprocessing
- Both the alias and the canonical name match in search
- Alias table is easily extensible (simple config file or database table)

**Sprint:** 2
**Priority:** P1
**Dependencies:** US-015

---

### US-029: Segue-Aware Search

**Story:** As a Vet, I want to search for specific segue combinations (e.g., "Disease > Gin" or "Mike's > Hydrogen > Weekapaug") so that I can find shows with the transitions I love.

**Acceptance Criteria:**
- The ">" and "->" characters in a search query are interpreted as segue/transition operators
- Query "Disease > Gin" returns performances where Down with Disease segued into Bathtub Gin
- Song alias resolution applies within segue queries (DWD > Gin works)
- The `edges` table (already in schema) is queried for `segue_to` relationships
- Results show the full transition context (what came before and after)
- Works in combination with other filters (year, venue, era)

**Sprint:** 2 (alongside US-016 metadata filtering — shares the same filter infrastructure)
**Priority:** P1
**Dependencies:** US-006 (setlist data with transitions), US-015 (search API), US-018 (alias resolution)

---

## Sprint 3 — AI Answer Service & Frontend MVP

### US-019: Query Understanding Service

**Story:** As a Dev Team member, I want a query understanding layer that extracts structured intent from natural language questions so that retrieval is targeted and filters are applied automatically.

**Acceptance Criteria:**
- Service extracts from a user query:
  - Song names and aliases
  - Years, date ranges, or eras
  - Venues or cities
  - Jam descriptors (ambient, bliss, dark, funky, cowfunk, hose, machine-gun, type I/II)
  - Structural terms (segue, unfinished, encore, debut, opener, bustout)
  - Superlatives (best, top, greatest, worst, longest)
- Extracted entities are used to construct metadata filters and a cleaned search query
- Service handles ambiguity gracefully (e.g., "Mercury" could be a song or venue context)
- Extraction is fast (< 500ms)
- Logging captures extracted entities for debugging and evaluation

**Sprint:** 3
**Priority:** P0
**Dependencies:** US-015, US-016, US-018

---

### US-020: Cross-Encoder Reranking Pipeline

**Story:** As a Dev Team member, I want a reranking stage that rescores the top retrieval candidates using a cross-encoder so that the final results presented to users are more precisely relevant.

**Acceptance Criteria:**
- After initial retrieval returns top 30-100 candidates, a cross-encoder reranker rescores them
- Reranker model is documented (BAAI reranker or similar)
- Final top-K results (default 10) are returned after reranking
- Reranking adds no more than 1 second to total response time
- A/B comparison shows reranked results are subjectively better than retrieval-only results on at least 5 test queries
- Reranking can be disabled via API parameter for comparison/debugging

**Sprint:** 3
**Priority:** P1
**Dependencies:** US-015, US-017

---

### US-021: Grounded Answer Generation with Citations

**Story:** As an Archivist, I want the AI to generate answers grounded in retrieved evidence and cite its sources so that I can verify every claim and trust the information.

**Acceptance Criteria:**
- AI answer endpoint `POST /api/ask` accepts a question and returns a generated answer
- Answer includes inline citations referencing specific retrieved documents (e.g., [1], [2])
- Each citation links to a source: show date, song name, source system (Phish.net/Phish.in), and the relevant passage
- The LLM prompt instructs the model to only use information from provided context — no hallucinated facts
- If the retrieved context is insufficient to answer, the response says so explicitly rather than guessing
- Answer generation uses a configurable LLM (Claude via API)
- Total response time for ask endpoint is under 8 seconds
- When citing a performance, the answer explains why it's significant (e.g., "the 11/17/97 Ghost is a 20-minute journey that defined Type II jamming for the song") — draw from jam chart descriptions, notes, and reviews
- Common knowledge policy: The AI may use widely known Phish facts (band member names, formation year, album titles) without requiring retrieval context. For any claim about specific shows, dates, performances, setlists, or ratings, the AI must cite retrieved evidence.
- When the query suggests a newer fan (e.g., "I just got into Phish"), the answer explains community terminology rather than assuming knowledge (adaptive vocabulary)

**Sprint:** 3
**Priority:** P0
**Dependencies:** US-019, US-020

---

### US-022: Frontend — Search Interface

**Story:** As an Explorer, I want a clean search page where I can type a question and see results so that I can start discovering Phish jams immediately.

**Acceptance Criteria:**
- Next.js app with a prominent search bar on the landing page
- Search results display as cards with: song name, show date, venue, snippet, relevance indicator, relevant tags (from Tagin' Project) displayed as small pills/badges, and a "Listen on Phish.in" link when a recording is available
- "Listen on Phish.in" link opens the specific track on Phish.in (not just the show page)
- Results load with a loading state and display within perceived 2-second target
- Empty state shows a helpful message with example queries (e.g., "Try: best Ghost 1997", "dark ambient Tweezer", "12/31/95 setlist")
- Search works on mobile and desktop (responsive layout)
- URL updates with search query for shareability (e.g., `/search?q=best+tweezer`)

**Sprint:** 3
**Priority:** P0
**Dependencies:** US-015

---

### US-023: Frontend — AI Answer Display

**Story:** As an Explorer, I want to see an AI-generated answer above the search results with citations I can click so that I get a quick summary and can dive deeper into the evidence.

**Acceptance Criteria:**
- When a user submits a question, an AI-generated answer appears above the result cards
- Citations in the answer (e.g., [1], [2]) are clickable and scroll to or highlight the corresponding result card
- Answer is visually distinct from search results (different styling/section)
- Loading state for the answer is shown while it generates (may take longer than search results)
- If the AI declines to answer (insufficient context), the decline message is displayed gracefully
- Answer text supports basic formatting (bold, lists, line breaks)

**Sprint:** 3
**Priority:** P0
**Dependencies:** US-021, US-022

---

### US-024: Frontend — Filter Controls

**Story:** As a Vet, I want filter controls alongside search results so that I can quickly narrow by year, song, era, or jam chart status without retyping my query.

**Acceptance Criteria:**
- Filter panel (sidebar on desktop, collapsible on mobile) with options for: year/year range, song, venue, era, jam chart only toggle
- Selecting a filter updates results in real-time (or on apply)
- Active filters are shown as removable chips/tags
- Filters persist in the URL query string
- Filter options are populated from available data (e.g., song dropdown shows songs that have results)
- Clearing all filters returns to unfiltered results

**Sprint:** 3
**Priority:** P1
**Dependencies:** US-016, US-022

---

### US-025: Frontend — Show Detail Page

**Story:** As an Archivist, I want a show detail page with the full setlist, notes, and linked recordings so that I can see everything about a show in one place.

**Acceptance Criteria:**
- Route: `/shows/{date}` (e.g., `/shows/1997-11-17`)
- Page displays: date, venue, city/state, tour, complete setlist with set breaks
- Setlist uses standard Phish notation: ">" for segue (connected without pause) and "->" for transition (brief pause then connected). These are distinct and must match Phish.net's notation exactly.
- Song durations are displayed next to each performance (from Phish.in track data when available)
- Jam chart performances show duration prominently (this is how fans identify "the 36-minute Tweezer")
- Non-standard sets use flexible `set_label` naming (e.g., "Midnight Set", "Drive-In Jam", "Costume Set") rather than only numeric set indicators
- Show notes are displayed below the setlist
- Jam chart performances are visually highlighted
- If Phish.in recordings exist for this show, a link to listen is displayed
- Page is server-side rendered for SEO and fast load

**Sprint:** 3
**Priority:** P1
**Dependencies:** US-006, US-022

---

### US-026: Empty Results & Error Handling

**Story:** As an Explorer, I want helpful feedback when my search returns no results or encounters an error so that I am not confused and know what to try next.

**Acceptance Criteria:**
- Zero results state shows: "No results found for [query]" with suggestions:
  - "Try broadening your search"
  - "Check spelling of song names"
  - Example queries that work
- If the API is unavailable, a user-friendly error message is shown (not a stack trace)
- If the query is empty, the search page shows a welcome state with example queries and a brief explanation of what the app does
- Rate limiting on the frontend prevents spamming the API (debounce on keystroke search, if implemented)
- Network timeout shows a retry option

**Sprint:** 3
**Priority:** P0
**Dependencies:** US-022

---

### US-027: Nickname & Famous Version Resolution

**Story:** As a Vet, I want to search for famous performances by their nicknames (e.g., "Tahoe Tweezer," "Went Gin," "IT Festival Ghost," "Clifford Ball") and get the correct specific performance so that the app speaks my language.

**Acceptance Criteria:**
- A nickname lookup maps well-known performance nicknames to specific show dates and songs:
  - "Tahoe Tweezer" -> 2013-07-31, Tweezer
  - "Went Gin" -> 1997-08-17, Bathtub Gin
  - "Cypress Tweezer" -> 1998-04-02, Tweezer
  - "IT Ghost" -> 2003-08-02, Ghost
  - "Providence Bowie" -> 1994-12-29, David Bowie
  - (at least 40 famous nicknames)
- Nicknames are sourced from Phish.net jam chart entries, which frequently use location-based names
- When a nickname is detected in a query, the system boosts the matching performance in results
- Nickname resolution works alongside general search (e.g., "jams like Tahoe Tweezer" uses the nickname to anchor but still returns other results)
- Nickname list is configurable and extensible

**Sprint:** 3
**Priority:** P1
**Dependencies:** US-018, US-019

---

### US-028: Vibes-Based Search

**Story:** As a Vibes Seeker, I want to search using mood and energy descriptors like "dark ambient," "peak bliss," "cowfunk groove," or "tension and release" and get performances that match that feeling so that I can find jams by vibe without knowing song names.

**Acceptance Criteria:**
- Queries using vibe/mood language return semantically relevant results even without song or date specifics
- The system leverages Tagin' Project tags and jam chart descriptions to match vibes
- Results for "dark ambient" prioritize performances tagged or described with dark, ambient, or spacey qualities
- Results for "cowfunk" prioritize performances tagged or described with funky, groovy, or cow-funk qualities
- At least 10 representative vibe queries are tested and return reasonable results:
  - "dark ambient"
  - "peak bliss euphoria"
  - "cowfunk groove"
  - "machine gun Trey"
  - "slow build tension release"
  - "hose" (locked-in groove that blasts you)
  - "rager" (high-energy aggressive jam)
  - "bliss jam" (should work same as "peak bliss")
  - "chill stuff for a road trip" (freeform, no Phish jargon)
  - "I want to feel like I'm floating in space" (poetic, no technical terms)
- Duration awareness: queries like "deep exploration" should favor 15+ minute versions
- Results include enough context (tags, description snippet) for the user to judge the vibe match

**Sprint:** 3
**Priority:** P1
**Dependencies:** US-014, US-019

---

### US-030: Rating Display and Sort

**Story:** As a Vet, I want to see show ratings from the Phish.net community and sort/filter results by rating so that I can quickly find consensus-great shows and performances.

**Acceptance Criteria:**
- Show ratings (from Phish.net reviews) are displayed on show detail pages and in search result cards
- Search results can be sorted by: relevance (default), rating (high to low), date (newest/oldest)
- A minimum rating filter is available (e.g., "only shows rated 4+ out of 5")
- Rating display uses a visual indicator (stars, number, or bar) — not just raw numbers

**Sprint:** 3 (alongside US-024 filter controls)
**Priority:** P1
**Dependencies:** US-008 (review ingestion), US-022 (search UI)
