# Sprint 0 — Project Setup & Foundation

> **Sprint dates:** Starting 2026-04-12
> **Stories:** US-001 through US-005 (5 stories, all P0)
> **Sprint goal:** Stand up the development environment, canonical database schema, and API knowledge so Sprint 1 can hit the ground running on ingestion.

---

## Sprint Goals

1. **Ship a working dev environment** — any contributor can clone, run one command, and have Postgres + pgvector, backend, and frontend running locally in under 5 minutes.
2. **Implement the canonical Postgres schema** — all 16+ tables with provenance, indexes, and migrations, ready to receive data.
3. **Understand both source APIs thoroughly** — documented endpoints, sample responses, field mappings, rate limits, and licensing terms for Phish.net v5 and Phish.in.

---

## Selected Stories & Task Breakdowns

### US-001: Repository & CI Setup

**Complexity:** Medium
**Dependencies:** None (first story)

| # | Task | Description | Est. |
|---|------|-------------|------|
| 1.1 | Initialize monorepo structure | Create `backend/`, `frontend/`, `docs/` directory structure per Appendix A of tech design | S |
| 1.2 | Set up Python backend project | Initialize with `uv`, create `pyproject.toml` with initial deps (fastapi, sqlalchemy, alembic, httpx, pydantic, typer, pytest, ruff, mypy) | S |
| 1.3 | Set up Next.js frontend project | `npx create-next-app` with TypeScript, App Router, Tailwind CSS, Vitest | S |
| 1.4 | Create Docker Compose for Postgres | `docker-compose.yml` with `pgvector/pgvector:pg16`, health check, dev-only comment on password | S |
| 1.5 | Create `.env.example` files | Backend: DATABASE_URL, PHISHNET_API_KEY, OPENAI_API_KEY, COHERE_API_KEY, ANTHROPIC_API_KEY, CLAUDE_MODEL, COHERE_MODEL, DENSE_WEIGHT, SPARSE_WEIGHT. Frontend: NEXT_PUBLIC_API_URL | S |
| 1.6 | Configure CORS on FastAPI | Add CORSMiddleware with configurable origins via env var (ALLOWED_ORIGINS). **Security blocker fix.** | S |
| 1.7 | Set up pre-commit hooks | ruff format + ruff check for Python, ESLint for TypeScript | S |
| 1.8 | Create GitHub Actions CI | Backend job: ruff, mypy, pytest with pgvector service container. Frontend job: lint, tsc, vitest. Per tech design Section 9. | M |
| 1.9 | Write README | Local dev setup guide (5-minute target), project overview, link to docs/ | S |
| 1.10 | Verify end-to-end dev setup | Clone fresh, follow README, confirm backend serves /health, frontend loads, DB connects | S |

**Definition of done:** A new contributor can clone the repo, run the setup steps, and see a FastAPI /health endpoint returning 200 and a Next.js page loading at localhost:3000.

---

### US-002: Canonical Postgres Schema Design & Implementation

**Complexity:** Large
**Dependencies:** US-001

| # | Task | Description | Est. |
|---|------|-------------|------|
| 2.1 | Create SQLAlchemy base with provenance mixin | `ProvenanceMixin` class with all 8 provenance columns, `TimestampMixin` with created_at/updated_at | S |
| 2.2 | Implement `songs` + `song_aliases` models | Songs table with all columns from tech design. Song aliases with alias_type enum. | M |
| 2.3 | Implement `venues` model | All columns per tech design including lat/long | S |
| 2.4 | Implement `tours` model | All columns per tech design | S |
| 2.5 | Implement `shows` model | All columns including era, rating, is_festival, festival_name, setlist_raw. Era mapping logic as a utility function. | M |
| 2.6 | Implement `performances` model | All columns including set_label, phishin_track_url, transition_in/out, is_debut, gap. Unique constraint on (show_id, set_number, position_in_set). | M |
| 2.7 | Implement `jam_segments` model | Per tech design | S |
| 2.8 | Implement `notes` model | note_type enum (show_note, song_note, editorial), FKs to show/performance/song | S |
| 2.9 | Implement `reviews` model | FK to show, author, rating, body, posted_at | S |
| 2.10 | Implement `recordings` model | FK to show, phishin_id, source_type, phishin_url, is_default | S |
| 2.11 | Implement `tags` + `performance_tags` models | Tags with name/slug/description/group_name. Join table with unique constraint. | S |
| 2.12 | Implement `edges` model | Polymorphic: edge_type, from/to entity_type + entity_id, label | S |
| 2.13 | Implement `nickname_lookup` model | nickname, performance_id FK, show_id FK, description | S |
| 2.14 | Implement `retrieval_documents` model | All columns including denormalized fields, tags array, search_vector tsvector, rating, festival_name, has_recording | M |
| 2.15 | Implement `document_embeddings` model | FK to retrieval_documents, vector(1536), model_name, model_version | S |
| 2.16 | Implement `ingestion_checkpoints` model | Operational table per tech design | S |
| 2.17 | Create all indexes | All indexes from tech design Section 2 Index Strategy, including HNSW, GIN, and provenance indexes | M |
| 2.18 | Write era mapping utility | Function that maps show_date -> era value per the corrected era table (1.0, hiatus, 2.0, gap2, 3.0, 4.0) | S |
| 2.19 | Create tsvector trigger | Trigger function for auto-updating retrieval_documents.search_vector on insert/update | S |
| 2.20 | Generate ER diagram | Use a tool or hand-draw an ASCII/mermaid diagram of the schema, save to docs/tech-design/ | S |
| 2.21 | Tech Lead schema review | Review all models against tech design, verify constraints, indexes, and provenance | S |

