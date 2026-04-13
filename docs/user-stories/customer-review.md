# Phase 1 User Stories — Customer Review

> Reviewed: 2026-04-12
> Reviewer role: Customer / Beta Tester (all 4 personas)
> Stories reviewed: US-001 through US-028 (Phase 1, Sprints 0-3)

---

## Persona-by-Persona Review

### The Vet

**Core needs covered?**

Mostly yes. Song alias resolution (US-018), nickname lookup (US-027), hybrid search (US-017), and metadata filtering (US-016) are exactly the things a vet needs. The filter panel (US-024) with year/era/jam-chart-only toggle is solid — that is how I actually browse. The fact that "DWD > Groove" is an explicit test case in US-017 tells me someone on this team actually knows how vets talk.

**What's missing:**

- **Segue search.** This is huge. Vets argue about segues constantly. "Best Mike's > Hydrogen > Weekapaug" or "shows where they went Disease > Gin." US-016 has filtering by song and tags but I do not see any way to search for specific segue pairs or sequences. The `edges` table exists in the schema (US-002) with `segue_to` relationship type, but no story surfaces that to the user. This is a real gap.
- **Setlist sandwich / positional queries.** "What did they play after Hood in fall 97?" or "Shows where Antelope was the encore closer." The data model has `position_in_set` but no story lets me query on it. This would make vets feel like the system actually gets it.
- **Bustout awareness.** Vets love bustouts. "What songs had the longest gap before being played on 7/6/98?" The data is there (show dates + song appearances) but there is no story addressing gap calculation or bustout surfacing.
- **Comparison queries.** The customer skill file lists "Compare the Tahoe Tweezer to the Went Gin" as a representative query. I do not see any story that handles comparison. US-021 generates a grounded answer, which might handle it implicitly, but there is no explicit acceptance criterion for side-by-side or "vs." queries.

**Acceptance criteria realistic?**

- US-027 (Nickname Resolution) is P2. That needs to be higher. If I type "Tahoe Tweezer" and get nothing, I am closing the tab. Every vet tests this on day one. Bump it to P1 minimum.
- US-018 says "at least 30 common aliases." That is thin. There are easily 50+ that are in daily use on PT and Reddit. Slim, PYITE, Bag, Lizards, Bowie, SOAM, Melt, Fluff, Drowned, Piper, Simple, Caspian, Fuego, Rift, Stash, Lawn Boy, Possum, Julius, Limb, Wilson, AC/DC Bag, Fee, Sample, Suzy, Slave, Maze, 46 Days, Timber, Llama, Rocky Top, Contact, Sanity... you get the point. 30 is not enough. Make it 50+ and include a community contribution path.
- US-016 era mapping puts 3.0 as "2003-present." That is wrong and any vet will tell you. 3.0 is 2009-2020 (the hiatus ended in 2009, not 2003 — the 2003-2004 reunion run is its own thing). 4.0 starts in 2021 or 2023 depending on who you ask. This will get you roasted on Reddit.

**What would make me excited:**

The hybrid search plus nickname resolution working together. If I can type "jams like the Bomb Factory Tweeprise" and get back real results, I will tell every head I know about this app.

**What would make me disappointed:**

If the AI gives me a "best Tweezer" answer and does not include 12/29/94, 6/14/00, 8/31/12, or 7/31/13 in the top results. Or if it puts a 3.0 version above Fall 97 material without a good reason. Credibility is earned in the first 3 queries.

---

### The Explorer

**Core needs covered?**

This is actually the persona best served by Phase 1. The search interface (US-022), AI answer with citations (US-023), empty state with example queries (US-026), and vibes-based search (US-028) are all tailor-made for someone who does not know the catalog yet.

**What's missing:**

