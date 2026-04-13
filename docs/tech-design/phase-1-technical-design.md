# Phase 1 Technical Design: Text-First RAG MVP

> **Author:** Tech Lead (Claude)
> **Status:** Draft (reviewed with tweaks 2026-04-12)
> **Last updated:** 2026-04-12
> **Sprints covered:** 0-3
> **User stories covered:** US-001 through US-030

---

## Table of Contents

1. [System Architecture](#1-system-architecture)
2. [Data Model](#2-data-model)
3. [Ingestion Pipeline](#3-ingestion-pipeline)
4. [Retrieval Document Generation](#4-retrieval-document-generation)
5. [Search & Retrieval Pipeline](#5-search--retrieval-pipeline)
6. [AI Answer Service](#6-ai-answer-service)
7. [API Design](#7-api-design)
8. [Frontend Architecture](#8-frontend-architecture)
9. [Infrastructure & Dev Environment](#9-infrastructure--dev-environment)
10. [Technology Decisions](#10-technology-decisions)
- [Appendix A: Repository Structure](#appendix-a-repository-structure)
- [Appendix B: Estimated Data Volumes](#appendix-b-estimated-data-volumes)

---

## 1. System Architecture

### High-Level Architecture Diagram

```
 +------------------+     +------------------+
 | Phish.net API v5 |     |  Phish.in API    |
 +--------+---------+     +--------+---------+
          |                         |
          +------------+------------+
                       |
                       v
          +------------------------+
          |   Ingestion CLI        |
          |   (Python / Typer)     |
          |                        |
          |  - API clients         |
          |  - Rate limiter        |
          |  - Normalizers         |
          |  - Validators          |
          |  - Doc generator       |
          |  - Embedding pipeline  |
          +----------+-------------+
                     |
                     v
          +------------------------+
          |   PostgreSQL 16        |
          |   + pgvector           |
          |                        |
          |  - Canonical tables    |
          |  - retrieval_documents |
          |  - document_embeddings |
          |  - tsvector indexes    |
          +----------+-------------+
                     ^
                     |
          +----------+-------------+
          |   FastAPI Backend      |
          |                        |
          |  - /health             |
          |  - /search             |
          |  - /ask                |
          |  - /shows/{date}       |
          |  - /songs              |
          |                        |
          |  Query understanding   |
          |  Hybrid retrieval      |
          |  Reranking (Cohere)    |
          |  Answer gen (Claude)   |
          +----------+-------------+
                     ^
                     |
                     | HTTP/JSON
                     |
          +----------+-------------+
          |   Next.js Frontend     |
          |   (App Router)         |
          |                        |
          |  - Landing / Search    |
          |  - AI Answer display   |
          |  - Show detail (SSR)   |
          |  - Filter panel        |
          |  - Mobile responsive   |
          +------------------------+
```

### Service Boundaries and Responsibilities

**1. Ingestion CLI (Python)**

A command-line tool (not a long-running service) that pulls data from source APIs, normalizes it into the canonical schema, generates retrieval documents, and creates embeddings. Runs on-demand or via scheduled invocation. Built with Typer for CLI ergonomics.

Responsibilities:
- Fetch and normalize data from Phish.net API v5 and Phish.in API
- Upsert canonical entities with provenance tracking
- Generate retrieval documents from canonical data
- Generate embeddings and store in pgvector
- Validate data quality after ingestion
- Maintain checkpoints for resumable runs

**2. FastAPI Backend (Python)**

The query-time API. Stateless HTTP service that handles search, AI-powered Q&A, and structured data reads. Connects to Postgres for all data access.

Responsibilities:
- Query understanding (extract entities, resolve aliases)
- Hybrid search (dense + sparse retrieval with RRF fusion)
- Reranking via Cohere API
- Grounded answer generation via Claude Sonnet
- Serve structured show/song data for detail pages
- Rate limiting, error handling, health checks

**3. Next.js Frontend (TypeScript)**

Server-rendered web application providing the user experience. Communicates exclusively with the FastAPI backend over HTTP/JSON.

Responsibilities:
- Search interface with real-time results
- AI answer display with clickable citations
- Show detail pages (server-side rendered)
- Filter controls (year, song, venue, era, jam chart)
- Mobile-first responsive layout
- URL-based state for shareability

### How Services Communicate

| From | To | Protocol | Notes |
|------|----|----------|-------|
| Ingestion CLI | Phish.net API | HTTPS | Rate-limited, authenticated with API key |
| Ingestion CLI | Phish.in API | HTTPS | Rate-limited |
| Ingestion CLI | PostgreSQL | TCP (libpq) | Direct connection via SQLAlchemy |
| FastAPI Backend | PostgreSQL | TCP (libpq) | Connection pool via asyncpg/SQLAlchemy async |
| FastAPI Backend | OpenAI API | HTTPS | Embedding generation for queries |
| FastAPI Backend | Cohere API | HTTPS | Reranking |
| FastAPI Backend | Anthropic API | HTTPS | Answer generation (Claude Sonnet) |
| Next.js Frontend | FastAPI Backend | HTTP/JSON | Internal network in production; localhost in dev |

---

## 2. Data Model

### Design Principles

1. **Canonical first.** Every source entity gets a normalized relational row before anything else happens.
2. **Provenance everywhere.** Every source-derived table carries provenance columns so we can trace any piece of data back to its origin.
3. **Retrieval documents are derived views.** They are generated from canonical tables and can be regenerated at any time.
4. **Content hashing for idempotency.** Every record has a `content_hash` that enables upsert-on-change semantics.

### Provenance Columns (on all source-derived tables)

Every table below (except `ingestion_checkpoints`) includes these columns:

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `source_system` | `VARCHAR(50)` | `NOT NULL` | Origin system: `phishnet`, `phishin`, `derived` |
| `source_url` | `TEXT` | | Full API URL or page URL used to fetch this record |
| `source_entity_id` | `VARCHAR(255)` | | ID of the entity in the source system |
| `content_hash` | `VARCHAR(64)` | `NOT NULL` | SHA-256 of the normalized source payload; used for upsert |
| `extracted_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | When this record was ingested/updated |
| `rights_class` | `VARCHAR(50)` | `NOT NULL DEFAULT 'api_authorized'` | Rights status: `api_authorized`, `public_domain`, `restricted` |
| `confidence` | `REAL` | `DEFAULT 1.0` | Confidence score (1.0 = direct API data, lower = inferred) |
| `parent_id` | `UUID` | | FK to parent record if this is a child entity |

### Table Definitions

#### `songs`

Primary catalog of Phish songs.

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `name` | `VARCHAR(255)` | `NOT NULL UNIQUE` | Canonical song name |
| `slug` | `VARCHAR(255)` | `NOT NULL UNIQUE` | URL-safe slug |
| `debut_date` | `DATE` | | First known performance date |
| `last_played_date` | `DATE` | | Most recent performance date |
| `times_played` | `INTEGER` | `DEFAULT 0` | Total performance count |
| `original_artist` | `VARCHAR(255)` | | Original artist if cover |
| `is_cover` | `BOOLEAN` | `DEFAULT FALSE` | Whether this is a cover song |
| `lyrics` | `TEXT` | | Lyrics if available via API |
| `history` | `TEXT` | | Song history/background text |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| + provenance columns | | | |

#### `song_aliases`

Maps abbreviations, nicknames, and alternate names to canonical songs.

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `song_id` | `UUID` | `FK -> songs.id, NOT NULL` | Canonical song |
| `alias` | `VARCHAR(255)` | `NOT NULL` | The alias (e.g., "DWD", "YEM", "Hood") |
| `alias_type` | `VARCHAR(50)` | `NOT NULL` | `abbreviation`, `nickname`, `alternate_title`, `misspelling` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| UNIQUE | | `(alias)` | Each alias maps to exactly one song |

#### `venues`

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `name` | `VARCHAR(500)` | `NOT NULL` | Venue name |
| `city` | `VARCHAR(255)` | | |
| `state` | `VARCHAR(100)` | | State/province |
| `country` | `VARCHAR(100)` | `DEFAULT 'USA'` | |
| `slug` | `VARCHAR(255)` | `NOT NULL UNIQUE` | |
| `latitude` | `REAL` | | |
| `longitude` | `REAL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| + provenance columns | | | |

#### `tours`

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `name` | `VARCHAR(255)` | `NOT NULL` | Tour name |
| `slug` | `VARCHAR(255)` | `NOT NULL UNIQUE` | |
| `starts_on` | `DATE` | | Tour start date |
| `ends_on` | `DATE` | | Tour end date |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| + provenance columns | | | |

#### `shows`

One row per Phish show (a single date at a single venue).

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `show_date` | `DATE` | `NOT NULL` | Performance date (not unique — rare multi-show days exist, e.g., festival doubleheaders) |
| `venue_id` | `UUID` | `FK -> venues.id` | |
| `tour_id` | `UUID` | `FK -> tours.id` | |
| `year` | `SMALLINT` | `NOT NULL` | Extracted for fast filtering |
| `era` | `VARCHAR(10)` | `NOT NULL` | See era mapping below |
| `day_of_week` | `VARCHAR(10)` | | |
| `rating` | `REAL` | | Average show rating from Phish.net |
| `num_ratings` | `INTEGER` | `DEFAULT 0` | |
| `is_festival` | `BOOLEAN` | `DEFAULT FALSE` | |
| `festival_name` | `VARCHAR(255)` | | Festival name when `is_festival = TRUE` (e.g., "Clifford Ball", "Great Went", "Big Cypress", "Magnaball", "Mondegreen"). Used for festival filtering and grouping multi-night festival shows. |
| `show_notes` | `TEXT` | | Show-level editorial notes |
| `setlist_raw` | `TEXT` | | Raw setlist text for reference |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| + provenance columns | | | |

**Era mapping (derived from `show_date` at ingestion time):**

| Era Value | Date Range | Community Name |
|-----------|-----------|----------------|
| `1.0` | 1983-12-02 to 2000-10-07 | The Original Run |
| `hiatus` | 2000-10-08 to 2002-12-31 | Hiatus |
| `2.0` | 2003-01-01 to 2004-08-15 | Reunion |
| `gap2` | 2004-08-16 to 2009-03-05 | Second Hiatus |
| `3.0` | 2009-03-06 to 2020-03-06 | 3.0 |
| `4.0` | 2021-08-10 to present | 4.0 (post-COVID) |

> **Note:** These boundaries are a community convention, not an official designation. The dates above are based on community consensus (Phish.net, r/phish, Phantasy Tour). The `gap2` era is a second hiatus period with no shows; some community members fold it into 2.0 or ignore it. We include it for completeness and can alias it in the filter UI.

#### `performances`

One row per song played in a show. The core relational join point.

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `show_id` | `UUID` | `FK -> shows.id, NOT NULL` | |
| `song_id` | `UUID` | `FK -> songs.id, NOT NULL` | |
| `set_number` | `SMALLINT` | `NOT NULL` | 1, 2, 3 (set), 4 (encore), 5 (encore 2), 6+ (special sets) |
| `set_label` | `VARCHAR(50)` | | Human-readable label for non-standard sets: "Midnight Set", "Drive-In Set", etc. NULL for standard sets. |
| `position_in_set` | `SMALLINT` | `NOT NULL` | Position within the set (1-indexed) |
| `duration` | `INTEGER` | | Duration in seconds (from Phish.in track data when available) |
| `transition_in` | `VARCHAR(10)` | | Transition from previous song — must match Phish.net notation exactly: `,` (stop), `>` (segue), `->` (connected transition) |
| `transition_out` | `VARCHAR(10)` | | Transition to next song — same notation as transition_in |
| `phishin_track_url` | `TEXT` | | Direct URL to this specific track on Phish.in (for "Listen" links in UI) |
| `is_jamchart` | `BOOLEAN` | `DEFAULT FALSE` | Whether this appears in the jam chart |
| `jamchart_description` | `TEXT` | | Jam chart blurb if applicable |
| `footnote` | `TEXT` | | Performance-specific footnote text |
| `is_debut` | `BOOLEAN` | `DEFAULT FALSE` | First time this song was played |
| `gap` | `INTEGER` | | Shows since last played |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| + provenance columns | | | |
| UNIQUE | | `(show_id, set_number, position_in_set)` | |

#### `jam_segments`

Sub-ranges within a performance. Populated from jam chart descriptions and notes in Phase 1; audio-derived in Phase 3.

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `performance_id` | `UUID` | `FK -> performances.id, NOT NULL` | |
| `label` | `VARCHAR(255)` | | Short label (e.g., "ambient peak", "funk breakdown") |
| `description` | `TEXT` | | Longer description of the segment |
| `start_ms` | `INTEGER` | | Audio start time in ms (null in Phase 1) |
| `end_ms` | `INTEGER` | | Audio end time in ms (null in Phase 1) |
| `order_index` | `SMALLINT` | `NOT NULL DEFAULT 0` | Ordering within the performance |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| + provenance columns | | | |

#### `notes`

Show notes, song notes, and editorial notes. Separate from `performances.footnote` because notes can be longer and have distinct provenance.

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `note_type` | `VARCHAR(50)` | `NOT NULL` | `show_note`, `song_note`, `editorial` |
| `show_id` | `UUID` | `FK -> shows.id` | |
| `performance_id` | `UUID` | `FK -> performances.id` | |
| `song_id` | `UUID` | `FK -> songs.id` | |
| `body` | `TEXT` | `NOT NULL` | Note text |
| `author` | `VARCHAR(255)` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| + provenance columns | | | |

#### `reviews`

Fan reviews from Phish.net, linked to shows.

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `show_id` | `UUID` | `FK -> shows.id, NOT NULL` | |
| `author` | `VARCHAR(255)` | | Phish.net username |
| `rating` | `REAL` | | Numeric rating if available |
| `body` | `TEXT` | `NOT NULL` | Full review text |
| `posted_at` | `TIMESTAMPTZ` | | When the review was posted |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| + provenance columns | | | |

#### `recordings`

Recording metadata from Phish.in.

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `show_id` | `UUID` | `FK -> shows.id, NOT NULL` | |
| `phishin_id` | `INTEGER` | | Phish.in show/recording ID |
| `source_type` | `VARCHAR(50)` | | `audience`, `soundboard`, `matrix` |
| `duration_seconds` | `INTEGER` | | Total recording duration |
| `num_tracks` | `INTEGER` | | |
| `is_default` | `BOOLEAN` | `DEFAULT FALSE` | Whether this is the default recording for the show |
| `phishin_url` | `TEXT` | | Direct link to Phish.in show page |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| + provenance columns | | | |

#### `tags`

Tags from the Phish.in Tagin' Project, linked to performances.

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `name` | `VARCHAR(100)` | `NOT NULL UNIQUE` | Tag name (e.g., "Ambient", "Funky", "Type II") |
| `slug` | `VARCHAR(100)` | `NOT NULL UNIQUE` | |
| `description` | `TEXT` | | Tag description from Tagin' Project |
| `group_name` | `VARCHAR(100)` | | Tag group/category |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| + provenance columns | | | |

#### `performance_tags`

Join table linking performances to tags.

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `performance_id` | `UUID` | `FK -> performances.id, NOT NULL` | |
| `tag_id` | `UUID` | `FK -> tags.id, NOT NULL` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| + provenance columns | | | |
| UNIQUE | | `(performance_id, tag_id)` | |

#### `edges`

Relationships between entities: segues, teases, guest appearances, etc.

> **Design note:** This table uses polymorphic associations (`from_entity_type` + `from_entity_id`) rather than typed foreign keys. Trade-off: we lose database-level referential integrity but gain a single, flexible table for all relationship types. This is acceptable because (a) edges are derived from ingestion and always written alongside their parent entities, and (b) the validation rules (Section 3) catch orphaned edges. If this becomes a maintenance problem, we can split into typed tables in Phase 2.

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `edge_type` | `VARCHAR(50)` | `NOT NULL` | `segue_to`, `teases`, `guest_on`, `jamchart_entry_for`, `follows`, `contains` |
| `from_entity_type` | `VARCHAR(50)` | `NOT NULL` | `performance`, `show`, `song`, `jam_segment` |
| `from_entity_id` | `UUID` | `NOT NULL` | |
| `to_entity_type` | `VARCHAR(50)` | `NOT NULL` | |
| `to_entity_id` | `UUID` | `NOT NULL` | |
| `label` | `VARCHAR(255)` | | Optional label (e.g., guest name, tease description) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| + provenance columns | | | |

#### `nickname_lookup`

Maps famous performance nicknames to specific performances.

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `nickname` | `VARCHAR(255)` | `NOT NULL UNIQUE` | e.g., "Tahoe Tweezer" |
| `performance_id` | `UUID` | `FK -> performances.id` | The specific performance this refers to |
| `show_id` | `UUID` | `FK -> shows.id` | The show (when nickname refers to whole show, e.g., "Clifford Ball") |
| `description` | `TEXT` | | Why this performance is famous |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |

#### `retrieval_documents`

Generated documents optimized for embedding and retrieval. Derived from canonical tables.

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `doc_type` | `VARCHAR(50)` | `NOT NULL` | `show_summary`, `performance`, `jam_segment`, `review_excerpt` |
| `title` | `VARCHAR(500)` | `NOT NULL` | Human-readable title for display |
| `body` | `TEXT` | `NOT NULL` | The generated document text |
| `token_count` | `INTEGER` | | Approximate token count |
| `show_id` | `UUID` | `FK -> shows.id` | |
| `performance_id` | `UUID` | `FK -> performances.id` | |
| `song_id` | `UUID` | `FK -> songs.id` | |
| `show_date` | `DATE` | | Denormalized for fast filtering |
| `year` | `SMALLINT` | | Denormalized |
| `era` | `VARCHAR(10)` | | Denormalized |
| `tour_name` | `VARCHAR(255)` | | Denormalized |
| `venue_name` | `VARCHAR(500)` | | Denormalized |
| `song_name` | `VARCHAR(255)` | | Denormalized |
| `set_number` | `SMALLINT` | | Denormalized |
| `position_in_set` | `SMALLINT` | | Denormalized |
| `is_jamchart` | `BOOLEAN` | `DEFAULT FALSE` | Denormalized |
| `duration` | `INTEGER` | | Denormalized |
| `tags` | `TEXT[]` | | Array of tag names for filtering |
| `has_recording` | `BOOLEAN` | `DEFAULT FALSE` | |
| `rating` | `REAL` | | Denormalized show rating (from `shows.rating`) for sort/filter |
| `phishin_track_url` | `TEXT` | | Direct Phish.in track URL for "Listen" links (denormalized from `performances`) |
| `content_hash` | `VARCHAR(64)` | `NOT NULL` | Hash of inputs; for incremental regeneration |
| `search_vector` | `tsvector` | | Generated tsvector for full-text search |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| + provenance columns (source_system = 'derived') | | | |

#### `document_embeddings`

Stores vector embeddings for retrieval documents. Separated from `retrieval_documents` so we can swap embedding models without touching document data.

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `document_id` | `UUID` | `FK -> retrieval_documents.id, NOT NULL, UNIQUE` | |
| `embedding` | `vector(1536)` | `NOT NULL` | OpenAI text-embedding-3-small vector |
| `model_name` | `VARCHAR(100)` | `NOT NULL` | e.g., `text-embedding-3-small` |
| `model_version` | `VARCHAR(50)` | `NOT NULL` | Model version for migration tracking |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |

#### `ingestion_checkpoints` (operational table)

Tracks ingestion progress for checkpoint/resume.

| Column | Type | Constraint | Description |
|--------|------|-----------|-------------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | |
| `source_system` | `VARCHAR(50)` | `NOT NULL` | `phishnet`, `phishin` |
| `entity_type` | `VARCHAR(50)` | `NOT NULL` | `venues`, `tours`, `shows`, `songs`, `setlists`, `jamcharts`, `notes`, `reviews`, `recordings`, `tags` |
| `status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'pending'` | `pending`, `in_progress`, `completed`, `failed` |
| `last_cursor` | `TEXT` | | Pagination cursor or last processed ID |
| `records_processed` | `INTEGER` | `DEFAULT 0` | |
| `records_total` | `INTEGER` | | Total expected if known |
| `error_message` | `TEXT` | | Last error if failed |
| `started_at` | `TIMESTAMPTZ` | | |
| `completed_at` | `TIMESTAMPTZ` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| UNIQUE | | `(source_system, entity_type)` | One checkpoint per source + entity |

### Index Strategy

```sql
-- Primary lookup patterns
CREATE INDEX idx_shows_date ON shows (show_date);
CREATE INDEX idx_shows_year ON shows (year);
CREATE INDEX idx_shows_era ON shows (era);
CREATE INDEX idx_shows_venue ON shows (venue_id);
CREATE INDEX idx_shows_tour ON shows (tour_id);
CREATE INDEX idx_shows_rating ON shows (rating DESC NULLS LAST);  -- for rating sort
CREATE INDEX idx_shows_festival ON shows (festival_name) WHERE festival_name IS NOT NULL;

CREATE INDEX idx_performances_show ON performances (show_id);
CREATE INDEX idx_performances_song ON performances (song_id);
CREATE INDEX idx_performances_jamchart ON performances (is_jamchart) WHERE is_jamchart = TRUE;
CREATE INDEX idx_performances_show_set_pos ON performances (show_id, set_number, position_in_set);

CREATE INDEX idx_notes_show ON notes (show_id);
CREATE INDEX idx_notes_performance ON notes (performance_id);
CREATE INDEX idx_notes_type ON notes (note_type);

CREATE INDEX idx_reviews_show ON reviews (show_id);

CREATE INDEX idx_recordings_show ON recordings (show_id);

CREATE INDEX idx_performance_tags_perf ON performance_tags (performance_id);
CREATE INDEX idx_performance_tags_tag ON performance_tags (tag_id);

CREATE INDEX idx_edges_from ON edges (from_entity_type, from_entity_id);
CREATE INDEX idx_edges_to ON edges (to_entity_type, to_entity_id);
CREATE INDEX idx_edges_type ON edges (edge_type);

CREATE INDEX idx_song_aliases_alias ON song_aliases (LOWER(alias));

-- Retrieval document indexes
CREATE INDEX idx_rdocs_type ON retrieval_documents (doc_type);
CREATE INDEX idx_rdocs_show_date ON retrieval_documents (show_date);
CREATE INDEX idx_rdocs_year ON retrieval_documents (year);
CREATE INDEX idx_rdocs_era ON retrieval_documents (era);
CREATE INDEX idx_rdocs_song ON retrieval_documents (song_name);
CREATE INDEX idx_rdocs_jamchart ON retrieval_documents (is_jamchart) WHERE is_jamchart = TRUE;
CREATE INDEX idx_rdocs_search_vector ON retrieval_documents USING GIN (search_vector);
CREATE INDEX idx_rdocs_tags ON retrieval_documents USING GIN (tags);
CREATE INDEX idx_rdocs_rating ON retrieval_documents (rating DESC NULLS LAST);

-- Vector similarity index (HNSW for recall + speed)
CREATE INDEX idx_embeddings_hnsw ON document_embeddings
  USING hnsw (embedding vector_cosine_ops)
  WITH (m = 16, ef_construction = 128);

-- Provenance lookups (on tables that need source dedup)
CREATE INDEX idx_shows_source ON shows (source_system, source_entity_id);
CREATE INDEX idx_songs_source ON songs (source_system, source_entity_id);
CREATE INDEX idx_performances_source ON performances (source_system, source_entity_id);
CREATE INDEX idx_recordings_source ON recordings (source_system, source_entity_id);
```

---

## 3. Ingestion Pipeline

### Overview

The ingestion pipeline is a CLI tool with subcommands for each data source and entity type. It runs sequentially through a dependency-ordered set of steps, with checkpoint/resume at each step boundary.

```
phishjams ingest phishnet --step venues
phishjams ingest phishnet --step tours
phishjams ingest phishnet --step shows
phishjams ingest phishnet --step songs
phishjams ingest phishnet --step setlists
phishjams ingest phishnet --step jamcharts
phishjams ingest phishnet --step notes
phishjams ingest phishnet --step reviews
phishjams ingest phishin  --step recordings
phishjams ingest phishin  --step tags
phishjams ingest all      # runs all steps in order
phishjams generate docs   # generate retrieval documents
phishjams generate embeddings  # generate embeddings
phishjams validate        # run data quality checks
```

### Phish.net API v5 Ingestion Flow

Each step follows this pattern:
1. Check `ingestion_checkpoints` for resume cursor
2. Fetch paginated results from the API endpoint
3. Normalize response into canonical schema
4. Compute `content_hash` of normalized payload
5. Upsert: if hash matches existing record, skip; otherwise insert/update
6. Update checkpoint cursor and counts
7. On completion, mark checkpoint as `completed`

**Step-by-step endpoint mapping:**

| Step | API Endpoint | Target Table(s) | Notes |
|------|-------------|-----------------|-------|
| `venues` | `GET /v5/venues` | `venues` | Paginated, ~500 venues |
| `tours` | `GET /v5/tours` | `tours` | Small set, ~80 tours |
| `shows` | `GET /v5/shows` | `shows` | Paginated by year; link venue_id, tour_id |
| `songs` | `GET /v5/songs` | `songs` | ~900 songs with metadata |
| `setlists` | `GET /v5/setlists/showdate/{date}` | `performances` | One API call per show; parse set/position/transitions |
| `jamcharts` | `GET /v5/jamcharts/all` | `performances` (update `is_jamchart`, `jamchart_description`) | Bulk fetch; match to existing performances |
| `notes` | `GET /v5/shows/{id}` (notes field) | `notes` | Extract show notes; song notes from setlist detail |
| `reviews` | `GET /v5/reviews/showid/{id}` | `reviews` | Per-show fetch; prioritize shows with jam chart entries |

**Setlist parsing rules:**
- Set breaks delimited by API structure (set 1, set 2, set 3, encore, plus any special sets)
- Transition notation must match Phish.net exactly: `,` = full stop, `>` = segue (connected without pause), `->` = transition (brief pause then connected). These are distinct and must not be conflated. The raw Phish.net setlist text is preserved in `shows.setlist_raw` for reference.
- Footnotes (teases, guests) extracted and stored in `performances.footnote` and `edges`
- Halloween costume sets: store with `set_label` indicating the costume (e.g., "Musical Costume: Remain in Light"). The songs are Phish performances of the cover material — store them as performances linking to the original song entry (with `songs.is_cover = TRUE` and `songs.original_artist` set).
- Kasvot Vaxt (10/31/18) special case: these are fictional songs "performed by" a fictional band. Store each song in the `songs` table with `is_cover = FALSE` (they are Phish originals presented as a fictional band). The `set_label` should be "Musical Costume: Kasvot Vaxt". A `notes` record should be created linking the costume concept to the show. The fictional song names (e.g., "Turtle in the Clouds", "Say It To Me S.A.N.T.O.S.") are the canonical names since they became part of the regular rotation.
- Festival/non-standard sets: use `set_label` for human-readable names. `set_number` still provides sort ordering.
- Multi-night festival grouping: all shows within a festival share the same `festival_name` value (e.g., all Big Cypress shows have `festival_name = 'Big Cypress'`). This enables grouping and festival-scoped queries while each show retains its own `id` and `show_date`.

### Phish.in API Ingestion Flow

| Step | API Endpoint | Target Table(s) | Notes |
|------|-------------|-----------------|-------|
| `recordings` | `GET /api/v2/shows` | `recordings` | Match to `shows` by date; store track counts, durations |
| `tags` | `GET /api/v2/tags` + per-track tags | `tags`, `performance_tags` | Fetch tag vocabulary, then tag assignments per track |

**Show matching:** Phish.in shows are matched to Phish.net shows by exact date. Unmatched shows are logged with a warning and flagged in `ingestion_checkpoints.error_message`.

### Rate Limiting

All API requests go through a shared rate limiter with three layers:

**1. Token Bucket**
- Phish.net: 1 request/second (conservative; official limit TBD during API exploration)
- Phish.in: 1 request/second
- Implemented with an async token bucket that sleeps when empty

**2. Exponential Backoff**
- On HTTP 429 or 5xx: retry with exponential backoff
- Base delay: 2 seconds
- Max delay: 120 seconds
- Max retries: 5
- Jitter: uniform random [0, 0.5 * delay]

**3. Circuit Breaker**
- Opens after 5 consecutive failures within 60 seconds
- Half-open after 30 seconds: allow one request through
- Closes on first success in half-open state
- When open: raises `CircuitOpenError`, ingestion halts cleanly with checkpoint saved

```python
# Pseudocode for the rate-limited client
class RateLimitedClient:
    def __init__(self, requests_per_second: float):
        self.bucket = TokenBucket(rate=requests_per_second)
        self.breaker = CircuitBreaker(
            failure_threshold=5,
            recovery_timeout=30,
            window=60,
        )

    async def get(self, url: str) -> Response:
        await self.bucket.acquire()
        async with self.breaker:
            response = await httpx.get(url)
            if response.status_code in (429, 500, 502, 503, 504):
                raise RetryableError(response.status_code)
            return response
```

### Idempotency via Content Hash Upsert

Every record's `content_hash` is computed from the SHA-256 of its normalized, sorted JSON payload (excluding `extracted_at` and `updated_at`).

```python
import hashlib, json

def compute_content_hash(data: dict) -> str:
    """Deterministic hash of normalized payload."""
    # Remove volatile fields
    stable = {k: v for k, v in data.items()
              if k not in ("extracted_at", "updated_at", "created_at")}
    payload = json.dumps(stable, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()
```

Upsert logic:
```sql
INSERT INTO shows (id, show_date, ..., content_hash, extracted_at)
VALUES ($1, $2, ..., $hash, NOW())
ON CONFLICT (source_system, source_entity_id)
DO UPDATE SET
  ...,
  content_hash = EXCLUDED.content_hash,
  extracted_at = NOW(),
  updated_at = NOW()
WHERE shows.content_hash != EXCLUDED.content_hash;
```

If `content_hash` matches, the `WHERE` clause prevents any update, making re-ingestion a no-op for unchanged data.

### Checkpoint/Resume

The `ingestion_checkpoints` table stores one row per `(source_system, entity_type)`:

- Before starting a step, check for an existing checkpoint
- If `status = 'completed'` and no `--force` flag, skip the step
- If `status = 'in_progress'` or `status = 'failed'`, resume from `last_cursor`
- Update `last_cursor` and `records_processed` after each batch (every 50-100 records)
- On success, set `status = 'completed'` and `completed_at`
- On failure, set `status = 'failed'` and `error_message`

### Data Quality Validation Rules

Run after ingestion via `phishjams validate`. Each rule has a severity level.

| # | Rule | Severity | Query Logic |
|---|------|----------|-------------|
| 1 | Every show has at least one performance | `ERROR` | `shows LEFT JOIN performances WHERE performances.id IS NULL` |
| 2 | Every performance has a linked song | `ERROR` | `performances WHERE song_id IS NULL` |
| 3 | No orphaned venues (venues not linked to any show) | `WARN` | `venues LEFT JOIN shows WHERE shows.id IS NULL` |
| 4 | No orphaned tours | `WARN` | `tours LEFT JOIN shows WHERE shows.id IS NULL` |
| 5 | All show dates are valid format (YYYY-MM-DD) and in range [1983-01-01, today] | `ERROR` | Date range check on `shows.show_date` |
| 6 | No duplicate shows for same date (flag multi-night festivals as known exceptions) | `ERROR` | `GROUP BY show_date HAVING COUNT(*) > 1` minus known exceptions |
| 7 | Set numbers are sequential (1, 2, ... with no gaps) per show | `WARN` | Per-show gap detection in `performances.set_number` |
| 8 | Position-in-set is sequential per set with no gaps | `WARN` | Per-set gap detection |
| 9 | Provenance columns are populated (`source_system`, `content_hash` NOT NULL) | `ERROR` | NULL check on required provenance fields |
| 10 | Jam chart performances reference valid performances | `ERROR` | `performances WHERE is_jamchart = TRUE AND id NOT IN (valid set)` |
| 11 | Landmark shows exist and have correct structure | `ERROR` | Spot-check: 12/31/95 (MSG NYE), 12/30/99-1/1/00 (Big Cypress), 8/17/97 (Great Went), 10/31/94 (first Halloween costume), all 13 Baker's Dozen nights (7/21-8/6/17). Verify show exists, has performances, and has correct venue. |
| 12 | Halloween costume sets have `set_label` and cover metadata | `WARN` | Shows on 10/31 with costume sets should have `set_label` starting with "Musical Costume:" and songs marked `is_cover = TRUE` (except Kasvot Vaxt) |
| 13 | Festival shows have `festival_name` set | `WARN` | `shows WHERE is_festival = TRUE AND festival_name IS NULL` |

Validation output:
```
Validation Report — 2026-04-15 14:30:00
========================================
PASS  Rule 1: Every show has at least one performance (2,041/2,041)
PASS  Rule 2: Every performance has a linked song (45,823/45,823)
WARN  Rule 3: 2 orphaned venues found
PASS  Rule 4: No orphaned tours
...
ERROR Rule 6: 3 duplicate show dates found (see details)

Summary: 8 PASS, 1 WARN, 1 ERROR
Status: BLOCKED (1 ERROR must be resolved)
```

`ERROR` severity blocks the ingestion batch from being marked complete. `WARN` severity is logged but does not block.

---

## 4. Retrieval Document Generation

### Design Philosophy

Retrieval documents are **derived views** over the canonical schema. They are generated by templates that combine structured metadata with free-text annotations into a single document optimized for embedding and retrieval. We never use a generic text splitter. Every document type has a purpose-built template.

### Show Summary Template (500-1200 tokens)

One document per show. Generated from: `shows`, `venues`, `tours`, `performances`, `notes`, `reviews`, `recordings`, `tags`.

```
Template: show_summary
Target tokens: 500-1200

---
Show: {show_date} — {venue_name}, {city}, {state}
Tour: {tour_name}
Era: {era}
Rating: {rating}/5 ({num_ratings} ratings)
Recording: {recording_status}

Setlist:
Set 1: {set_1_songs_with_transitions}
Set 2: {set_2_songs_with_transitions}
Encore: {encore_songs_with_transitions}

Highlights:
{for each jamchart_performance:}
- {song_name} ({duration_formatted}): {jamchart_description}
{end for}

Show Notes:
{show_notes_text}

Notable Details:
- Teases: {teases_list}
- Guests: {guests_list}
- Debuts/Bustouts: {debuts_bustouts}
- Tags: {aggregated_tags}

Fan Consensus:
{top_review_excerpt_1}
{top_review_excerpt_2}
---
```

**Excerpt selection:** Reviews are sorted by helpfulness (rating count or recency as proxy). The top 2 excerpts are truncated to ~100 tokens each. If a show has no reviews, the "Fan Consensus" section is omitted.

**Token budget:** If the generated document exceeds 1200 tokens, truncate review excerpts first, then show notes, keeping the setlist and highlights intact.

### Performance Document Template (300-800 tokens)

One document per performance that meets any of these criteria:
- `is_jamchart = TRUE`
- Has entries in `notes` table
- Belongs to a show with reviews
- Has tags from the Tagin' Project

```
Template: performance
Target tokens: 300-800

---
{song_name} — {show_date} at {venue_name}, {city}
Set {set_number}, position {position_in_set}
Duration: {duration_formatted}
Transition: {transition_in} {song_name} {transition_out}
Jam Chart: {yes/no}
Tags: {tag_list}
Recording: {phishin_url or "not available"}

{if is_jamchart:}
Jam Chart Notes:
{jamchart_description}
{end if}

{if song_notes:}
Song Notes:
{song_notes_text}
{end if}

{if review_excerpts:}
Fan Perspective:
{relevant_review_excerpt}
{end if}

Context:
This {song_name} was the {position_in_set_ordinal} song of set {set_number}.
{if transition_in:}It followed {previous_song} with a {transition_description}.{end if}
{if transition_out:}It led into {next_song} with a {transition_description}.{end if}
{if is_debut:}This was the debut performance of {song_name}.{end if}
{if gap:}Gap of {gap} shows since last played.{end if}
---
```

**Performances with no annotations:** Songs that have no jam chart entry, no notes, and no reviews get a minimal document (~300 tokens) with only structural metadata and context. This ensures every song in every show is searchable, even if the document is sparse.

### Schema-Aware Chunking Rules

| Document Type | Source Tables | Target Tokens | Chunk Rule |
|--------------|--------------|---------------|------------|
| Show summary | shows + joins | 500-1200 | 1 show = 1 chunk; truncate reviews if over budget |
| Performance | performances + joins | 300-800 | 1 performance = 1 chunk; never split a performance |
| Jam segment | jam_segments | 100-300 | 1 segment = 1 chunk (Phase 2+, minimal in Phase 1) |
| Review excerpt | reviews | 100-300 | 1 paragraph = 1 chunk, with show/song metadata header (Phase 2+) |

No generic `RecursiveCharacterTextSplitter` or similar. Every chunk boundary is a semantic boundary defined by the schema.

### Incremental Regeneration

Documents are only regenerated when their inputs change.

1. For each show, compute a `content_hash` from the concatenation of:
   - `shows.content_hash`
   - `performances.content_hash` for all performances in the show
   - `notes.content_hash` for all notes linked to the show
   - `reviews.content_hash` for all reviews linked to the show (top 5 by recency)
   - `recordings.content_hash` for recordings linked to the show
   - `performance_tags` join hashes
2. Compare this composite hash to the existing `retrieval_documents.content_hash`
3. If different, regenerate the document and update the hash
4. New documents trigger embedding regeneration (see Section 5)

This means a full re-ingestion that produces no data changes also produces no document regeneration and no re-embedding.

---

## 5. Search & Retrieval Pipeline

### Embedding Model

**Phase 1 choice: OpenAI `text-embedding-3-small`**

| Property | Value |
|----------|-------|
| Dimensions | 1536 |
| Max tokens | 8191 |
| Cost | $0.02 / 1M tokens |
| Latency | ~100ms per request |
| Quality | Strong general-purpose; good enough for Phase 1 |

Rationale: OpenAI embeddings are the simplest to set up (single API call, no GPU, no model hosting). BGE-M3 is the better long-term choice for its native sparse+dense+multi-vector support, but it requires local GPU inference or a hosted endpoint. We defer that to Phase 2 when we also move to Qdrant.

Embeddings are stored in the `document_embeddings` table with `model_name` and `model_version` columns, so we can re-embed when we switch models.

### pgvector HNSW Index

```sql
CREATE INDEX idx_embeddings_hnsw ON document_embeddings
  USING hnsw (embedding vector_cosine_ops)
  WITH (m = 16, ef_construction = 128);

-- At query time, set probes for recall/speed tradeoff
SET hnsw.ef_search = 100;
```

Parameters chosen for our corpus size (~50-80k documents):
- `m = 16`: connections per layer (default; good balance for <100k vectors)
- `ef_construction = 128`: build-time quality (higher = better recall, slower build)
- `ef_search = 100`: query-time quality (tunable per query; 100 gives ~98% recall)

### Hybrid Search: Dense + Sparse with Reciprocal Rank Fusion

Phase 1 uses two retrieval signals merged with RRF:

**Dense retrieval:** pgvector cosine similarity on `document_embeddings.embedding`

**Sparse retrieval:** PostgreSQL `tsvector` full-text search on `retrieval_documents.search_vector`

The `search_vector` column is maintained via a trigger:

```sql
CREATE FUNCTION update_search_vector() RETURNS trigger AS $$
BEGIN
  NEW.search_vector :=
    setweight(to_tsvector('english', COALESCE(NEW.title, '')), 'A') ||
    setweight(to_tsvector('english', COALESCE(NEW.body, '')), 'B');
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_search_vector
  BEFORE INSERT OR UPDATE ON retrieval_documents
  FOR EACH ROW EXECUTE FUNCTION update_search_vector();
```

**Reciprocal Rank Fusion (RRF):**

```python
def reciprocal_rank_fusion(
    dense_results: list[tuple[str, float]],   # (doc_id, score)
    sparse_results: list[tuple[str, float]],
    k: int = 60,
    dense_weight: float = 0.6,
    sparse_weight: float = 0.4,
) -> list[tuple[str, float]]:
    """Merge two ranked lists using RRF with weighting."""
    scores: dict[str, float] = {}

    for rank, (doc_id, _) in enumerate(dense_results):
        scores[doc_id] = scores.get(doc_id, 0) + dense_weight / (k + rank + 1)

    for rank, (doc_id, _) in enumerate(sparse_results):
        scores[doc_id] = scores.get(doc_id, 0) + sparse_weight / (k + rank + 1)

    return sorted(scores.items(), key=lambda x: x[1], reverse=True)
```

**Weighting: 60% dense / 40% sparse.** This default favors semantic matching but gives strong weight to lexical hits (important for song names, abbreviations, and specific terms like "segue" or "encore"). The weights are configurable via environment variable for tuning.

### Pre-Filter Metadata

Before vector search, metadata filters are applied as SQL `WHERE` clauses on the `retrieval_documents` table. This reduces the candidate set before the expensive similarity computation.

Supported pre-filters:

| Filter | Column | SQL |
|--------|--------|-----|
| `year` | `year` | `WHERE year = $1` |
| `year_range` | `year` | `WHERE year BETWEEN $1 AND $2` |
| `era` | `era` | `WHERE era = $1` |
| `song` | `song_name` | `WHERE song_name = $1` (after alias resolution) |
| `venue` | `venue_name` | `WHERE venue_name ILIKE $1` |
| `tour` | `tour_name` | `WHERE tour_name = $1` |
| `jamchart_only` | `is_jamchart` | `WHERE is_jamchart = TRUE` |
| `tags` | `tags` | `WHERE tags && $1::text[]` (array overlap) |
| `doc_type` | `doc_type` | `WHERE doc_type = $1` |
| `has_recording` | `has_recording` | `WHERE has_recording = TRUE` |
| `min_rating` | `rating` | `WHERE rating >= $1` |
| `festival` | `shows.festival_name` via join | `WHERE shows.festival_name = $1` |

Pre-filters are combined with `AND`. When filters are active, the dense search uses a filtered pgvector query:

```sql
SELECT de.document_id, de.embedding <=> $query_embedding AS distance
FROM document_embeddings de
JOIN retrieval_documents rd ON rd.id = de.document_id
WHERE rd.year BETWEEN $year_start AND $year_end
  AND rd.is_jamchart = TRUE
ORDER BY de.embedding <=> $query_embedding
LIMIT 50;
```

### Song Alias Resolution

Before search, the query text is checked against the `song_aliases` table:

```python
async def resolve_aliases(query: str, db: AsyncSession) -> str:
    """Replace known aliases with canonical song names in query text."""
    words = query.split()
    resolved = []
    # Check multi-word aliases first (longest match)
    i = 0
    while i < len(words):
        matched = False
        for length in range(min(3, len(words) - i), 0, -1):
            candidate = " ".join(words[i:i+length])
            result = await db.execute(
                select(Song.name)
                .join(SongAlias)
                .where(func.lower(SongAlias.alias) == candidate.lower())
            )
            canonical = result.scalar_one_or_none()
            if canonical:
                resolved.append(canonical)
                i += length
                matched = True
                break
        if not matched:
            resolved.append(words[i])
            i += 1
    return " ".join(resolved)
```

The alias resolution runs during query understanding (Section 6) and affects both the search query text and the metadata filter extraction.

---

## 6. AI Answer Service

### Two-Tier Query Understanding

Query understanding extracts structured intent from natural language. It uses a two-tier approach for speed and cost efficiency.

**Tier 1: Rule-Based Fast Path (< 10ms)**

A regex/pattern matcher that handles the most common patterns:

```python
PATTERNS = {
    "date_exact": r"\b(\d{4}-\d{2}-\d{2})\b",
    "date_slash": r"\b(\d{1,2}/\d{1,2}/\d{2,4})\b",
    "year": r"\b(19[8-9]\d|20[0-2]\d)\b",
    "year_range": r"\b(19[8-9]\d|20[0-2]\d)\s*[-–to]+\s*(19[8-9]\d|20[0-2]\d)\b",
    "era": r"\b(1\.0|2\.0|3\.0|4\.0)\b",
    "superlative": r"\b(best|top|greatest|worst|longest|shortest|highest.rated)\b",
    "structural": r"\b(segue|unfinished|encore|debut|opener|closer|bustout|first.set|second.set)\b",
    "jam_descriptor": r"\b(ambient|bliss|dark|funky|cowfunk|hose|machine.gun|type.?[i12]|raging|peak|mellow|spacey)\b",
    "segue_query": r"(\w[\w\s]*?)\s*(>|->)\s*(\w[\w\s]*)",  # "DWD > Gin" or "Disease -> Ghost"
}
```

Also performs:
- Song alias resolution via `song_aliases` table
- Nickname resolution via `nickname_lookup` table
- Venue/city extraction via fuzzy match against `venues` table
- **Segue query detection:** When `segue_query` pattern matches (e.g., "DWD > Gin"), both song names are resolved through aliases, then the `edges` table is queried for `segue_to` relationships between matching performances. Results from segue search are merged into the main result set with a relevance boost.

If the fast path extracts at least one song name or date, it proceeds directly to search without calling an LLM.

**Tier 2: Claude Haiku Fallback (< 500ms)**

For ambiguous or complex queries where the fast path extracts no entities or is uncertain:

```
System prompt for query understanding:

You are a Phish query parser. Extract structured entities from the user's
question about Phish concerts. Return JSON only.

{
  "songs": ["canonical song names"],
  "years": [2024],
  "year_range": [1997, 1999],
  "eras": ["2.0"],
  "venues": ["Madison Square Garden"],
  "cities": ["Las Vegas"],
  "jam_descriptors": ["dark", "ambient"],
  "structural": ["segue", "encore"],
  "superlatives": ["best"],
  "nicknames": ["Tahoe Tweezer"],
  "comparison": false,
  "cleaned_query": "the query with aliases resolved"
}
```

The Haiku call adds ~300-500ms but only fires when rule-based extraction is insufficient. In practice, most Phish fan queries mention specific songs or dates that the fast path handles.

### Reranking with Cohere

After hybrid retrieval returns the top 50-100 candidates, Cohere's rerank API rescores them:

```python
import cohere

co = cohere.Client(api_key=COHERE_API_KEY)

async def rerank_results(
    query: str,
    documents: list[dict],
    top_n: int = 10,
) -> list[dict]:
    """Rerank retrieval results using Cohere rerank API."""
    response = co.rerank(
        model="rerank-v3.5",
        query=query,
        documents=[doc["body"] for doc in documents],
        top_n=top_n,
        return_documents=False,
    )
    reranked = []
    for result in response.results:
        doc = documents[result.index]
        doc["rerank_score"] = result.relevance_score
        reranked.append(doc)
    return reranked
```

**Why Cohere for Phase 1:** Cohere rerank is a single API call with no model hosting. It is significantly cheaper and simpler than running a local BAAI cross-encoder. We defer local reranker deployment to Phase 2 when we have GPU infrastructure. The API adds ~200-500ms latency, within our 1-second reranking budget.

Reranking can be disabled via the `rerank=false` query parameter for debugging and A/B comparison.

### Grounded Answer Generation with Claude Sonnet

The top 10 reranked documents are passed to Claude Sonnet for answer generation.

**System prompt:**

```
You are PhishJams AI, an expert assistant for Phish fans. You answer
questions about Phish concerts, jams, setlists, and performances.

STRICT RULES:
1. For claims about specific shows, dates, setlists, performances,
   ratings, or reviews: ONLY use information from the provided context
   documents. Cite every such claim using [1], [2], etc.
2. For widely known Phish facts (band member names, formation year,
   album titles, instrument assignments): you may use common knowledge
   without citation. Never guess about specific show data.
3. If the context does not contain enough information to answer the
   question, say: "I don't have enough information in my sources to
   answer that fully." Then share what you CAN say from the context.
4. Never fabricate show dates, song names, venues, or ratings.
5. When discussing jam quality, attribute opinions to their source
   (e.g., "According to the jam chart notes [2]..." or "A fan review
   notes [3]...").
6. Use Phish fan vocabulary naturally (segue, bustout, type II, etc.)
   but explain niche terms briefly when the query suggests a newer fan.
7. When explaining why a performance is notable, draw on jam chart
   descriptions, tags, and review excerpts to give context — don't
   just list facts.
8. Format your response with clear structure: short answer first, then
   supporting details with citations.

Context documents are numbered [1] through [N] below.
```

**User message format:**

```
Question: {user_question}

Context:
[1] {document_1_title}
{document_1_body}

[2] {document_2_title}
{document_2_body}

...

[N] {document_N_title}
{document_N_body}
```

**Claude API parameters:**
- Model: `claude-sonnet-4-20250514`
- Max tokens: 1024
- Temperature: 0.3 (low for factual grounding, nonzero for natural language)

### Citation Format

Citations in the AI answer reference numbered context documents. The API response includes a `citations` array mapping numbers to source metadata:

```json
{
  "answer": "The 12/31/95 Tweezer is widely regarded as one of the best... [1]. The jam chart notes describe it as... [2].",
  "citations": [
    {
      "index": 1,
      "doc_type": "show_summary",
      "show_date": "1995-12-31",
      "song_name": null,
      "venue": "Madison Square Garden, New York, NY",
      "source_system": "phishnet",
      "url": "/shows/1995-12-31"
    },
    {
      "index": 2,
      "doc_type": "performance",
      "show_date": "1995-12-31",
      "song_name": "Tweezer",
      "venue": "Madison Square Garden, New York, NY",
      "source_system": "phishnet",
      "url": "/shows/1995-12-31#tweezer"
    }
  ]
}
```

The `url` field points to the show detail page within the app, enabling clickable citations in the frontend.

---

## 7. API Design

### Base URL

```
Development: http://localhost:8000/api
Production:  https://api.phishjams.ai/api
```

### Endpoints

#### `GET /api/health`

Health check endpoint.

**Response: 200 OK**
```json
{
  "status": "healthy",
  "version": "0.1.0",
  "database": "connected",
  "document_count": 78432,
  "embedding_count": 78432,
  "last_ingestion": "2026-04-10T14:30:00Z"
}
```

**Response: 503 Service Unavailable**
```json
{
  "status": "unhealthy",
  "version": "0.1.0",
  "database": "disconnected",
  "error": "Cannot connect to PostgreSQL"
}
```

#### `POST /api/search`

Hybrid search over retrieval documents.

**Request:**
```json
{
  "query": "best dark Tweezer jams in the 90s",
  "filters": {
    "year_range": [1990, 1999],
    "song": ["Tweezer"],
    "jamchart_only": false,
    "tags": ["Dark"],
    "doc_type": "performance",
    "festival": null,
    "min_rating": null
  },
  "limit": 10,
  "offset": 0,
  "rerank": true
}
```

All fields except `query` are optional. `filters` defaults to empty (no filtering). `limit` defaults to 10, max 50. `offset` defaults to 0. `sort` defaults to `relevance`.

Additional optional fields:
- `"sort": "relevance" | "rating_desc" | "date_desc" | "date_asc"` — sort order for results
- `"min_rating": 4.0` — minimum show rating filter (0-5 scale)

**Segue queries:** When the query contains `>` or `->` between song names/aliases (e.g., "DWD > Gin"), the query understanding layer detects this as a segue search. It resolves aliases, then queries the `edges` table for matching `segue_to` relationships, boosting those results in the final ranking.

**Response: 200 OK**
```json
{
  "query": "best dark Tweezer jams in the 90s",
  "resolved_query": "best dark Tweezer jams in the 90s",
  "extracted_entities": {
    "songs": ["Tweezer"],
    "years": [],
    "year_range": [1990, 1999],
    "jam_descriptors": ["dark"],
    "superlatives": ["best"]
  },
  "active_filters": {
    "year_range": [1990, 1999],
    "song": ["Tweezer"],
    "tags": ["Dark"],
    "doc_type": "performance"
  },
  "results": [
    {
      "id": "a1b2c3d4-...",
      "doc_type": "performance",
      "title": "Tweezer — 1997-11-22 at Hampton Coliseum, Hampton, VA",
      "snippet": "A legendary 35-minute Tweezer that journeys through dark, ambient passages before building to a thunderous peak...",
      "show_date": "1997-11-22",
      "song_name": "Tweezer",
      "venue": "Hampton Coliseum, Hampton, VA",
      "year": 1997,
      "era": "2.0",
      "is_jamchart": true,
      "duration": 2100,
      "tags": ["Dark", "Ambient", "Type II", "Peak"],
      "has_recording": true,
      "rating": 4.8,
      "phishin_track_url": "https://phish.in/1997-11-22/tweezer",
      "score": 0.892
    }
  ],
  "total": 47,
  "limit": 10,
  "offset": 0
}
```

#### `POST /api/ask`

AI-powered question answering with citations.

**Request:**
```json
{
  "question": "What makes the 12/31/95 Tweezer special?",
  "filters": {},
  "include_sources": true
}
```

**Response: 200 OK**
```json
{
  "question": "What makes the 12/31/95 Tweezer special?",
  "answer": "The 12/31/95 Tweezer from Madison Square Garden is widely considered one of the defining performances of the song...",
  "citations": [
    {
      "index": 1,
      "doc_type": "performance",
      "show_date": "1995-12-31",
      "song_name": "Tweezer",
      "venue": "Madison Square Garden, New York, NY",
      "source_system": "phishnet",
      "url": "/shows/1995-12-31"
    }
  ],
  "sources": [
    {
      "index": 1,
      "title": "Tweezer — 1995-12-31 at Madison Square Garden, New York, NY",
      "body": "...",
      "score": 0.94
    }
  ],
  "search_metadata": {
    "candidates_retrieved": 50,
    "candidates_reranked": 10,
    "query_understanding_tier": "fast_path",
    "total_latency_ms": 3200
  }
}
```

The `sources` array is only included when `include_sources: true`. It contains the full document text for each citation, enabling the frontend to display source cards.

#### `GET /api/shows/{date}`

Structured show data for the detail page. Server-side rendered.

**URL:** `/api/shows/1997-11-17`

**Response: 200 OK**
```json
{
  "show_date": "1997-11-17",
  "venue": {
    "name": "McNichols Sports Arena",
    "city": "Denver",
    "state": "CO",
    "country": "USA"
  },
  "tour": "Fall 1997",
  "era": "2.0",
  "rating": 4.8,
  "num_ratings": 312,
  "show_notes": "The legendary 'Phish Destroys America' show...",
  "setlist": [
    {
      "set_number": 1,
      "set_label": null,
      "songs": [
        {
          "song_name": "Tweezer",
          "position": 1,
          "duration": 2100,
          "duration_formatted": "35:00",
          "transition_in": null,
          "transition_out": "->",
          "is_jamchart": true,
          "jamchart_description": "...",
          "gap": 3,
          "is_debut": false,
          "tags": ["Dark", "Ambient", "Type II"],
          "phishin_track_url": "https://phish.in/1997-11-17/tweezer"
        }
      ]
    }
  ],
  "recordings": [
    {
      "source_type": "audience",
      "phishin_url": "https://phish.in/1997-11-17",
      "duration_seconds": 10800
    }
  ]
}
```

**Response: 404 Not Found**
```json
{
  "error": {
    "code": "SHOW_NOT_FOUND",
    "message": "No show found for date 1997-11-18",
    "suggestion": "Did you mean 1997-11-17?"
  }
}
```

#### `GET /api/songs`

List of all songs for autocomplete and filter dropdowns.

**Query parameters:**
- `search` (optional): filter songs by name prefix (case-insensitive)
- `limit` (optional, default 50, max 500)
- `offset` (optional, default 0)

**Response: 200 OK**
```json
{
  "songs": [
    {
      "name": "Tweezer",
      "slug": "tweezer",
      "times_played": 398,
      "debut_date": "1990-05-19",
      "last_played_date": "2025-09-01",
      "is_cover": false,
      "aliases": ["Tweez"]
    }
  ],
  "total": 923,
  "limit": 50,
  "offset": 0
}
```

### Consistent Error Format

All errors follow this shape:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable description of what went wrong",
    "details": {}
  }
}
```

| HTTP Status | Code | When |
|-------------|------|------|
| 400 | `INVALID_REQUEST` | Malformed JSON, missing required fields |
| 400 | `INVALID_FILTER` | Unknown filter key or invalid filter value |
| 404 | `SHOW_NOT_FOUND` | No show for the given date |
| 404 | `SONG_NOT_FOUND` | No song matching the query |
| 429 | `RATE_LIMITED` | Too many requests |
| 500 | `INTERNAL_ERROR` | Unhandled server error |
| 503 | `SERVICE_UNAVAILABLE` | Database or downstream API unavailable |

### Server-Side Rate Limiting

Using `slowapi` (built on `limits`):

```python
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

@app.post("/api/search")
@limiter.limit("30/minute")
async def search(request: Request, body: SearchRequest):
    ...

@app.post("/api/ask")
@limiter.limit("10/minute")
async def ask(request: Request, body: AskRequest):
    ...

@app.get("/api/shows/{date}")
@limiter.limit("60/minute")
async def get_show(request: Request, date: str):
    ...
```

Rate limits by endpoint:
| Endpoint | Limit | Rationale |
|----------|-------|-----------|
| `/search` | 30/min per IP | Vector search is moderately expensive |
| `/ask` | 10/min per IP | LLM calls are expensive |
| `/shows/{date}` | 60/min per IP | Simple DB read |
| `/songs` | 60/min per IP | Simple DB read |
| `/health` | No limit | Must always be accessible |

### No Auth for Phase 1

Phase 1 has no authentication. All endpoints are public. Auth (API keys, OAuth) is deferred to Phase 2 when user accounts are introduced.

---

## 8. Frontend Architecture

### Next.js App Router Structure

```
frontend/
  src/
    app/
      layout.tsx          # Root layout, global styles, metadata
      page.tsx            # Landing page with search bar
      search/
        page.tsx          # Search results page (client-rendered results)
      shows/
        [date]/
          page.tsx        # Show detail page (SSR)
    components/
      search-bar.tsx      # Search input with autocomplete hints
      result-card.tsx     # Individual search result card
      ai-answer.tsx       # AI answer display with citations
      filter-panel.tsx    # Sidebar filter controls
      setlist-display.tsx # Formatted setlist with transitions
      loading-skeleton.tsx # Loading states
      error-display.tsx   # Error and empty states
      citation-link.tsx   # Clickable citation badge [1]
    lib/
      api.ts              # API client functions
      types.ts            # TypeScript interfaces matching API shapes
      constants.ts        # Era mappings, example queries, etc.
      format.ts           # Duration formatting, date formatting
    styles/
      globals.css         # Tailwind imports + custom properties
  tailwind.config.ts
  next.config.ts
  tsconfig.json
  package.json
```

### Key Pages

**Landing Page (`/`)**
- Full-width search bar, centered
- Tagline: "The smartest Phish companion"
- Example query chips below the search bar (clickable)
- On submit, navigates to `/search?q={query}`

**Search Page (`/search?q=...&year=...&song=...`)**
- Search bar at top (pre-filled with query)
- AI answer panel (appears when results are loaded, shows loading skeleton while generating)
- Result cards below the answer
- Filter panel (sidebar on desktop, collapsible drawer on mobile)
- URL reflects all search state (query + filters) for shareability
- Pagination at bottom

**Show Detail Page (`/shows/{date}`) — SSR**
- Server-side rendered via `fetch` in a server component
- Full setlist with set breaks and transition arrows
- Jam chart performances visually highlighted (accent color + badge)
- Show notes section
- Recording links (external to Phish.in)
- Rating display
- Metadata: venue, city, state, tour, era

### Component Details

**SearchBar**
- Debounced input (300ms) to avoid excessive API calls during typing
- On Enter or button click, navigates to search page
- Shows example queries as placeholder text that cycles
- Mobile: full-width; Desktop: centered with max-width

**ResultCard**
- Song name (bold), show date, venue
- Snippet with highlighted matching terms
- Badges: jam chart, era, tags (from Tagin' Project — displayed as small pills for vibe-at-a-glance)
- Duration if available (prominently displayed for jam-chart performances)
- Rating badge (show rating from Phish.net)
- "Listen on Phish.in" link when `has_recording = true` (links to specific track URL, not just show page)
- Click navigates to show detail page

**AIAnswer**
- Distinct visual treatment (subtle background, border)
- Markdown-rendered answer text
- Citation numbers `[1]`, `[2]` are clickable — scroll to or highlight the corresponding result card
- Loading state: animated skeleton
- Decline state: "I don't have enough information..." displayed gracefully
- Collapsible "View sources" section

**FilterPanel**
- Year range slider or dropdown
- Song multi-select (searchable, populated from `/api/songs`)
- Era checkboxes (1.0, 2.0, 3.0, 4.0)
- Festival dropdown (Clifford Ball, Great Went, Lemonwheel, Camp Oswego, IT, Coventry, Super Ball, Magnaball, Curveball, Mondegreen)
- Minimum rating slider (0-5)
- Jam chart only toggle
- Sort dropdown: relevance (default), rating (high to low), date (newest), date (oldest)
- Active filters shown as removable chips above results
- "Clear all" button
- On mobile: slide-out drawer triggered by filter icon

**SetlistDisplay**
- Groups songs by set with clear set headers (including `set_label` for non-standard sets)
- Transition notation rendered faithfully: `>` (segue) and `->` (transition) are visually distinct — these are different in Phish notation and archivists will notice
- Song durations displayed inline (e.g., "Tweezer [35:12]") when available from Phish.in
- Jam chart songs highlighted with accent indicator and badge
- Clickable song names (future: link to song page)
- Gap/bustout indicator next to songs with notable gaps (>50 shows)

### Tailwind CSS Mobile-First Design

- **Breakpoints:** `sm` (640px), `md` (768px), `lg` (1024px)
- **Mobile first:** Default styles target mobile; larger screens add complexity
- **Color palette:** Dark theme base (dark backgrounds suit the Phish aesthetic), light text, accent colors for jam chart highlights and interactive elements
- **Typography:** System font stack for performance; monospace for dates and setlists
- **Spacing:** Consistent 4px grid (Tailwind default)

Layout grid:
```
Mobile (< 768px):
+---------------------------+
|       Search Bar          |
+---------------------------+
|      [Filter Toggle]      |
+---------------------------+
|       AI Answer           |
+---------------------------+
|       Result Card 1       |
+---------------------------+
|       Result Card 2       |
+---------------------------+

Desktop (>= 1024px):
+---------------------------+------------------+
|       Search Bar                             |
+---------------------------+------------------+
|       AI Answer           | Filter Panel     |
+---------------------------+                  |
|       Result Card 1       |                  |
+---------------------------+                  |
|       Result Card 2       |                  |
+---------------------------+------------------+
```

---

## 9. Infrastructure & Dev Environment

### Docker Compose

```yaml
# docker-compose.yml
version: "3.9"

services:
  db:
    image: pgvector/pgvector:pg16
    ports:
      - "5432:5432"
    environment:
      POSTGRES_DB: phishjams
      POSTGRES_USER: phishjams
      POSTGRES_PASSWORD: phishjams_dev
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U phishjams"]
      interval: 5s
      timeout: 5s
      retries: 5

volumes:
  pgdata:
```

That is all that runs in Docker for Phase 1. The backend and frontend run natively for fast iteration.

### 5-Minute Local Setup

```bash
# 1. Clone and enter repo
git clone https://github.com/meg2208/phishjams-ai.git
cd phishjams-ai

# 2. Start Postgres with pgvector
docker compose up -d db

# 3. Set up Python backend
cd backend
cp .env.example .env          # fill in API keys
uv sync                       # install dependencies
uv run alembic upgrade head   # run migrations
uv run phishjams seed         # optional: seed dev data

# 4. Start backend
uv run uvicorn phishjams.api:app --reload --port 8000

# 5. Set up and start frontend (in another terminal)
cd frontend
npm install
cp .env.example .env.local    # set NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev

# Ready at http://localhost:3000
```

### `.env.example`

```bash
# Database
DATABASE_URL=postgresql+asyncpg://phishjams:phishjams_dev@localhost:5432/phishjams

# Source APIs
PHISHNET_API_KEY=your_key_here
# Phish.in requires no auth key

# AI/ML APIs
OPENAI_API_KEY=your_key_here          # embeddings
COHERE_API_KEY=your_key_here          # reranking
ANTHROPIC_API_KEY=your_key_here       # answer generation

# Search tuning
DENSE_WEIGHT=0.6
SPARSE_WEIGHT=0.4
RERANK_TOP_N=10
HNSW_EF_SEARCH=100
```

### GitHub Actions CI

```yaml
# .github/workflows/ci.yml
name: CI

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

jobs:
  backend:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: pgvector/pgvector:pg16
        env:
          POSTGRES_DB: phishjams_test
          POSTGRES_USER: phishjams
          POSTGRES_PASSWORD: test
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U phishjams"
          --health-interval 5s
          --health-timeout 5s
          --health-retries 5
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v4
      - run: uv sync
        working-directory: backend
      - name: Lint
        run: uv run ruff check .
        working-directory: backend
      - name: Type check
        run: uv run mypy .
        working-directory: backend
      - name: Test
        run: uv run pytest --cov=phishjams --cov-report=term-missing
        working-directory: backend
        env:
          DATABASE_URL: postgresql+asyncpg://phishjams:test@localhost:5432/phishjams_test

  frontend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 20
          cache: npm
          cache-dependency-path: frontend/package-lock.json
      - run: npm ci
        working-directory: frontend
      - name: Lint
        run: npm run lint
        working-directory: frontend
      - name: Type check
        run: npx tsc --noEmit
        working-directory: frontend
      - name: Test
        run: npm run test -- --run
        working-directory: frontend
```

### Retrieval Quality Evaluation

A lightweight eval harness runs against a `gold_queries.json` file:

```json
[
  {
    "id": "factual-001",
    "category": "factual_lookup",
    "query": "What was the setlist on 12/31/95?",
    "expected_show_dates": ["1995-12-31"],
    "expected_songs": null,
    "notes": "Exact date lookup"
  },
  {
    "id": "best-version-001",
    "category": "best_version",
    "query": "best Tweezer 1997",
    "expected_show_dates": ["1997-11-22", "1997-11-17", "1997-06-14"],
    "expected_songs": ["Tweezer"],
    "notes": "Top results should include the Hampton and Denver Tweezers"
  },
  {
    "id": "vibe-001",
    "category": "vibe_search",
    "query": "dark ambient jams",
    "expected_show_dates": null,
    "expected_songs": null,
    "expected_tags": ["Dark", "Ambient"],
    "notes": "Results should be tagged dark/ambient or described that way"
  },
  {
    "id": "alias-001",
    "category": "alias_resolution",
    "query": "best DWD",
    "expected_songs": ["Down with Disease"],
    "notes": "DWD must resolve to Down with Disease"
  },
  {
    "id": "nickname-001",
    "category": "nickname_resolution",
    "query": "Tahoe Tweezer",
    "expected_show_dates": ["2013-07-31"],
    "expected_songs": ["Tweezer"],
    "notes": "Must return the specific 2013-07-31 Tweezer"
  }
]
```

The eval script (`phishjams eval`) runs each query through the search pipeline and reports:
- **Hit rate:** Did the expected show/song appear in top-K?
- **Rank:** At what position did the expected result appear?
- **Alias accuracy:** Did the alias resolve correctly?
- **Category breakdown:** Pass rate per query category

Target for Phase 1: 80% hit rate on the gold query set (top-10). This is a pragmatic bar; we improve it in Phase 2 with the full eval harness.

---

## 10. Technology Decisions

### Decision Table

| Decision | Choice | Rationale | Revisit Trigger |
|----------|--------|-----------|-----------------|
| **Language (backend)** | Python 3.12+ | Best ecosystem for ML/AI tooling, FastAPI, SQLAlchemy, LangChain-optional | Never for this project |
| **Language (frontend)** | TypeScript | Type safety, Next.js native, better DX | Never |
| **Database** | PostgreSQL 16 | Relational foundation for canonical data; mature, reliable | Never (always need Postgres) |
| **Vector store** | pgvector (in Postgres) | Simplest v1: vectors live next to relational data, ACID joins, one database to manage | When corpus exceeds ~500k vectors or we need multi-vector/late interaction |
| **Embedding model** | OpenAI text-embedding-3-small | API-based, no GPU needed, good quality, cheap ($0.02/1M tokens) | Phase 2: move to BGE-M3 for native sparse+dense+multi-vector |
| **Reranker** | Cohere rerank API (rerank-v3.5) | API-based, no GPU needed, single call | Phase 2: move to local BAAI reranker or Cohere alternatives |
| **Answer LLM** | Claude Sonnet | Strong instruction following, good at citation grounding, Anthropic API | If cost becomes issue, try Haiku for simple queries |
| **Query understanding** | Rule-based + Claude Haiku fallback | Fast for common patterns, LLM for edge cases | Phase 2: fine-tuned small model or more sophisticated NLU |
| **Web framework (API)** | FastAPI | Async, auto-docs, Pydantic validation, Python-native | Never for this project |
| **Web framework (UI)** | Next.js 14+ (App Router) | SSR for show pages, React Server Components, good DX | Never for this project |
| **CSS** | Tailwind CSS | Utility-first, rapid prototyping, mobile-first built-in | Never |
| **ORM** | SQLAlchemy 2.0 (async) | Industry standard, great Alembic integration, type-safe queries | Never |
| **Migrations** | Alembic | Standard for SQLAlchemy, versioned, reversible | Never |
| **Package manager (Python)** | uv | Fast, modern, handles venvs and lockfiles | Never |
| **Package manager (JS)** | npm | Standard, stable | Never |
| **Linter (Python)** | ruff | Fast, replaces flake8+isort+pyflakes, single tool | Never |
| **Type checker (Python)** | mypy (strict) | Catches bugs early, enforces contracts | Never |
| **Testing (Python)** | pytest + pytest-asyncio | Standard, good async support | Never |
| **Testing (JS)** | Vitest | Fast, Vite-native, Jest-compatible API | Never |
| **Rate limiter (API)** | slowapi | Built on limits, FastAPI-native, simple | Phase 2: Redis-backed rate limiting if multi-instance |
| **HTTP client (ingestion)** | httpx (async) | Modern async HTTP, timeout handling, connection pooling | Never |
| **Containerization** | Docker Compose (Postgres only) | Only Postgres needs Docker in dev; backend/frontend run natively for speed | Production: full Docker Compose or k8s |

### Explicit Deferral Table

| Topic | Deferred To | Why Not Now | Revisit Signal |
|-------|-------------|-------------|----------------|
| **Qdrant** | Phase 2 | pgvector is sufficient for <100k vectors; one less service to manage | Corpus >500k vectors, need multi-vector search, or pgvector perf degrades |
| **S3 / object storage** | Phase 2 | No raw artifact snapshots needed yet; all data comes from APIs and fits in Postgres | When we store audio references, raw API snapshots, or generated artifacts |
| **Auth / user accounts** | Phase 2 | No personalization features yet; public API is fine for MVP | When we add favorites, playlists, attendance tracking |
| **Redis** | Phase 2 | Rate limiting is in-memory (single instance); no caching layer needed yet | Multi-instance deployment, need distributed rate limiting or response caching |
| **Job queues (Celery/ARQ)** | Phase 2 | Ingestion is CLI-driven, not triggered by user actions; no async job needs | When ingestion is triggered by webhooks or admin UI, or enrichment is async |
| **Dark mode toggle** | Phase 2 | Ship with one dark theme; toggle adds complexity without user value yet | User feedback requests it; design system matures |
| **Audio features** | Phase 3 | Text-first approach delivers 80% of value; audio requires licensing clarity | Phase 1 is shipped and working; audio rights are clarified |
| **Monitoring / observability** | Phase 2 | Structured logging is sufficient for a team of one; no production traffic yet | First production deployment with real users |
| **BGE-M3 embeddings** | Phase 2 | Requires GPU or hosted endpoint; OpenAI API is simpler for Phase 1 | Phase 1 eval shows embedding quality is the bottleneck |
| **BAAI local reranker** | Phase 2 | Requires GPU; Cohere API is simpler and fast enough | Cohere costs become significant or latency is too high |
| **Graph expansion** | Phase 2 | Core retrieval works without it; adds complexity to search pipeline | Users report missing context in answers (e.g., "what was before/after X?") |
| **Admin/editorial UI** | Phase 2 | SQL + CLI is sufficient for one developer; no editorial team yet | Multiple contributors need to review/correct data |
| **Personalization** | Phase 3 | Requires user accounts (deferred) | User accounts ship |

---

## Appendix A: Repository Structure

```
phishjams-ai/
  backend/
    phishjams/
      __init__.py
      api/
        __init__.py
        app.py              # FastAPI app factory
        routes/
          health.py         # GET /health
          search.py         # POST /search
          ask.py            # POST /ask
          shows.py          # GET /shows/{date}
          songs.py          # GET /songs
        middleware/
          rate_limit.py     # slowapi config
          error_handler.py  # global error handler
      ingestion/
        __init__.py
        cli.py              # Typer CLI entrypoint
        clients/
          phishnet.py       # Phish.net API client
          phishin.py        # Phish.in API client
          rate_limiter.py   # Token bucket + circuit breaker
        normalizers/
          shows.py
          songs.py
          venues.py
          tours.py
          setlists.py
          jamcharts.py
          notes.py
          reviews.py
          recordings.py
          tags.py
        validators/
          quality.py        # Data quality validation rules
      generation/
        __init__.py
        documents.py        # Retrieval document generation
        embeddings.py       # Embedding pipeline
        templates/
          show_summary.py
          performance.py
      search/
        __init__.py
        hybrid.py           # Dense + sparse search with RRF
        filters.py          # Metadata filter builder
        aliases.py          # Song alias resolution
      ai/
        __init__.py
        query_understanding.py  # Two-tier query parser
        reranker.py             # Cohere rerank wrapper
        answer.py               # Claude answer generation
      models/
        __init__.py
        base.py             # SQLAlchemy base, provenance mixin
        songs.py
        venues.py
        tours.py
        shows.py
        performances.py
        jam_segments.py
        notes.py
        reviews.py
        recordings.py
        tags.py
        edges.py
        nickname_lookup.py
        retrieval_documents.py
        document_embeddings.py
        ingestion_checkpoints.py
      db/
        __init__.py
        session.py          # Async session factory
        connection.py       # Connection pool config
      config.py             # Pydantic settings
      eval/
        __init__.py
        runner.py           # Eval harness
        gold_queries.json   # Gold query set
    alembic/
      versions/
      env.py
      alembic.ini
    tests/
      conftest.py
      test_ingestion/
      test_generation/
      test_search/
      test_ai/
      test_api/
    pyproject.toml
    .env.example

  frontend/
    src/
      app/
        layout.tsx
        page.tsx
        search/
          page.tsx
        shows/
          [date]/
            page.tsx
      components/
        search-bar.tsx
        result-card.tsx
        ai-answer.tsx
        filter-panel.tsx
        setlist-display.tsx
        loading-skeleton.tsx
        error-display.tsx
        citation-link.tsx
      lib/
        api.ts
        types.ts
        constants.ts
        format.ts
      styles/
        globals.css
    public/
    tailwind.config.ts
    next.config.ts
    tsconfig.json
    package.json
    vitest.config.ts

  docs/
    user-stories/
      phase-1-stories.md
    ux-designs/
    tech-design/
      phase-1-technical-design.md   # this document
      adrs/
    sprints/
    backlog/
    api-exploration/       # API sample responses (Sprint 0)
    roadmap.md

  .github/
    workflows/
      ci.yml

  docker-compose.yml
  CLAUDE.md
  .gitignore
  .env.example
  README.md
```

---

## Appendix B: Estimated Data Volumes

Based on the known Phish catalog as of early 2026:

| Entity | Estimated Count | Avg Row Size | Total Size |
|--------|----------------|--------------|------------|
| Songs | ~930 | 2 KB | ~2 MB |
| Song aliases | ~200 (Phase 1 seed) | 100 B | ~20 KB |
| Venues | ~500 | 500 B | ~250 KB |
| Tours | ~80 | 200 B | ~16 KB |
| Shows | ~2,050 | 2 KB | ~4 MB |
| Performances | ~48,000 | 1 KB | ~48 MB |
| Jam segments | ~1,200 (from jam chart) | 500 B | ~600 KB |
| Notes | ~10,000 (show + song) | 2 KB | ~20 MB |
| Reviews | ~30,000 | 5 KB | ~150 MB |
| Recordings | ~2,000 | 500 B | ~1 MB |
| Tags | ~50 (vocabulary) | 200 B | ~10 KB |
| Performance tags | ~100,000 | 100 B | ~10 MB |
| Edges | ~60,000 | 200 B | ~12 MB |
| Nickname lookup | ~50 (Phase 1 seed) | 200 B | ~10 KB |
| **Subtotal (canonical)** | | | **~248 MB** |

| Derived Entity | Estimated Count | Avg Size | Total Size |
|----------------|----------------|----------|------------|
| Retrieval docs (show summaries) | ~2,050 | 3 KB | ~6 MB |
| Retrieval docs (performances) | ~48,000 | 1.5 KB | ~72 MB |
| **Total retrieval docs** | **~50,000** | | **~78 MB** |
| Embeddings (1536 dims, float32) | ~50,000 | 6 KB (1536 x 4 bytes) | **~300 MB** |
| tsvector indexes | ~50,000 | ~500 B | ~25 MB |
| HNSW index | 1 | | ~400 MB (est.) |

| Totals | |
|--------|-------|
| **Canonical data** | ~248 MB |
| **Retrieval documents** | ~78 MB |
| **Embeddings + indexes** | ~725 MB |
| **Total database size** | **~1.05 GB** |

This fits comfortably in a single Postgres instance with 4 GB RAM. The HNSW index for 50k vectors with 1536 dimensions is well within pgvector's practical limits. No need for a dedicated vector store in Phase 1.

**Ingestion time estimates:**
- Phish.net API (all endpoints): ~3-4 hours at 1 req/sec
- Phish.in API (recordings + tags): ~1-2 hours at 1 req/sec
- Document generation: ~10 minutes (pure CPU/SQL)
- Embedding generation: ~30 minutes (OpenAI API, batch of 50k docs at ~2000 tokens avg)
- **Total first-run ingestion: ~5-6 hours**
- **Incremental re-ingestion: minutes** (content hash skips unchanged records)