**Definition of done:** All 16+ tables exist as SQLAlchemy models with correct types, constraints, indexes, and provenance columns. ER diagram produced.

---

### US-003: Database Migrations Setup

**Complexity:** Medium
**Dependencies:** US-002

| # | Task | Description | Est. |
|---|------|-------------|------|
| 3.1 | Configure Alembic | `alembic init`, configure `env.py` with async SQLAlchemy engine, point at models | S |
| 3.2 | Generate initial migration | Auto-generate from all models. Manually verify the migration handles pgvector extension (`CREATE EXTENSION IF NOT EXISTS vector`), tsvector trigger, and all indexes. | M |
| 3.3 | Test forward migration | Run `alembic upgrade head` against a fresh DB, verify all tables/indexes exist | S |
| 3.4 | Test rollback | Run `alembic downgrade -1`, verify clean rollback | S |
| 3.5 | Create seed data script | `phishjams seed` command (Typer CLI) that inserts 5-10 sample shows with full related data (venues, songs, performances, notes, tags). Use real Phish data for realism. | M |
| 3.6 | Add migration sync check to CI | CI step that runs alembic check (or equivalent) to verify models and migrations are in sync | S |

**Definition of done:** `alembic upgrade head` creates the full schema from scratch. `alembic downgrade` rolls back cleanly. `phishjams seed` populates realistic dev data. CI catches drift.

---

### US-004: Phish.net API Exploration & Key Provisioning

**Complexity:** Medium
**Dependencies:** US-002 (need schema to draft field mappings)

| # | Task | Description | Est. |
|---|------|-------------|------|
| 4.1 | Provision API key | Apply for Phish.net API v5 key, store in .env (not committed) | S |
| 4.2 | Document authentication | How the API key is passed (header? query param?), any session requirements | S |
| 4.3 | Explore and document `venues` endpoint | Sample request/response, pagination, all fields | S |
| 4.4 | Explore and document `tours` endpoint | Sample request/response | S |
| 4.5 | Explore and document `shows` endpoint | Sample request/response, pagination by year, note any gaps | S |
| 4.6 | Explore and document `songs` endpoint | Sample request/response, song metadata fields | S |
| 4.7 | Explore and document `setlists` endpoint | Critical: understand transition notation (`,` vs `>` vs `->`), set structure, footnotes, encores | M |
| 4.8 | Explore and document `jamcharts` endpoint | Bulk vs per-song, description format, linkage to shows | S |
| 4.9 | Explore and document `reviews` endpoint | Per-show fetch, rating format, pagination | S |
| 4.10 | Explore and document show notes / song notes | Where notes live in the API (show detail? separate endpoint?) | S |
| 4.11 | Document rate limits | Test rate limit behavior, document limits, note any undocumented throttling | S |
| 4.12 | Draft field mapping | Table mapping Phish.net API response fields -> canonical schema columns for each entity type | M |
| 4.13 | Document data gaps and edge cases | Halloween costume sets, festival shows, multi-night runs, any missing data | S |
| 4.14 | Save all sample responses | Save to `docs/api-exploration/phishnet/` as JSON files | S |

**Definition of done:** Complete documentation in `docs/api-exploration/phishnet/` with sample responses, rate limits, field mappings, and known edge cases. No unknowns blocking Sprint 1 ingestion.

---

### US-005: Phish.in API Exploration

**Complexity:** Medium
**Dependencies:** US-002 (need schema to draft field mappings)

| # | Task | Description | Est. |
|---|------|-------------|------|
| 5.1 | Document Phish.in API base URL and auth | Any authentication requirements, API versioning | S |
| 5.2 | Explore and document `shows` endpoint | Sample request/response, date format, pagination | S |
| 5.3 | Explore and document `tracks` endpoint | Per-show tracks, duration, title, MP3 URLs, track-level URLs | S |
| 5.4 | Explore and document `tags` endpoint | Full tag vocabulary from Tagin' Project — list all tags with descriptions and groups | M |
| 5.5 | Document per-track tag assignments | How tags are linked to tracks, sample tagged track response | S |
| 5.6 | Investigate show matching | Confirm shows can be matched to Phish.net by date. Document any date mismatches or missing shows. | S |
| 5.7 | Document rate limits | Test rate limit behavior, document limits | S |
| 5.8 | Draft field mapping | Phish.in API fields -> canonical schema columns (recordings, tags, performance_tags, phishin_track_url) | M |
| 5.9 | Review and document licensing terms | What does Phish.in permit for API data usage? Can we store metadata? Display track URLs? Summarize findings. | S |
| 5.10 | Save all sample responses | Save to `docs/api-exploration/phishin/` as JSON files | S |