- **"Start here" guided paths.** The empty state in US-026 shows example queries, which is good. But an Explorer does not know what to ask. I would want something like "New to Phish? Try these 5 shows" or "The essential jams" as a curated landing experience, not just example search queries. A "starter pack" feature would go a long way.
- **Context for why something matters.** US-013 includes jam chart status and tags in performance documents, but the AI answer (US-021) does not have explicit criteria for explaining significance. If I search "best Ghost" and get back 11/17/97, the answer should tell me *why* — that it is a 20+ minute journey that defined Type II jamming for that song. The LLM might do this naturally from context, but it is not in the acceptance criteria.
- **"If you like X, try Y" recommendations.** The Vibes Seeker persona mentions this, but there is no story for explicit similarity-based recommendations. "I loved the Tweezer from 12/31/95, what else should I listen to?" This is how Explorers navigate.

**Acceptance criteria realistic?**

- US-022 says "results load within perceived 2-second target." That is good. Explorers will bounce if it feels slow.
- US-023 with clickable citations is smart. Being able to go from the answer to the specific show detail page (US-025) is the discovery loop that keeps an Explorer engaged.
- US-028 vibes search with only 5 test queries is thin. Explorers will use wildly creative language — "that one where Trey goes nuts," "chill stuff for a road trip," "the one everyone talks about from New Year's." You need more test coverage for freeform language.

**What would make me excited:**

Typing "I just got into Phish, what should I listen to first?" and getting an answer that sounds like a knowledgeable friend, not a Wikipedia article. With links to actually listen on Phish.in.

**What would make me disappointed:**

Getting a wall of dates and song names with no context. If I do not know what a "Type II Tweezer" means, the answer is useless. The AI needs to explain terms when the query suggests a newer fan.

---

### The Archivist

**Core needs covered?**

The schema design (US-002) is thorough and the provenance tracking is excellent — source_system, source_url, content_hash, confidence. That is exactly what I want. The show detail page (US-025) with full setlists and transitions is essential and it is here. Grounded answers with citations (US-021) are non-negotiable and they are P0. Good.

**What's missing:**

- **Setlist accuracy for edge cases.** US-011 mentions "known edge cases (festivals, special events, Halloween musical costumes)" but does not specify how they are handled. How does the system represent the Kasvot Vaxt set from 10/31/18? Is it under the real song names, the fictional band's song names, or both? What about the Remain in Light costume from 10/31/96 — those are Talking Heads songs played by Phish. This needs explicit handling or the data will be wrong.
- **Multi-set shows and special formats.** Big Cypress had a set that went past midnight into 1/1/00. Festival shows sometimes have different set structures. Magnaball had a drive-in set. How are these modeled? The schema has `set_number` but there is no story addressing non-standard set structures.
- **Transition notation precision.** US-025 says "arrows for segues: ->". But in Phish notation, there is a difference between -> (segue) and > (immediate transition without pause). Phish.net uses these distinctly. Getting this wrong will irritate every archivist.
- **Guest sit-in tracking.** The `edges` table has `guest_on` but no story surfaces guest appearances in search or display. "Shows where Carlos Santana sat in" or "all Page side projects at festival sets" — this data is in the model but not queryable.
- **Song debut / last played dates.** Archivists want to know "when was the last Harpua before tonight?" The data is implicit (you can compute it from performances) but there is no story making this a first-class feature.

**Acceptance criteria realistic?**

- US-006 says "at least 95% of known Phish shows." What about the remaining 5%? Which shows are expected to be missing and why? This needs to be documented. If 12/31/99 is in the missing 5%, that is unacceptable. If it is some obscure 1985 basement tape, fine.
- US-021 says "only use information from provided context — no hallucinated facts." This is critical. But what about well-known facts that the LLM already knows? If someone asks "who is the bassist in Phish" and the context does not include that, does the system refuse to answer? There needs to be a policy on common knowledge vs. retrieved facts.
- US-025 show detail page does not mention displaying song durations. Archivists want to see that the Tweezer was 36 minutes, not just that it happened. Duration is in the schema (US-002, `performances.duration`) but not in the display criteria.

**What would make me excited:**

If I go to `/shows/1997-11-22` and see the full setlist with correct segues, accurate transitions, jam chart highlights, and a link to the Phish.in recording. And the AI can tell me that the Halley's Comet that night was the first one in 48 shows.

**What would make me disappointed:**

