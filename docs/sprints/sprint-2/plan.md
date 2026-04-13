# Sprint 2 — Retrieval Document Generation & Search

> **Preceding sprint:** Sprint 1 (complete — full Phish catalog ingested from both APIs)
> **Stories:** US-012, US-013, US-014, US-015, US-016, US-017, US-018, US-029
> **Sprint goal:** Transform raw data into searchable documents, generate embeddings, and build a working search API with hybrid retrieval.

---

## Sprint Goals

1. **Generate retrieval documents** — show summaries and performance docs derived from canonical data
2. **Embed everything** — OpenAI text-embedding-3-small vectors stored in pgvector
3. **Build search API** — hybrid dense+sparse search with metadata filtering, alias resolution, and segue search

---

## Data Available from Sprint 1

| Entity | Count |
|--------|-------|
| Shows | 4,482 |
| Performances | 46,747 |
| Jam chart performances | 5,043 |
| Segue edges | 35,193 |
| Reviews | 16,194 |
| Recordings | 2,112 |
| Performance tags | 22,938 |

---

## Selected Stories & Task Breakdowns

### US-012: Show Summary Document Generation (P0)

Generate one retrieval document per show combining metadata, setlist, notes, highlights, and reviews into a single searchable document (500-1200 tokens).

**Tasks:**
1. Build show summary template with setlist, jam chart highlights, notes, tags, reviews
2. Wire up `phishjams generate docs` CLI command
3. Run generation, verify token counts are in target range
4. Spot-check landmark show documents (12/31/95, 11/17/97, 12/31/99)

### US-013: Performance Document Generation (P0)

Generate one document per notable performance with song context, transitions, tags, and jam chart description (300-800 tokens).

**Tasks:**
1. Build performance template with song, show context, transitions, tags, listen URL
2. Select notable performances (jam-charted, has footnote, or has Phish.in data)
3. Run generation alongside show summaries
4. Spot-check (e.g., 7/31/13 Tweezer should reference Tahoe, have jam chart description)

### US-014: Embedding Generation with pgvector (P0)

Generate embeddings for all retrieval documents using OpenAI text-embedding-3-small (1536 dims).

**Tasks:**
1. Build embedding pipeline — batch API calls to OpenAI
2. Store in `document_embeddings` table with model_name and version
3. Wire up `phishjams generate embeddings` CLI command
4. Verify HNSW index works with a test similarity query

**Cost estimate:** ~12M tokens × $0.02/1M = ~$0.24

### US-015: Basic Search API (P0)

FastAPI endpoint `POST /api/search` with hybrid retrieval.

**Tasks:**
1. Build dense search (pgvector cosine similarity)
2. Build sparse search (tsvector full-text)
3. Implement RRF fusion (60% dense / 40% sparse)
4. Return top-K results with title, snippet, metadata

### US-016: Metadata Filtering (P0)

Pre-filter search by year, song, venue, era, tags, jam chart, rating.

**Tasks:**
1. Build filter SQL from request parameters
2. Apply filters before vector search
3. Return active filters in response

### US-017: Hybrid Search (P0 — CEO bumped from P1)

Dense + sparse retrieval with Reciprocal Rank Fusion.

**Tasks:**
1. Implement tsvector query with weighted title/body
2. RRF merge with configurable weights
3. Test with queries that need both semantic and lexical matching

### US-018: Song Alias Resolution (P1)

Resolve 60+ common abbreviations (DWD, YEM, CDT, etc.) in search queries.

**Tasks:**
1. Seed `song_aliases` table with 60+ aliases
2. Implement alias resolution in query preprocessing
3. Test: "DWD" returns Down with Disease results

### US-029: Segue-Aware Search (P1)

Detect ">" and "->" in queries and search the edges table.

**Tasks:**
1. Parse segue operators in query text
2. Query edges table for matching segue pairs
3. Boost matching results in search ranking

---

## Execution Order

1. **US-012 + US-013** — document generation (no external API needed)
2. **US-014** — embedding generation (needs OpenAI API key — have it)
3. **US-018** — seed alias table (no dependencies)
4. **US-015 + US-016 + US-017** — search API (needs embeddings)
5. **US-029** — segue search (build on search API)

---

## Definition of Done — Sprint 2

- [ ] Show summary docs generated for all shows with performances
- [ ] Performance docs generated for all notable performances
- [ ] Embeddings generated and stored in pgvector with HNSW index
- [ ] `POST /api/search` returns relevant results for test queries
- [ ] Metadata filtering works (year, song, era, tags, jam chart, rating)
- [ ] Hybrid search (dense + sparse) with RRF fusion
- [ ] Song aliases resolve correctly (DWD → Down with Disease)
- [ ] Segue queries work ("DWD > Gin")
- [ ] All tests pass, lint clean