**Definition of done:** Complete documentation in `docs/api-exploration/phishin/` with sample responses, tag vocabulary, field mappings, rate limits, and licensing review. No unknowns blocking Sprint 1 ingestion.

---

## Cross-Cutting Concerns

### Security (from Security Review)

| Concern | Sprint 0 Action |
|---------|----------------|
| **CORS blocker** | Task 1.6 — add CORSMiddleware to FastAPI with configurable origins |
| Docker dev passwords | Add comment to docker-compose.yml that this is dev-only |
| `.env.example` missing model config | Task 1.5 — include CLAUDE_MODEL and COHERE_MODEL |

### CEO Conditions (from Sign-Off)

| Condition | Sprint 0 Impact |
|-----------|----------------|
| US-017 bumped to P0 | No Sprint 0 impact (Sprint 2 story) — noted for future planning |
| US-025 bumped to P0 | No Sprint 0 impact (Sprint 3 story) — noted for future planning |
| Sprint 3 core shippable subset | Will define during Sprint 2/3 planning |
| 15 day-one test queries as metric | Will add to eval harness during Sprint 2 |
| LLM hallucination testing | Will add to Sprint 3 test plan |

---

## Dependencies & Ordering

```
US-001 (Repo & CI)
  ├──> US-002 (Schema Design)  
  │      ├──> US-003 (Migrations)
  │      ├──> US-004 (Phish.net API) [can start once schema exists for field mapping]
  │      └──> US-005 (Phish.in API) [can start once schema exists for field mapping]
  │
  └──> [US-004 and US-005 can start API exploration in parallel even before US-002
        is fully complete — field mapping drafts just need the schema to reference]
```

**Parallelization opportunities:**
- US-004 and US-005 are fully independent of each other — run in parallel
- US-004/005 API exploration (tasks 4.1-4.11 / 5.1-5.7) can start as soon as the schema models are drafted (don't need migrations to be runnable)
- US-003 migrations depend on US-002 models being complete

**Suggested execution order:**
1. US-001 (repo scaffolding) — do first, unlocks everything
2. US-002 (schema models) — start immediately after repo is set up
3. US-004 + US-005 (API exploration) — start in parallel once schema models are in progress
4. US-003 (migrations) — finalize after schema models are reviewed and stable

---

## Risks

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Phish.net API key provisioning takes time | Medium | Blocks US-004 | Apply early. If delayed, proceed with documentation from public API docs and test with key when it arrives. |
| Phish.net API has undocumented rate limits or changes | Low | Delays Sprint 1 | Conservative rate limiting from day 1. Document observed behavior. |
| Schema needs revision after API exploration reveals unexpected data shapes | Medium | Rework in US-002/003 | Draft schema from tech design, but expect refinement. Keep migrations flexible. |
| pgvector extension not available in Docker image | Low | Blocks US-002 | Use official `pgvector/pgvector:pg16` image which includes the extension. Verify in task 1.4. |

---

## Definition of Done — Sprint 0

Sprint 0 is complete when:

- [ ] Monorepo is scaffolded with backend (Python/uv), frontend (Next.js/TypeScript), and docs
- [ ] CI pipeline passes: linting, type checking, tests for both backend and frontend
- [ ] Docker Compose starts Postgres 16 with pgvector extension enabled
- [ ] CORS is configured on FastAPI (security blocker resolved)
- [ ] All 16+ SQLAlchemy models are implemented with provenance columns, correct types, and constraints
- [ ] All indexes from the tech design are defined (including HNSW, GIN, tsvector trigger)
- [ ] Alembic migration creates the full schema from scratch and rolls back cleanly
- [ ] Seed data script inserts realistic sample data (5-10 shows with full related records)
- [ ] Phish.net API v5 is fully documented: endpoints, sample responses, field mappings, rate limits, edge cases
- [ ] Phish.in API is fully documented: endpoints, tag vocabulary, field mappings, rate limits, licensing
- [ ] All documentation saved in `docs/api-exploration/`
- [ ] ER diagram produced
- [ ] README enables 5-minute local setup
- [ ] No unknowns blocking Sprint 1 ingestion work

---

## Testing Strategy

Sprint 0 is primarily infrastructure, so testing focuses on:

- **Unit tests:** SQLAlchemy model tests — verify table creation, constraints, provenance columns, era mapping utility
- **Migration tests:** Alembic upgrade/downgrade cycle on a fresh database
- **Integration tests:** Seed data script runs without errors; seeded data passes basic validation (FK integrity, provenance populated)
- **CI validation:** All checks pass on a clean checkout
- **Manual verification:** End-to-end dev setup walkthrough per README
