# Sprint 4 — Data Enrichment

> **Preceding sprint:** Sprint 3 (complete — search API + AI answers + frontend MVP)
> **Stories:** US-040, US-041, US-042, US-043, US-044, US-045
> **Sprint goal:** Fix the retrieval quality gap by enriching documents with vibe classifications, Type I/II labels, and nickname lookups. No new user features — pure quality improvement.

---

## Sprint Goals

1. **Classify all 5,043 jam chart performances** with vibe tags, Type I/II, and energy arc descriptions using Haiku
2. **Enrich retrieval documents** with the new classifications and re-embed
3. **Seed nickname lookups** and integrate into query understanding
4. **Add Cohere reranking** to the search pipeline

---

## Execution Order

1. **US-040 + US-041** — LLM vibe + Type I/II classification (one Haiku call per jam chart perf)
2. **US-042** — Enrich retrieval docs with new data, regenerate, re-embed
3. **US-045** — Seed nickname lookups
4. **US-044** — Cohere reranking
5. **US-043** — Phish-only filtering

## Estimated Costs

- Haiku classification (5,043 calls): ~$0.75
- Re-embedding enriched docs: ~$0.10
- Cohere reranking (dev testing): free tier