Wrong dates. Wrong setlists. Missing segue notation. If 12/6/97 Wolfman's is listed as a standalone when it was part of a -> sequence, I am done. Accuracy is everything.

---

### The Vibes Seeker

**Core needs covered?**

US-028 is my story and it exists, which is great. The Tagin' Project integration (US-009) gives the system a real vocabulary for vibes. Hybrid search (US-017) combining semantic understanding with keywords means "dark spacey jam" should actually work.

**What's missing:**

- **Energy arc descriptions.** I do not just want jams that are "dark" — I want to know the shape. "Starts mellow, builds tension for 8 minutes, then peaks into full-band bliss." None of the retrieval documents (US-012, US-013) mention capturing energy arc or jam shape information. The Tagin' Project has some of this but it is inconsistent.
- **Duration as a vibe signal.** Short jams and long jams are different experiences. If I ask for "deep exploration," I probably want 15+ minute versions. There is no story connecting duration awareness to vibe-based search.
- **Mood playlists or sequences.** "Give me a 2-hour listening session of spacey ambient jams" — this is how Vibes Seekers actually use music. There is no story for multi-result curation or playlist generation.
- **"More like this" functionality.** If I find a jam I love, I want to say "more like this." This is the most natural Vibes Seeker interaction and it does not exist in Phase 1.
- **Tag display in results.** US-028 says results should include "tags, description snippet" but the search result cards in US-022 only mention "song name, show date, venue, snippet, and relevance indicator." Tags should be visible on the cards so I can judge vibe match at a glance.

**Acceptance criteria realistic?**

- US-028's 5 test queries are reasonable but I worry about the gap between those curated examples and real user language. "Hose" is a critical Phish term that is not in the test list — it means a jam where the band locks into a groove and just blasts you with sound. "Rager" is another one. "Bliss jam" vs "peak bliss" vs "blissful" should all work.
- The vibes search depends entirely on the quality of the retrieval documents and tags. If the Tagin' Project coverage is sparse for certain eras (early 1.0, some of 3.0), vibes search will have dead spots. There is no story addressing tag coverage gaps.

**What would make me excited:**

Typing "I want to feel like I am floating in space" and getting back the Went Gin, the 2/28/03 Piper, the Baker's Dozen Lawn Boy... jams that genuinely feel like weightlessness. And having the results explain *why* they match the vibe.

**What would make me disappointed:**

Getting generic "popular jams" when I ask for a specific vibe. If "dark ambient" returns the Tahoe Tweezer (which is more of a rage monster), the system does not get it.

---

## Day One Test Queries

These are the queries I would run within the first 10 minutes to decide if this app is legit:

1. "Best Tweezer ever" — the canonical vet test. Does it return the consensus picks?
2. "Tahoe Tweezer" — nickname resolution. Does it know what this means?
3. "Dark ambient jams from 1997" — vibes + year filter. Core use case.
4. "DWD > Gin" — abbreviation + segue search. Two hard problems at once.
5. "What happened at Big Cypress?" — open-ended show knowledge question.
6. "Shows where they played Harpua" — factual completeness check.
7. "Best show for a first-timer" — Explorer persona, subjective but important.
8. "Cowfunk groove jams 2.0 era" — vibes + era + community lingo.
9. "12/31/95 setlist" — exact date lookup, the Archivist's bread and butter.
10. "Jams like the Went Gin" — similarity search anchored to a famous version.
11. "When was the last time they played Fluffhead before Baker's Dozen?" — gap/bustout query.
12. "Machine gun Trey peak jams" — Trey style descriptor, very community-specific.
13. "What's the longest Ghost?" — superlative + specific song query.
14. "Chill jams for a road trip" — totally freeform vibes query, no Phish jargon.
15. "Compare Island Tour Roses to the Gorge 2018 Roses" — comparison with nicknames and dates.

---

## Gaps That Would Frustrate a Real Phish Fan

1. **No segue search.** The data model supports it (edges table) but no user-facing story exposes it. Phans obsess over segues. "Best > in Phish history" is a real conversation people have.

