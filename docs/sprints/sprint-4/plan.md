# Sprint 4 — Data Enrichment (Revised)

> **Preceding sprint:** Sprint 3 (complete — search API + AI answers + frontend MVP)
> **Stories:** US-040, US-041, US-042, US-043, US-044, US-045
> **Sprint goal:** Fix the retrieval quality gap by enriching documents with review-derived vibe data, LLM classifications, and nickname lookups.

---

## Key Insight (from Phase 1 testing)

The #1 quality problem is that performance retrieval docs are too thin (46 tokens avg) and lack vibe language. Meanwhile, we have **16,194 reviews** containing exactly the language fans search with:
- 3,164 reviews mention "funk"
- 2,993 mention "hose"
- 2,598 mention "groove"
- 1,928 mention "space/spacey"

Reviews are the missing bridge between how data describes jams (editorial) and how fans search for them (vibes).

---

## Sprint Goals (revised)

1. **Enrich vibe classification with review data** — feed Haiku both jam chart descriptions AND review excerpts for richer, more accurate vibe tags
2. **Inject review excerpts into retrieval documents** — performance docs go from 46 tokens to ~150+ tokens with fan language
3. **Generate show-level review summaries** — new doc type capturing fan consensus
4. **Seed nickname lookups** ✅ (done — 46 nicknames)
5. **Add Cohere reranking** ✅ (done — integrated into search pipeline)

---

## Execution Order (revised)

### Already Done
- **US-045** — 46 nicknames seeded + query resolution ✅
- **US-044** — Cohere rerank-v3.5 integrated ✅

### Remaining
1. **US-040 + US-041 (revised)** — Review-enriched vibe + Type I/II classification
   - Reset 350 already classified (used jam chart only)
   - Updated Haiku prompt includes jam chart description + top review excerpts
   - Richer input → better vibe tags, more accurate Type I/II
   - ~5,043 calls at ~2/sec = ~45 min

2. **US-042 (revised)** — Enrich retrieval docs with reviews + vibe data
   - Inject review excerpts into performance docs (song-specific sentences)
   - Inject vibe tags, Type I/II, energy arc from classification
   - Generate new `review_summary` doc type for shows with 5+ reviews
   - Re-embed all enriched documents (~$0.10)

3. **US-043** — Phish-only show filtering

## Estimated Costs

- Haiku classification (5,043 calls with reviews): ~$1.00
- Review summary generation (~2,400 shows): ~$0.50
- Re-embedding enriched docs: ~$0.10
- Cohere reranking: free tier
- **Total: ~$1.60**
