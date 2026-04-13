# Phase 2 User Stories — Exploration, Intelligence & Comparison

> Sprints 4-6 | 7 stories | Last updated: 2026-04-12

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

## Sprint 4 — Alias Ontology, Jam Segments & Catalog Intelligence

### US-031: Song Gap / Bustout Tracking

**Story:** As a Vet, I want to see how many shows elapsed between performances of a song so that I can identify bustouts and appreciate their significance.

**Acceptance Criteria:**
- Each performance record includes a computed "gap" field: number of shows since the song was last played
- Show detail page highlights bustouts (gaps > 50 shows) with the gap count
- AI answers can reference bustout significance ("this was the first Harpua in 48 shows")
- A dedicated "bustouts" query type: "biggest bustouts of 2023" or "when was the last Fluffhead before Baker's Dozen"
- Gap data is pre-computed and stored (not calculated at query time)

**Sprint:** 4
**Priority:** P0
**Dependencies:** US-006 (full show history)

---

### US-032: Multi-Song Jam Vehicles / Suites

**Story:** As a Vet, I want to search for multi-song suites (Mike's Groove, Tweeprise as Tweezer bookend, Forbin > Mockingbird) as unified jam vehicles so that the system understands these are single musical experiences.

**Acceptance Criteria:**
- A `jam_suites` reference table defines known multi-song vehicles:
  - Mike's Groove = Mike's Song > I Am Hydrogen > Weekapaug Groove
  - Forbin > Mockingbird = Colonel Forbin's Ascent > Fly Famous Mockingbird
  - Tweezer -> ... -> Tweezer Reprise (bookend pattern)
- Searching "best Mike's Groove" returns results that span the full suite, not just Mike's Song
- Suite detection: when all songs in a suite appear consecutively in a setlist, they are linked
- Show detail page visually groups suite songs together

**Sprint:** 4
**Priority:** P1
**Dependencies:** US-006, US-029 (segue search)

---

## Sprint 5 — Exploration Features

### US-033: Positional / Setlist Structure Queries

**Story:** As a Vet, I want to query by setlist position ("shows where Antelope closed the second set" or "what did they play after Hood in fall 97") so that I can explore set construction patterns.

**Acceptance Criteria:**
- Query understanding extracts positional terms: opener, closer, encore, "after [song]", "before [song]", set 1/2/3
- Search filters support: set number, position (opener/closer), and relative position (after/before a specific song)
- Results show full set context so the positional relationship is visible

**Sprint:** 5
**Priority:** P1
**Dependencies:** US-019 (query understanding), US-006 (position_in_set data)

---

### US-034: Guest Sit-In Search

**Story:** As an Archivist, I want to search for shows where specific guests sat in so that I can track collaborations and special appearances.

**Acceptance Criteria:**
- Guest appearances are surfaced from the `edges` table (`guest_on` type)
- Search query "shows with [guest name]" returns shows where that guest appeared
- Show detail page lists guest performers when present
- Guest names are normalized (handle variations like "Carlos Santana" vs "Santana")

**Sprint:** 5
**Priority:** P2
**Dependencies:** US-007 (notes ingestion — guest info often in show notes)

---

### US-035: "Start Here" Guided Discovery

**Story:** As an Explorer, I want curated entry points on the landing page ("New to Phish?", "Essential Jams", "Best of Each Era") so that I don't have to know what to search for.

**Acceptance Criteria:**
- Landing page includes 3-5 curated discovery paths below the search bar
- Each path is a pre-built query or curated list: "Essential Jams", "Best Show from Each Era", "The Must-Hear Versions", "Great Starter Shows"
- Curated content is editorial (hand-picked or AI-generated from high-rated, jam-charted performances)
- Paths are visually inviting, not just text links
- Each path leads to a search results page with a contextual header explaining the collection

**Sprint:** 5
**Priority:** P1
**Dependencies:** US-022 (search frontend), US-014 (embeddings — need data to curate from)

---

### US-036: "More Like This" Similarity Search

**Story:** As a Vibes Seeker, I want to click "more like this" on any search result to find similar performances so that I can go deeper into a vibe once I've found something I love.

**Acceptance Criteria:**
- Each search result card has a "More like this" action
- Clicking it runs a similarity search using the selected performance's embedding as the query vector
- Results are filtered to exclude the source performance
- Works in combination with active filters (e.g., "more like this, but from 1997")
- Results feel genuinely similar in mood/style, not just same-song results

**Sprint:** 5
**Priority:** P1
**Dependencies:** US-014 (embeddings), US-022 (search UI)

---

## Sprint 6 — Evaluation & Quality

### US-037: Comparison Mode

**Story:** As a Vet, I want to compare two specific performances side-by-side so that I can see the differences in duration, ratings, notes, tags, and community consensus.

**Acceptance Criteria:**
- Query patterns like "compare X to Y" or "X vs Y" trigger comparison mode
- Comparison displays both performances with: date, venue, duration, rating, jam chart notes, tags, review excerpts
- Differences are visually highlighted (which is longer, higher rated, etc.)
- Works with nicknames: "compare Tahoe Tweezer to Went Gin"
- Comparison results include the AI's synthesis of what makes each version distinct

**Sprint:** 6
**Priority:** P0
**Dependencies:** US-019 (query understanding), US-027 (nickname resolution)
