# Phish Jams AI — Roadmap

> Last updated: 2026-04-13

---

## Phase 1: Text-First RAG MVP ✅ COMPLETE

Built the full RAG pipeline: data ingestion, search, AI answers, and a working frontend.

### Sprint 0 — Project Setup & Foundation ✅
- Monorepo scaffolding (Python/FastAPI backend + Next.js/TypeScript frontend)
- 17-table canonical Postgres schema with provenance tracking on all source data
- Alembic migrations with pgvector extension, HNSW index, tsvector triggers
- Phish.net API v5 and Phish.in API fully explored and documented
- Docker Compose (pgvector/pg16), GitHub Actions CI, README

### Sprint 1 — Data Ingestion ✅
- Full Phish.net catalog ingested: 4,482 shows, 46,747 performances, 962 songs, 1,670 venues
- 35,193 segue edges created from transition data
- 5,043 jam chart performances flagged with descriptions
- 16,194 fan reviews ingested
- 2,112 Phish.in recordings matched with track durations and listen URLs
- 22,938 Tagin' Project performance tags linked
- Rate-limited clients with token bucket, exponential backoff, circuit breaker
- Checkpoint/resume for all ingestion pipelines
- 10-rule data quality validation (all passing)

### Sprint 2 — Retrieval Documents & Search ✅
- 42,291 retrieval documents generated (3,199 show summaries + 39,092 performance docs)
- OpenAI text-embedding-3-small embeddings for all documents (1536 dims, HNSW indexed)
- Hybrid search: dense vector similarity + tsvector full-text with RRF fusion (60/40)
- Metadata pre-filtering: year, era, song, venue, tags, jam chart, rating, recording
- 78 song aliases seeded (DWD, YEM, CDT, Hood, Mikes, Antelope, etc.)
- FastAPI search endpoint (`POST /api/search`)

### Sprint 3 — AI Answers & Frontend MVP ✅
- Query understanding: date parsing, year ranges, era detection, vibe descriptors, segue detection
- AI answer generation with Claude Sonnet (Haiku fallback for availability)
- Grounded citations linking answers to specific shows/performances
- Unified API: single call returns both search results AND AI answer
- Vibe query rewriting: "cowfunk" → searches for funky groove descriptions, not song "Funky Bitch"
- Next.js frontend: landing page, search with AI answers, show detail pages
- Show detail pages with full setlists, transitions (> vs ->), durations, jam chart highlights
- "Listen on Phish.in" links to specific tracks

---

## Phase 2: Editorial-Quality Retrieval ✅ COMPLETE

Dramatically improved search quality through data enrichment, reranking, and exploration features.

### Sprint 4 — Data Enrichment ✅
- **Review-enriched vibe classification**: All 5,043 jam chart performances classified by Haiku using jam chart descriptions + fan review excerpts
  - Type I (1,920) / Type II (2,642) classification
  - Vibe tags: groovy (3,088), melodic (2,841), peak (2,240), spacey (1,818), raging (1,249), bliss (865), dark (639), cowfunk, and more
  - Energy arc descriptions and jam character summaries
- **Retrieval document enrichment**: Performance docs enriched with vibe data + review excerpts (avg tokens: 46 → 72, enriched docs avg 185)
- All 42,291 embeddings regenerated with enriched content
- **Cohere rerank-v3.5** integrated after RRF fusion for better relevance ordering
- **46 nickname lookups** seeded (Tahoe Tweezer, Went Gin, IT Ghost, Providence Bowie, Big Cypress, etc.) with query resolution
- "jam/jams" query handling: strips literal match, adds jamchart filter

### Sprint 5 — Catalog Intelligence & Exploration ✅
- **Bustout surfacing**: "bustout" queries trigger gap ≥ 50 filter, sort by gap
- **"More Like This" similarity search**: Click any result to find different songs with similar vibes (same-song exclusion, sequential scan for filtered similarity)
- **Jam suite detection**: 8 known suites (Mike's Groove, Forbin > Mockingbird, etc.) recognized in queries
- **Positional queries**: "second set opener", "first set closer 1997", "best encore", "shows where Antelope closed the second set"

### Sprint 6 — Comparison & Evaluation (DEFERRED)
Deferred to post-launch. Will ship as updates based on user feedback.
- Comparison mode ("compare Tahoe Tweezer to Went Gin")
- Gold query evaluation set with automated metrics
- Guest sit-in search
- "Start Here" guided discovery paths

---

## Phase 3: Community, Audio & Personalization (PLANNED)

Post-launch features based on user feedback and usage data.

### Data Sources
- **Phantasy Tour integration**: Investigate API/partnership for forum data (rich vibe language, community analysis)
- **Additional review sources**: Reddit r/phish, podcast transcripts
- **Audio intelligence**: Licensed audio analysis from Phish.in recordings

### Features
- **Comparison mode**: Side-by-side performance comparison ("compare Tahoe Tweezer to Went Gin")
- **Timeline/era browsing**: Visual exploration of Phish history by era
- **"Start Here" guided discovery**: Curated entry points for new fans
- **User accounts**: Favorites, attendance tracking, personal notes
- **Personalized recommendations**: "Based on your favorites, try..."
- **Audio segment detection**: Identify jam boundaries from audio
- **Cross-modal retrieval**: Combine text + audio similarity

### Quality & Operations
- **Evaluation framework**: Gold query test set, retrieval metrics, answer faithfulness
- **Admin/editorial UI**: Data corrections, alias management, nickname curation
- **Phish-only filtering**: Separate side project shows (TAB, Mike Gordon) from Phish results
- **Type I/II improvements**: Community validation, edge case handling

---

## What's Deployed

| Metric | Count |
|--------|-------|
| Shows | 4,482 |
| Performances | 46,747 |
| Segue edges | 35,193 |
| Jam chart performances | 5,043 |
| Vibe-classified performances | 5,043 |
| Reviews | 16,194 |
| Recordings | 2,112 |
| Retrieval documents | 42,291 |
| Embeddings | 42,291 |
| Song aliases | 78 |
| Nickname lookups | 46 |

---

## Technology Stack

| Component | Choice |
|-----------|--------|
| Database | PostgreSQL 16 + pgvector |
| Backend | Python 3.12+ / FastAPI / SQLAlchemy |
| Frontend | Next.js 16 / TypeScript / Tailwind CSS |
| Embeddings | OpenAI text-embedding-3-small (1536 dims) |
| Reranking | Cohere rerank-v3.5 |
| AI Answers | Claude Sonnet (Haiku fallback) |
| Search | Hybrid dense+sparse with RRF fusion |
| Infrastructure | Docker Compose, GitHub Actions CI |
