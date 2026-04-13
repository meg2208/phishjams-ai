# PM Response to Customer Review — Plan Adjustments

> Date: 2026-04-12
> Author: Product Manager
> Input: Customer Review (all 4 personas)

---

## Executive Summary

The customer review is sharp and the feedback is legitimate. The good news: most of what was flagged falls into three buckets, each with a different cost:

1. **Fix existing stories** — corrections to acceptance criteria, zero scope increase
2. **Small additions that slot into existing sprints** — natural fits that don't disrupt flow
3. **New stories for Phase 2** — real value, but right-sized for later

The philosophy: **every sprint should ship something a phan would notice.** We're not going to cram everything into Phase 1, but we are going to make sure Phase 1 earns credibility with vets and archivists, not just explorers.

---

## Part 1: Fix Existing Phase 1 Stories (No Scope Increase)

These are corrections and tightening of acceptance criteria. They don't add work — they prevent us from shipping something wrong.

### US-016: Fix Era Mapping (CRITICAL)

**Problem:** Era mapping says "3.0 (2003-present)." This is factually wrong and will get us roasted on Reddit.

**Fix:** Replace the era mapping acceptance criterion with:
- 1.0: 1983-2000 (with sub-eras: 1983-1987 early, 1988-1992 growth, 1993-2000 peak)
- Hiatus: 2000-2002
- 2.0 / Reunion: 2003-2004
- 3.0: 2009-2020
- 4.0: 2021-present
- Festival filter option (Clifford Ball, Great Went, Lemonwheel, Camp Oswego, IT, Coventry, Super Ball, Magnaball, Curveball, Mondegreen)

### US-018: Expand Alias Count

**Problem:** "At least 30 common aliases" is thin.

**Fix:** Change to "at least 60 common aliases" and add this acceptance criterion:
- Alias table seeded from a curated list covering all commonly used abbreviations on Phantasy Tour, Reddit r/phish, and Phish.net forums
- Include: DWD, YEM, CDT, NMINML, Hood, Mikes, Antelope, Slim, PYITE, Bag, Lizards, Bowie, SOAM, Melt, Fluff, Drowned, Piper, Simple, Caspian, Fuego, Rift, Stash, Possum, Julius, Wilson, Fee, Sample, Suzy, Slave, Maze, Llama, Reba, Gin, Tweeprise, Tweezer Reprise, Foam, Forbin, Mockingbird, 2001, BBFCFM, Crosseyed, BOAF, Moma, Wolfmans, Scents, Squirming Coil, Guyute, and more

### US-022: Add Tags and Listen Links to Result Cards

**Problem:** Result cards show "song name, show date, venue, snippet, relevance indicator" but no tags or Phish.in links. Vibes Seekers can't judge vibe match at a glance, and everyone wants to listen immediately.

