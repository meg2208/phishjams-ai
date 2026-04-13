# Tech Design vs. User Story Verification

> **Author:** Tech Lead (Claude)
> **Date:** 2026-04-12
> **Scope:** Phase 1 stories (US-001 through US-030) + Phase 2 readiness (US-031 through US-037)
> **Tech design version:** phase-1-technical-design.md (updated 2026-04-12)

---

## Phase 1 Story Coverage

| ID | Title | Verdict | Notes |
|----|-------|---------|-------|
| US-001 | Repository & CI Setup | COVERED | Appendix A defines repo structure; Section 9 defines CI pipeline, Docker Compose, uv/npm, pre-commit, `.env.example`. |
| US-002 | Canonical Postgres Schema | COVERED | Section 2 defines all required tables with provenance columns, edges, tags, and all constraints. |
| US-003 | Database Migrations Setup | COVERED | Alembic is specified in Section 9 (CI validates migrations), Section 3 (migration from schema), Appendix A (alembic directory). |
| US-004 | Phish.net API Exploration | COVERED | Section 3 maps all Phish.net endpoints to schema columns; `docs/api-exploration/` in Appendix A. |
| US-005 | Phish.in API Exploration | COVERED | Section 3 maps Phish.in endpoints; Tagin' Project tag vocabulary handled in tags table. |
| US-006 | Phish.net Show & Setlist Ingestion | COVERED | Section 3 defines full ingestion flow, upsert logic, parsing rules. 100% coverage requirement is implicit in the "paginated by year" approach. Spot-check landmarks now added to validation rules (Rule 11). **FIX APPLIED:** Added landmark spot-check validation rule. |
| US-007 | Jam Charts & Notes Ingestion | COVERED | Section 3 maps jamcharts endpoint; `is_jamchart` and `jamchart_description` on performances; notes table with `note_type`. |
| US-008 | Review Ingestion | COVERED | Section 3 maps reviews endpoint; `reviews` table with full schema. Priority-based ingestion (jam chart shows first) documented. |
| US-009 | Phish.in Recording & Tag Ingestion | COVERED | Section 3 maps recordings and tags; `recordings` table, `tags` table, `performance_tags` join. Show matching by date with mismatch logging. |
| US-010 | Rate Limiting & Error Handling | COVERED | Section 3 defines token bucket, exponential backoff, circuit breaker, checkpoint/resume. All AC met. |
| US-011 | Data Quality Validation | COVERED | Section 3 defines 10+ validation rules. Halloween costumes handled via `set_label` + `is_cover`/`original_artist`. **FIX APPLIED:** Added Kasvot Vaxt special case documentation, festival multi-night grouping via `festival_name`, and validation rules 11-13. |
| US-012 | Show Summary Document Generation | COVERED | Section 4 defines show summary template (500-1200 tokens) with all required fields. Content hash for regeneration. |
| US-013 | Performance Document Generation | COVERED | Section 4 defines performance template (300-800 tokens) with all required metadata fields including tags, transitions, duration, and recording availability. |
| US-014 | Embedding Generation with pgvector | COVERED | Section 5 defines OpenAI text-embedding-3-small, HNSW index, model versioning, batch pipeline. |
| US-015 | Basic Search API | COVERED | Section 7 defines `POST /api/search` with structured JSON, pagination, OpenAPI docs, health check. |
| US-016 | Metadata Filtering | COVERED | Section 5 defines pre-filter metadata table with year, era, song, venue, tour, tags, jamchart_only. Era mapping includes gap2. **FIX APPLIED:** Added `festival` filter (requires `festival_name` on shows) and `min_rating` filter. |
| US-017 | Hybrid Search (Dense + Sparse) | COVERED | Section 5 defines RRF fusion with configurable weights, tsvector for sparse, pgvector for dense. |
| US-018 | Song Name Normalization | COVERED | `song_aliases` table in Section 2; alias resolution algorithm in Section 5; Appendix B estimates 200 aliases (exceeds 60+ requirement). |
| US-019 | Query Understanding Service | COVERED | Section 6 defines two-tier approach (rule-based + Haiku fallback) with entity extraction for songs, dates, eras, venues, descriptors, structural terms, superlatives, and segue queries. |
| US-020 | Cross-Encoder Reranking | COVERED | Section 6 defines Cohere rerank API with disable flag, latency budget, top-N config. |
| US-021 | Grounded Answer Generation | COVERED | Section 6 defines system prompt with common knowledge policy, significance explanation, adaptive vocabulary, citation format. All AC met. |
| US-022 | Frontend -- Search Interface | COVERED | Section 8 defines ResultCard with tags as pills, Phish.in track-level listen links, loading states, example queries, mobile/desktop responsive. **FIX APPLIED:** Added `rating` and `phishin_track_url` to search response objects. |
| US-023 | Frontend -- AI Answer Display | COVERED | Section 8 defines AIAnswer component with clickable citations, loading skeleton, decline state, markdown rendering. |
| US-024 | Frontend -- Filter Controls | COVERED | Section 8 defines FilterPanel with year, song, era, jam chart toggle, removable chips, mobile drawer. **FIX APPLIED:** Added festival dropdown, minimum rating slider, and sort dropdown to FilterPanel. |
| US-025 | Frontend -- Show Detail Page | COVERED | Section 8 defines SetlistDisplay with transition precision (`>` vs `->`), duration display, `set_label` for non-standard sets, SSR, jam chart highlighting. **FIX APPLIED:** Added `set_label` to show detail API response. |
| US-026 | Empty Results & Error Handling | COVERED | Section 7 defines consistent error format; Section 8 defines error-display component, empty states, example queries. |
| US-027 | Nickname & Famous Version Resolution | COVERED | `nickname_lookup` table in Section 2; Tier 1 query understanding resolves nicknames; Appendix B estimates 50 nicknames (exceeds 40+ requirement). |
| US-028 | Vibes-Based Search | COVERED | Tags and jam chart descriptions feed into retrieval documents; Section 5 hybrid search handles semantic vibe queries; Section 9 eval harness includes vibe test queries. |
| US-029 | Segue-Aware Search | COVERED | Section 6 Tier 1 includes `segue_query` regex pattern; segue handling documented in search API; `edges` table with `segue_to` type supports the queries. |
| US-030 | Rating Display and Sort | COVERED | **FIX APPLIED:** Added `rating` column to `retrieval_documents` for pre-filter/sort; added `min_rating` to pre-filter table; added `rating` index; sort options (`rating_desc`) already in search API; ResultCard mentions rating badge; show detail page already had rating. |

