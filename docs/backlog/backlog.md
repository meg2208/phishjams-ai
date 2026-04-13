# Product Backlog — Phish Jams AI

> 37 stories across Sprints 0-6 (Phase 1 + Phase 2) | Last updated: 2026-04-12

---

## Phase 1 — Text-First RAG MVP (Sprints 0-3)

### Prioritized Backlog

| ID | Title | Persona | Sprint | Priority | Dependencies | Status |
|----|-------|---------|--------|----------|-------------|--------|
| US-001 | Repository & CI Setup | Dev Team | 0 | P0 | — | Planned |
| US-002 | Canonical Postgres Schema Design & Implementation | Dev Team | 0 | P0 | US-001 | Planned |
| US-003 | Database Migrations Setup (Alembic) | Dev Team | 0 | P0 | US-002 | Planned |
| US-004 | Phish.net API Exploration & Key Provisioning | Dev Team | 0 | P0 | US-002 | Planned |
| US-005 | Phish.in API Exploration | Dev Team | 0 | P0 | US-002 | Planned |
| US-006 | Phish.net Show & Setlist Ingestion | Dev Team | 1 | P0 | US-003, US-004 | Planned |
| US-007 | Phish.net Jam Chart & Notes Ingestion | Dev Team | 1 | P0 | US-006 | Planned |
| US-008 | Phish.net Review Ingestion | Dev Team | 1 | P1 | US-006 | Planned |
| US-009 | Phish.in Recording & Tag Ingestion | Dev Team | 1 | P0 | US-003, US-005, US-006 | Planned |
| US-010 | Rate Limiting & Error Handling for Source APIs | Dev Team | 1 | P0 | US-006, US-009 | Planned |
| US-011 | Data Quality Validation | Dev Team | 1 | P1 | US-006, US-009 | Planned |
| US-012 | Show Summary Document Generation | Dev Team | 2 | P0 | US-007, US-008 | Planned |
| US-013 | Performance Document Generation | Dev Team | 2 | P0 | US-012 | Planned |
| US-014 | Embedding Generation with pgvector | Dev Team | 2 | P0 | US-012, US-013 | Planned |
| US-015 | Basic Search API | Explorer | 2 | P0 | US-014 | Planned |
| US-016 | Metadata Filtering | Archivist | 2 | P0 | US-015 | Planned |
| US-017 | Hybrid Search (Dense + Sparse) | Vet | 2 | P1 | US-014, US-015 | Planned |
| US-018 | Song Name Normalization for Search | Vet | 2 | P1 | US-015 | Planned |
| US-029 | Segue-Aware Search | Vet | 2 | P1 | US-006, US-015, US-018 | Planned |
| US-019 | Query Understanding Service | Dev Team | 3 | P0 | US-015, US-016, US-018 | Planned |
| US-020 | Cross-Encoder Reranking Pipeline | Dev Team | 3 | P1 | US-015, US-017 | Planned |
| US-021 | Grounded Answer Generation with Citations | Archivist | 3 | P0 | US-019, US-020 | Planned |
| US-022 | Frontend — Search Interface | Explorer | 3 | P0 | US-015 | Planned |
| US-023 | Frontend — AI Answer Display | Explorer | 3 | P0 | US-021, US-022 | Planned |
| US-024 | Frontend — Filter Controls | Vet | 3 | P1 | US-016, US-022 | Planned |
| US-025 | Frontend — Show Detail Page | Archivist | 3 | P1 | US-006, US-022 | Planned |
| US-026 | Empty Results & Error Handling | Explorer | 3 | P0 | US-022 | Planned |
| US-027 | Nickname & Famous Version Resolution | Vet | 3 | P1 | US-018, US-019 | Planned |
| US-028 | Vibes-Based Search | Vibes Seeker | 3 | P1 | US-014, US-019 | Planned |
| US-030 | Rating Display and Sort | Vet | 3 | P1 | US-008, US-022 | Planned |

---

## Phase 2 — Exploration, Intelligence & Comparison (Sprints 4-6)

| ID | Title | Persona | Sprint | Priority | Dependencies | Status |
|----|-------|---------|--------|----------|-------------|--------|
| US-031 | Song Gap / Bustout Tracking | Vet, Archivist | 4 | P0 | US-006 | Planned |
| US-032 | Multi-Song Jam Vehicles / Suites | Vet | 4 | P1 | US-006, US-029 | Planned |
| US-033 | Positional / Setlist Structure Queries | Vet | 5 | P1 | US-019, US-006 | Planned |
| US-034 | Guest Sit-In Search | Archivist | 5 | P2 | US-007 | Planned |
| US-035 | "Start Here" Guided Discovery | Explorer | 5 | P1 | US-022, US-014 | Planned |
| US-036 | "More Like This" Similarity Search | Vibes Seeker | 5 | P1 | US-014, US-022 | Planned |
| US-037 | Comparison Mode | Vet | 6 | P0 | US-019, US-027 | Planned |

