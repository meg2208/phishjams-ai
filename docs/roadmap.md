# Phish Jams AI — Phase & Sprint Roadmap

## Phase 1: Text-First RAG MVP

The foundation. Ingest structured data, build the canonical data model, enable hybrid search, and deliver a working Q&A experience with citations.

### Sprint 0 — Project Setup & Foundation
- Project scaffolding (repo, CI, dev environment)
- Phish.net API exploration & key provisioning
- Phish.in API exploration
- Canonical Postgres schema design & implementation
- Database migrations setup (Alembic)

### Sprint 1 — Data Ingestion
- Phish.net API ingestion service (shows, setlists, songs, venues, tours)
- Phish.in API ingestion service (recordings, tags)
- Provenance tracking on all ingested records
- Data quality validation
- Rate limiting & error handling for source APIs

### Sprint 2 — Retrieval Document Generation & Search
- Derived retrieval documents (show summaries, performance docs, jam segment docs)
- Embedding generation (BGE-M3 or simpler model for v1)
- pgvector setup and hybrid search
- Basic query API (FastAPI)
- Metadata filtering (by year, song, venue, era, tags)

### Sprint 3 — AI Answer Service & Frontend MVP
- Query understanding (extract songs, years, venues, jam descriptors)
- Reranking pipeline
- Grounded answer generation with citations
- Basic React/Next.js frontend
- Search interface with filters
- Show detail pages with setlists

---

## Phase 2: Editorial-Quality Retrieval

Improve retrieval quality, add rich exploration features, and build tooling for data curation.

### Sprint 4 — Alias Ontology & Jam Segments
- Song alias resolution (DWD, YEM, CDT, etc.)
- Nickname recognition (Tahoe Tweezer, Went Gin, etc.)
- Jam segment generation from notes and reviews
- Graph expansion in retrieval (pull related entities)

### Sprint 5 — Exploration Features
- Comparison mode ("compare Tahoe Tweezer to Went Gin")
- Timeline/era browsing
- Jam explorer (filter by mood, style, era, duration)
- Show recommender ("shows like X" or "good starter shows")

### Sprint 6 — Evaluation & Quality
- Gold query evaluation set
- Retrieval quality metrics (Recall@20, nDCG@10)
- Answer faithfulness evaluation
- Admin/editorial UI for data corrections
- Citation precision tracking

---

## Phase 3: Audio Intelligence & Personalization

Layer in audio-derived features and personalization.

### Sprint 7 — Audio Integration
- Licensed audio references (Phish.in recordings)
- Audio segment boundary detection
- Audio-derived segment summaries
- Separate audio retrieval collection

### Sprint 8 — Cross-Modal & Personalization
- Cross-modal retrieval (text + audio fusion)
- User accounts & preferences
- Personalized recommendations
- User playlists, favorites, attendance tracking
- Private notes

---

## Sprint-Story Mapping (High Level)

| Sprint | Phase | Key Stories |
|--------|-------|-------------|
| 0 | 1 | Dev setup, schema design, API exploration |
| 1 | 1 | Data ingestion, provenance, quality |
| 2 | 1 | Search, embeddings, query API |
| 3 | 1 | AI answers, citations, frontend MVP |
| 4 | 2 | Aliases, jam segments, graph expansion |
| 5 | 2 | Comparison, timeline, recommender |
| 6 | 2 | Eval harness, admin UI, quality metrics |
| 7 | 3 | Audio references, segment detection |
| 8 | 3 | Cross-modal, personalization, user accounts |

---

## Pre-Sprint Work (before Sprint 0)

Before any sprint begins, complete:

1. **User stories** — PM writes stories for all of Phase 1 (Sprints 0-3)
2. **UX designs** — wireframes for the MVP frontend experience
3. **Technical design** — Tech Lead writes the system design doc covering data model, API design, retrieval pipeline
4. **Security review** — Security reviews the design for data rights, key management, ToS compliance
5. **CEO sign-off** — CEO reviews and approves the Phase 1 plan

This pre-sprint work is what we do next.