---

## Gaps Found

All gaps identified below have been **fixed** in the tech design document.

### Gap 1: Missing `festival_name` field on `shows` table (US-016, US-011)

**Story requirement (US-016):** Festival filter option with specific festival names (Clifford Ball, Great Went, etc.).
**Story requirement (US-011):** Multi-night festivals linked as a group.

**Problem:** The `shows` table had `is_festival` boolean but no way to identify *which* festival or group multi-night festival shows together.

**Fix applied:** Added `festival_name VARCHAR(255)` to `shows` table. Added `festival` pre-filter to search. Added `idx_shows_festival` index. Added validation rule 13 (festival shows must have `festival_name`).

### Gap 2: Missing `rating` on `retrieval_documents` (US-030)

**Story requirement:** Search results can be sorted by rating; minimum rating filter available.

**Problem:** `retrieval_documents` had no `rating` column, so rating sort/filter would require a join to `shows` at query time, defeating the purpose of denormalized pre-filters.

**Fix applied:** Added `rating REAL` to `retrieval_documents`. Added `min_rating` pre-filter. Added `idx_rdocs_rating` index. Added `rating` and `phishin_track_url` to search response objects.

### Gap 3: Missing `set_label` in show detail API response (US-025)

**Story requirement:** Non-standard sets use flexible `set_label` naming.

**Problem:** The `/api/shows/{date}` response JSON example grouped by `set_number` but did not include `set_label`.

**Fix applied:** Added `set_label` field to the setlist group in the show detail API response.

### Gap 4: Kasvot Vaxt not explicitly addressed (US-011)

**Story requirement:** Kasvot Vaxt (10/31/18) songs stored under fictional names with a note linking to the costume concept.

**Problem:** The Halloween costume handling assumed all costumes are covers of real albums. Kasvot Vaxt is a fictional band -- the songs are Phish originals, not covers.

**Fix applied:** Added explicit Kasvot Vaxt handling in setlist parsing rules: songs stored as `is_cover = FALSE` with canonical fictional names, `set_label = "Musical Costume: Kasvot Vaxt"`, plus a linking note.