**Fix:** Add to acceptance criteria:
- Result cards display relevant tags (from Tagin' Project) as small pills/badges
- Result cards include a "Listen on Phish.in" link when a recording is available
- Listen link opens the specific track on Phish.in (not just the show page)

### US-025: Add Transition Precision and Duration Display

**Problem:** "Arrows for segues: ->" conflates two distinct notations. Duration is in the schema but not displayed.

**Fix:** Replace/add acceptance criteria:
- Setlist uses standard Phish notation: ">" for segue (connected without pause) and "->" for transition (brief pause then connected). These are distinct and must match Phish.net's notation exactly.
- Song durations are displayed next to each performance (from Phish.in track data when available)
- Jam chart performances show duration prominently (this is how fans identify "the 36-minute Tweezer")

### US-027: Bump to P1, Expand Scope

**Problem:** P2 is too low. Vets will type "Tahoe Tweezer" on day one.

**Fix:**
- Priority: P2 -> **P1**
- Change "at least 20 famous nicknames" to "at least 40 famous nicknames"
- Add: nicknames are sourced from Phish.net jam chart entries, which frequently use location-based names

### US-028: Expand Test Queries

**Problem:** Only 5 test queries is thin for the differentiating feature.

**Fix:** Expand to 10+ test queries:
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
- Add: duration awareness — "deep exploration" should favor 15+ minute versions

### US-021: Add Significance Explanation and Common Knowledge Policy

**Problem:** No criterion for explaining *why* a performance matters. No policy for common-knowledge questions.

**Fix:** Add acceptance criteria:
- When citing a performance, the answer explains why it's significant (e.g., "the 11/17/97 Ghost is a 20-minute journey that defined Type II jamming for the song") — draw from jam chart descriptions, notes, and reviews
- Common knowledge policy: The AI may use widely known Phish facts (band member names, formation year, album titles) without requiring retrieval context. For any claim about specific shows, dates, performances, setlists, or ratings, the AI must cite retrieved evidence.
- When the query suggests a newer fan (e.g., "I just got into Phish"), the answer explains community terminology rather than assuming knowledge

### US-006: Clarify Ingestion Coverage Target

**Problem:** "At least 95% of known Phish shows" is vague. Which 5% are we okay missing?

**Fix:** Replace with:
- 100% of shows available through the Phish.net API are ingested
- Any shows not available via the API are documented with the reason
- Spot-check validation against known landmark shows: 12/31/95, 12/31/99 (Big Cypress), 8/17/97 (Went), 10/31/94 (first Halloween costume), all Baker's Dozen nights

### US-011: Add Costume and Festival Edge Cases

**Problem:** "Known edge cases are documented" is too vague for something this important.

**Fix:** Add specific acceptance criteria:
- Halloween musical costume sets are ingested with both the original artist/album context AND the Phish performance data (e.g., 10/31/96: both "Talking Heads - Remain in Light" context and individual song performances)
- Kasvot Vaxt (10/31/18) songs are stored under both fictional names and a note linking to the costume concept
- Festival shows with non-standard set structures (Big Cypress midnight set, Magnaball drive-in, etc.) use flexible set naming (not just numeric)
- Multi-night festivals are linked as a group while maintaining individual show identity

---

## Part 2: New Stories for Phase 1 (Small, Natural Fits)

These add genuine user value without disrupting the sprint flow. They slot into existing work streams.

### US-029: Segue-Aware Search (NEW — Sprint 2, P1)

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

**Rationale:** The data model already captures segues in the `edges` table and `transition_in`/`transition_out` on `performances`. This is a query feature, not new data. Vets will test this on day one. "Best > in Phish history" is a real conversation.

---

### US-030: Rating Display and Sort (NEW — Sprint 3, P1)

**Story:** As a Vet, I want to see show ratings from the Phish.net community and sort/filter results by rating so that I can quickly find consensus-great shows and performances.

**Acceptance Criteria:**
- Show ratings (from Phish.net reviews) are displayed on show detail pages and in search result cards
- Search results can be sorted by: relevance (default), rating (high to low), date (newest/oldest)
- A minimum rating filter is available (e.g., "only shows rated 4+ out of 5")
- Rating display uses a visual indicator (stars, number, or bar) — not just raw numbers

**Sprint:** 3 (alongside US-024 filter controls)
**Priority:** P1
**Dependencies:** US-008 (review ingestion), US-022 (search UI)

**Rationale:** Phish.net ratings are already ingested (US-008). Surfacing them in the UI is minimal work and adds huge value for both vets ("show me the best") and explorers ("where should I start").

---

## Part 3: Restructured Phase 2 — New Stories from Customer Gaps

These are genuinely valuable but would overload Phase 1. They belong in Phase 2, organized by which sprint they naturally fit.

### Sprint 4 — Alias Ontology, Jam Segments, & Catalog Intelligence

*Existing stories remain, plus:*

#### US-031: Song Gap / Bustout Tracking (NEW — Sprint 4, P0)

**Story:** As a Vet, I want to see how many shows elapsed between performances of a song so that I can identify bustouts and appreciate their significance.

**Acceptance Criteria:**
- Each performance record includes a computed "gap" field: number of shows since the song was last played
- Show detail page highlights bustouts (gaps > 50 shows) with the gap count
- AI answers can reference bustout significance ("this was the first Harpua in 48 shows")
- A dedicated "bustouts" query type: "biggest bustouts of 2023" or "when was the last Fluffhead before Baker's Dozen"
- Gap data is pre-computed and stored (not calculated at query time)

**Priority:** P0 — bustouts drive Reddit threads and community conversation
**Dependencies:** US-006 (full show history)

---

#### US-032: Multi-Song Jam Vehicles / Suites (NEW — Sprint 4, P1)

**Story:** As a Vet, I want to search for multi-song suites (Mike's Groove, Tweeprise as Tweezer bookend, Forbin > Mockingbird) as unified jam vehicles so that the system understands these are single musical experiences.

**Acceptance Criteria:**
- A `jam_suites` reference table defines known multi-song vehicles:
  - Mike's Groove = Mike's Song > I Am Hydrogen > Weekapaug Groove
  - Forbin > Mockingbird = Colonel Forbin's Ascent > Fly Famous Mockingbird
  - Tweezer -> ... -> Tweezer Reprise (bookend pattern)
- Searching "best Mike's Groove" returns results that span the full suite, not just Mike's Song
- Suite detection: when all songs in a suite appear consecutively in a setlist, they are linked
- Show detail page visually groups suite songs together

**Priority:** P1
**Dependencies:** US-006, US-029 (segue search)

---

### Sprint 5 — Exploration Features

*Existing stories (comparison, timeline, jam explorer, recommender) remain, plus:*

#### US-033: Positional / Setlist Structure Queries (NEW — Sprint 5, P1)

**Story:** As a Vet, I want to query by setlist position ("shows where Antelope closed the second set" or "what did they play after Hood in fall 97") so that I can explore set construction patterns.

**Acceptance Criteria:**
- Query understanding extracts positional terms: opener, closer, encore, "after [song]", "before [song]", set 1/2/3
- Search filters support: set number, position (opener/closer), and relative position (after/before a specific song)
- Results show full set context so the positional relationship is visible

**Priority:** P1
**Dependencies:** US-019 (query understanding), US-006 (position_in_set data)

---

#### US-034: Guest Sit-In Search (NEW — Sprint 5, P2)

**Story:** As an Archivist, I want to search for shows where specific guests sat in so that I can track collaborations and special appearances.

**Acceptance Criteria:**
- Guest appearances are surfaced from the `edges` table (`guest_on` type)
- Search query "shows with [guest name]" returns shows where that guest appeared
- Show detail page lists guest performers when present
- Guest names are normalized (handle variations like "Carlos Santana" vs "Santana")

**Priority:** P2
**Dependencies:** US-007 (notes ingestion — guest info often in show notes)

---

#### US-035: "Start Here" Guided Discovery (NEW — Sprint 5, P1)

**Story:** As an Explorer, I want curated entry points on the landing page ("New to Phish?", "Essential Jams", "Best of Each Era") so that I don't have to know what to search for.

**Acceptance Criteria:**
- Landing page includes 3-5 curated discovery paths below the search bar
- Each path is a pre-built query or curated list: "Essential Jams", "Best Show from Each Era", "The Must-Hear Versions", "Great Starter Shows"
- Curated content is editorial (hand-picked or AI-generated from high-rated, jam-charted performances)
- Paths are visually inviting, not just text links
- Each path leads to a search results page with a contextual header explaining the collection

**Priority:** P1
**Dependencies:** US-022 (search frontend), US-014 (embeddings — need data to curate from)

---

#### US-036: "More Like This" Similarity Search (NEW — Sprint 5, P1)

**Story:** As a Vibes Seeker, I want to click "more like this" on any search result to find similar performances so that I can go deeper into a vibe once I've found something I love.

**Acceptance Criteria:**
- Each search result card has a "More like this" action
- Clicking it runs a similarity search using the selected performance's embedding as the query vector
- Results are filtered to exclude the source performance
- Works in combination with active filters (e.g., "more like this, but from 1997")
- Results feel genuinely similar in mood/style, not just same-song results

**Priority:** P1
**Dependencies:** US-014 (embeddings), US-022 (search UI)

---

### Sprint 6 — Evaluation & Quality

*Existing stories remain, plus:*

#### US-037: Comparison Mode (moved from generic to specific)

**Story:** As a Vet, I want to compare two specific performances side-by-side so that I can see the differences in duration, ratings, notes, tags, and community consensus.

**Acceptance Criteria:**
- Query patterns like "compare X to Y" or "X vs Y" trigger comparison mode
- Comparison displays both performances with: date, venue, duration, rating, jam chart notes, tags, review excerpts
- Differences are visually highlighted (which is longer, higher rated, etc.)
- Works with nicknames: "compare Tahoe Tweezer to Went Gin"
- Comparison results include the AI's synthesis of what makes each version distinct

**Priority:** P0 (was implicit in Phase 2, now explicit)
**Dependencies:** US-019 (query understanding), US-027 (nickname resolution)

---

## Part 4: Updated Sprint-Story Mapping

| Sprint | Phase | Stories | What's New from Customer Feedback |
|--------|-------|---------|-----------------------------------|
| 0 | 1 | US-001 to US-005 | No changes |
| 1 | 1 | US-006 to US-011 | Tightened edge cases (costumes, festivals, coverage target) |
| 2 | 1 | US-012 to US-018, **US-029** | **+Segue search**, expanded aliases, fixed eras |
| 3 | 1 | US-019 to US-028, **US-030** | **+Rating sort**, bumped nickname to P1, expanded vibes tests, tags on cards, listen links |
| 4 | 2 | Existing + **US-031, US-032** | **+Bustout tracking, jam suites** |
| 5 | 2 | Existing + **US-033 to US-036** | **+Positional queries, guest search, guided discovery, "more like this"** |
| 6 | 2 | Existing + **US-037** | **+Explicit comparison mode** |

---

## Part 5: Updated Priority Summary

### Phase 1 — Changes

| Change | Impact |
|--------|--------|
| US-016 era mapping fixed | Prevents community credibility damage |
| US-018 aliases: 30 -> 60+ | Trust handshake with vets |
| US-022 tags + listen links on cards | Vibes Seeker and everyone benefits |
| US-025 transition precision + duration | Archivist credibility |
| US-027 P2 -> P1, 20 -> 40+ nicknames | Vet retention on day one |
| US-028 expanded test queries | Validates our differentiator |
| US-021 significance + common knowledge | Explorer and Archivist satisfaction |
| US-029 segue search (NEW) | Fills biggest vet gap |
| US-030 rating display/sort (NEW) | Universal value, low cost |

**Net Phase 1 impact:** 2 new stories, tightened criteria on 8 existing stories. Sprint 2 and Sprint 3 get slightly heavier but the new stories build on existing infrastructure (edges table, ratings from reviews). This is manageable.

### Phase 2 — New Stories

| Story | Sprint | Priority | Persona served |
|-------|--------|----------|---------------|
| US-031 Bustout tracking | 4 | P0 | Vet, Archivist |
| US-032 Jam suites | 4 | P1 | Vet |
| US-033 Positional queries | 5 | P1 | Vet |
| US-034 Guest search | 5 | P2 | Archivist |
| US-035 Guided discovery | 5 | P1 | Explorer |
| US-036 "More like this" | 5 | P1 | Vibes Seeker |
| US-037 Comparison mode | 6 | P0 | Vet |

---

## Part 6: Addressing the Customer's "Day One Test Queries"

How each of the 15 day-one queries maps to our updated plan:

| # | Query | Covered by | Phase |
|---|-------|-----------|-------|
| 1 | "Best Tweezer ever" | US-015 search + US-021 grounded answer | 1 |
| 2 | "Tahoe Tweezer" | US-027 nickname resolution (now P1) | 1 |
| 3 | "Dark ambient jams from 1997" | US-028 vibes + US-016 year filter | 1 |
| 4 | "DWD > Gin" | US-018 aliases + **US-029 segue search** | 1 |
| 5 | "What happened at Big Cypress?" | US-021 grounded answer + US-012 show summary | 1 |
| 6 | "Shows where they played Harpua" | US-015 search + US-016 song filter | 1 |
| 7 | "Best show for a first-timer" | US-021 answer + US-030 ratings | 1 |
| 8 | "Cowfunk groove jams 2.0 era" | US-028 vibes + US-016 era filter (fixed) | 1 |
| 9 | "12/31/95 setlist" | US-025 show detail page | 1 |
| 10 | "Jams like the Went Gin" | US-027 nickname + US-028 vibes (basic); **US-036 "more like this"** for full experience | 1 (basic) / 2 (full) |
| 11 | "Last Fluffhead before Baker's Dozen" | **US-031 bustout tracking** | 2 |
| 12 | "Machine gun Trey peak jams" | US-028 vibes (expanded tests) | 1 |
| 13 | "What's the longest Ghost?" | US-015 search + US-016 song filter + duration in results | 1 |
| 14 | "Chill jams for a road trip" | US-028 vibes (freeform test case) | 1 |
| 15 | "Compare Island Tour Roses to Gorge 2018 Roses" | **US-037 comparison mode** | 2 |

**Result: 12 of 15 day-one queries are answerable in Phase 1.** The 3 that require Phase 2 (bustout, similarity, comparison) are explicitly planned. That's a credible MVP.

---

## PM Recommendation

1. **Apply all Part 1 fixes immediately** — update the stories doc and backlog
2. **Add US-029 (segue search) and US-030 (rating display) to Phase 1** — they're natural fits
3. **Write the Phase 2 stories now** so they're ready when we get there
4. **Use the customer's 15 day-one test queries as our acceptance test suite** — if the MVP passes 12/15, we ship with confidence
5. **Do NOT try to pull bustouts or comparison into Phase 1** — they're valuable but the incremental value of getting Phase 1 right is higher than adding more features

The customer said it best: "Fix the era mapping, bump nickname resolution, and add a segue search story, and you have a credible MVP that earns the right to grow." That's exactly what this proposal does.