---

## Summary by Sprint

| Sprint | Phase | P0 | P1 | P2 | Total |
|--------|-------|----|----|----| ------|
| 0 — Setup & Foundation | 1 | 5 | 0 | 0 | 5 |
| 1 — Data Ingestion | 1 | 4 | 2 | 0 | 6 |
| 2 — Retrieval & Search | 1 | 4 | 4 | 0 | 8 |
| 3 — AI Answers & Frontend | 1 | 5 | 6 | 0 | 11 |
| 4 — Alias Ontology & Catalog Intelligence | 2 | 1 | 1 | 0 | 2 |
| 5 — Exploration Features | 2 | 0 | 3 | 1 | 4 |
| 6 — Evaluation & Quality | 2 | 1 | 0 | 0 | 1 |
| **Total** | | **20** | **16** | **1** | **37** |

## Summary by Persona

| Persona | Phase 1 | Phase 2 | Total |
|---------|---------|---------|-------|
| Dev Team | 16 | 0 | 16 |
| Explorer | 4 | 1 | 5 |
| Archivist | 3 | 2 | 5 |
| Vet | 5 | 4 | 9 |
| Vibes Seeker | 1 | 1 | 2 |
| Vet, Archivist | 0 | 1 | 1 |

## Dependency Graph (Critical Path)

```
US-001 (Repo Setup)
  └─> US-002 (Schema Design)
        ├─> US-003 (Migrations)
        ├─> US-004 (Phish.net API Exploration)
        └─> US-005 (Phish.in API Exploration)
              │
              v
        US-006 (Show & Setlist Ingestion)
        ├─> US-007 (Jam Charts & Notes)
        ├─> US-008 (Reviews)
        ├─> US-009 (Phish.in Recordings & Tags)
        ├─> US-010 (Rate Limiting)
        ├─> US-011 (Data Quality Validation)
        └─> US-031 (Bustout Tracking) [Phase 2]
              │
              v
        US-012 (Show Summary Docs)
          └─> US-013 (Performance Docs)
                └─> US-014 (Embeddings + pgvector)
                      ├─> US-035 ("Start Here" Discovery) [Phase 2]
                      ├─> US-036 ("More Like This") [Phase 2]
                      └─> US-015 (Search API)
                            ├─> US-016 (Metadata Filtering)
                            ├─> US-017 (Hybrid Search)
                            ├─> US-018 (Song Alias Resolution)
                            │     └─> US-029 (Segue-Aware Search)
                            │     │
                            v     v
                          US-019 (Query Understanding)
                            ├─> US-021 (Answer Generation)
                            │     └─> US-023 (AI Answer Display)
                            ├─> US-033 (Positional Queries) [Phase 2]
                            └─> US-037 (Comparison Mode) [Phase 2]
                            
        US-022 (Search Frontend) ─> US-026 (Error Handling)
                                 ─> US-024 (Filter Controls)
                                 ─> US-025 (Show Detail Page)
                                 ─> US-030 (Rating Display & Sort)

        US-018 + US-019 ─> US-027 (Nickname Resolution)
                             └─> US-037 (Comparison Mode) [Phase 2]

        US-006 + US-029 ─> US-032 (Jam Suites) [Phase 2]

        US-007 ─> US-034 (Guest Search) [Phase 2]
```

## Notes

- **Sprint 3 is the heaviest sprint** (11 stories). The frontend stories (US-022 through US-026, US-030) can be developed in parallel with the backend AI answer pipeline (US-019 through US-021). Consider splitting frontend and backend work across team members.
- **US-027 (Nickname Resolution)** was bumped from P2 to P1 based on customer feedback — vets will type "Tahoe Tweezer" on day one and expect it to work. Expanded from 20 to 40+ nicknames.
- **US-018 (Song Aliases)** and **US-027 (Nicknames)** together cover the "speak my language" need. Aliases expanded from 30 to 60+ based on customer feedback.
- **US-029 (Segue Search)** and **US-030 (Rating Display)** are new Phase 1 stories added based on customer feedback. Both build on existing infrastructure (edges table, review ratings) with minimal incremental work.
- **Phase 2 stories (US-031 through US-037)** were defined based on customer feedback identifying gaps in the MVP. They are organized to build on Phase 1 infrastructure.
- **US-034 (Guest Search)** is the only P2 story remaining. It is valuable for the Archivist persona but can be deferred further if Sprint 5 is overloaded.
- **Data rights compliance** is embedded throughout: provenance tracking (US-002, US-006-US-009), API-only ingestion (US-004, US-005), and rights_class fields on all records.
- **Customer's 15 day-one test queries**: 12 of 15 are answerable in Phase 1. The 3 requiring Phase 2 (bustout tracking, similarity search, comparison mode) are explicitly planned.