### Gap 5: Missing landmark spot-check validation (US-006)

**Story requirement:** Spot-check validation against known landmark shows (12/31/95, Big Cypress, Great Went, first Halloween costume, Baker's Dozen).

**Problem:** Validation rules checked structural integrity but did not include landmark-specific spot checks.

**Fix applied:** Added validation rule 11 (landmark show existence and structure verification) and rule 12 (Halloween costume metadata verification).

### Gap 6: Tech design header scope (US-029, US-030)

**Problem:** Header said "US-001 through US-028" but Phase 1 now includes US-029 and US-030.

**Fix applied:** Updated header to "US-001 through US-030".

---

## Phase 2 Readiness

| ID | Title | Readiness | Notes |
|----|-------|-----------|-------|
| US-031 | Song Gap / Bustout Tracking | READY | `performances.gap` field already exists in the schema. `is_debut` boolean exists. Gap data can be pre-computed during ingestion. The show detail page's SetlistDisplay already includes gap/bustout indicators. |
| US-032 | Multi-Song Jam Vehicles / Suites | READY | `edges` table supports `follows` and `contains` relationship types suitable for suite linking. `performances` has `set_number` + `position_in_set` for consecutive detection. A `jam_suites` reference table is a simple addition. |
| US-033 | Positional / Setlist Structure Queries | READY | `performances.set_number` and `performances.position_in_set` provide full positional data. The query understanding service (US-019) already extracts structural terms like "opener", "closer", "encore". Adding "after [song]" / "before [song]" is an extension of Tier 1 patterns. |
| US-034 | Guest Sit-In Search | READY | `edges` table supports `guest_on` edge type. Guest names can be stored in `edges.label`. Show notes (US-007) often contain guest info. No schema changes needed. |
| US-035 | "Start Here" Guided Discovery | READY | The frontend architecture (landing page with example queries) is designed to accommodate curated paths. Retrieval documents with ratings, jam chart status, and tags provide the data for curation. No schema changes needed. |
| US-036 | "More Like This" Similarity Search | READY | `document_embeddings` table stores vectors. Using a performance's embedding as a query vector is a straightforward pgvector operation. The search API's filter infrastructure allows "similar to X but filtered by Y". No changes needed. |
| US-037 | Comparison Mode | READY | Query understanding (US-019) already extracts comparison patterns (`comparison` field in Haiku output). Nickname resolution (US-027) enables "compare Tahoe Tweezer to Went Gin". The performance document template includes all comparison-relevant fields (duration, rating, tags, notes). The `/api/ask` endpoint can handle comparison prompts with two retrieved documents. Consider adding a dedicated `POST /api/compare` endpoint in Phase 2 for cleaner UX. |

**Overall Phase 2 readiness: Strong.** No Phase 1 decisions create obstacles for Phase 2 features. Key enablers:
- The `edges` table's polymorphic design accommodates suites, guests, and new relationship types without schema migration.
- `performances.gap` is already in the schema, ready for pre-computation.
- The query understanding two-tier architecture is extensible (add new Tier 1 patterns for positional queries).
- The embedding infrastructure supports similarity search natively.

---

## Recommended Design Changes

All recommended changes have been **applied directly** to `phase-1-technical-design.md`. Summary of changes made:

1. **Header scope:** Updated from "US-001 through US-028" to "US-001 through US-030"
2. **`shows` table:** Added `festival_name VARCHAR(255)` column for festival grouping and filtering
3. **`retrieval_documents` table:** Added `rating REAL` and `phishin_track_url TEXT` columns
4. **Index strategy:** Added `idx_shows_festival`, `idx_rdocs_rating` indexes
5. **Pre-filter table:** Added `min_rating` and `festival` filters
6. **Search API request:** Added `festival` and `min_rating` to filter example
7. **Search API response:** Added `rating` and `phishin_track_url` to result objects
8. **Show detail API response:** Added `set_label` to setlist group
9. **Setlist parsing rules:** Added Kasvot Vaxt special case and multi-night festival grouping documentation
10. **Validation rules:** Added rules 11 (landmark spot-checks), 12 (Halloween costume metadata), 13 (festival name completeness)
11. **FilterPanel component:** Added festival dropdown, minimum rating slider, and sort dropdown

No architectural changes were needed. All fixes are additive (new columns, new filters, new validation rules) and do not break existing design decisions.