2. **Era mapping is wrong.** US-016 says 3.0 is 2003-present. The 2003-2004 run is universally considered a separate thing (some call it 2.5, some call it the reunion). 3.0 starts in 2009. 4.0 is debated but post-COVID Phish is widely recognized as a distinct era. Getting this wrong signals to the community that nobody on the team actually knows Phish.

3. **No gap/bustout awareness.** Bustouts are some of the most talked-about events in the community. "They played Destiny Unbound for the first time in 1,218 days" — that kind of stat drives Reddit threads. It is computable from the data but no story addresses it.

4. **No listening links in search results.** US-025 mentions linking to Phish.in recordings on the show detail page, but the search result cards (US-022) do not include a "listen" link. If I find a great jam, I want to listen to it *right now*. Making me click through to a detail page adds friction.

5. **Halloween costume sets are unaddressed.** This is a beloved Phish tradition and the data modeling edge cases are real. How do you handle a full album cover set?

6. **No support for multi-song jam vehicles.** "Best Mike's Groove" means Mike's Song > I Am Hydrogen > Weekapaug Groove as a unit. The system models individual performances but there is no concept of a jam suite or linked sequence as a searchable unit.

7. **Nickname list is too short.** US-027 lists 5 examples and says "at least 20." The community has hundreds of nicknamed versions. "Prague Ghost," "Amsterdam Gin," "Slip Stitch and Pass Disease," "Riverport Gin," "Deer Creek Disease," "Tower Jam" — this list needs to be crowdsourced or it will always feel incomplete.

8. **No attendance or popularity signals.** Phish.net has ratings per show. These are not explicitly surfaced in search ranking or display (US-012 mentions "average rating" in show summaries but it is not a filter or sort option). Vets want to sort by rating. Explorers benefit from seeing community consensus.

---

## Top 3 "Must Get Right" for MVP Credibility

### 1. Factual accuracy on core catalog data

If the setlist for 12/31/95 is wrong, or the AI says the wrong date for the Tahoe Tweezer, or it claims a song was played at a show where it was not — the app is dead on arrival. Phish fans are the most detail-obsessed music community on the planet. The ingestion pipeline (US-006, US-007, US-011) and the grounded answer generation (US-021) must be bulletproof on facts. One wrong date on Reddit and the reputation is cooked.

### 2. Song alias and nickname resolution

This is the handshake. When a vet types "YEM" or "Tahoe Tweezer" or "IT Ghost" and the system knows exactly what they mean, trust is established instantly. When it does not, the vet says "this was clearly built by someone who doesn't go to shows" and never comes back. US-018 and US-027 are absolutely critical and US-027 should not be P2. Ship with at least 50 aliases and 30 nicknamed versions.

### 3. Vibes search that actually works

This is the differentiator. Phish.net already does factual lookup. Relisten and Phish.in already do recording access. The thing that does not exist yet is an AI that understands "dark spacey jam" or "peak bliss" or "hose" and returns results that a real fan would agree with. If the vibes search (US-028) returns generic popular jams instead of genuinely matching the mood, the app is just a worse Phish.net. Get this right and you have something no one else has.

---

## Overall Assessment

The stories are well-structured and the technical foundation is strong. The schema design, provenance tracking, and hybrid search architecture show real thought. The persona definitions are accurate and the fact that the acceptance criteria reference actual Phish community terminology (Type II, cowfunk, hose) is encouraging.

The biggest risks are: (1) the era mapping error in US-016 which signals a knowledge gap, (2) US-027 nickname resolution being P2 when it should be P1, and (3) the absence of segue search despite having the data model for it. These are the things that will come up in the first 5 minutes of a vet using the app.

The Explorer and Vibes Seeker personas are well-served by these stories. The Archivist is mostly covered but will want duration display, transition notation precision, and edge case handling for costumes/festivals. The Vet has the most gaps — segue search, bustout awareness, positional queries, and comparison support are all missing.

Ship it as-is and the Explorer will be happy. But the Vet and the Archivist will find the holes fast, and those are the people who will champion or kill the app in the community. Fix the era mapping, bump nickname resolution, and add a segue search story, and you have a credible MVP that earns the right to grow.
