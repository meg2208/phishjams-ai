# Baseten RAG Upgrade Plan

> **Status:** Design doc, not yet implemented.
> **Owner:** Tech Lead + AI Expert.
> **Related:** `variant-framework.md` (the A/B infrastructure every step depends on); `ask-request-architecture.md` (current system).
> **Created:** 2026-04-20.

## Context

Phish Jams AI today is a working RAG system: hybrid dense + sparse retrieval over 42,291 documents in Postgres + pgvector, Cohere reranking, multi-provider LLM answer generation (GPT-5.4-mini default, Claude and Gemini selectable). It's good enough to demonstrate the concept. It is not yet better than what a generic ChatGPT wrapper would give a Phish fan.

This plan describes how to cross that gap — specifically by **owning the embedding and reranker layers** so we can fine-tune them on Phish-specific retrieval pairs. That fine-tuning is the real moat. Everything else is either a prerequisite to it or a complement.

The user's explicit request: *"I really want to make sure that we can improve the quality of our app as much as possible, while leaning on using baseten as much as possible."* This plan takes that literally — every component that can reasonably run on Baseten does.

## The thesis — why Baseten, and why fine-tuning is the real win

A knowledgeable Phish fan is a very specific kind of user. They don't want generic music-discovery AI; they want a system that understands:
- *Type I vs Type II* as a structural property of jams (composed vs free-form)
- *Eras* ('92, Fall '97 cowfunk, 3.0, 4.0) as clusters of musical style
- *Nicknames* ("Tahoe Tweezer" = 7/31/13 specifically)
- *Vibe descriptors* (bliss, rage, cowfunk, dark ambient, hose) as genuine semantic categories

Off-the-shelf models — OpenAI embeddings, Cohere reranker, generic LLMs — treat Phish content as music-in-general. They get the gross features right (song title, date) but lose the nuance. A reranker that knows "1997 Tweezer" means *long, funk-driven, Type II, likely >15 minutes* is something no generic model will ever be.

**The only way to get that specificity is to fine-tune on Phish-domain pairs.**

Fine-tuning requires:
1. A model we own and can retrain (i.e., open-weights, not Cohere/OpenAI APIs)
2. Infrastructure to train and deploy at reasonable cost
3. Training data (can be synthesized from existing jam charts, reviews, and tags)

Baseten provides (1) via its open-source model library and Truss packaging, and (2) via BEI dedicated deployments with scale-to-zero. It's the right platform for this.

**The Baseten upgrade is not about "using Baseten" — it's about getting to the point where we can fine-tune.** Steps 1-3 are deployment. Steps 4-5 are the actual win.

## Current state (2026-04-20)

| Component | Current | Hosted by |
|---|---|---|
| Canonical DB | Postgres | Railway |
| Vector index | pgvector HNSW on `document_embeddings` (42,291 rows, 1536d) | Railway Postgres |
| Embedding (ingest + query) | `text-embedding-3-small` | OpenAI API |
| Sparse retrieval | Postgres tsvector + GIN | Railway Postgres |
| RRF fusion | In-app Python | — |
| Reranker | `rerank-v3.5` | Cohere API |
| Answer LLM | `gpt-5.4-mini` default; Claude Haiku / Sonnet / Opus + Gemini 2.5 Flash selectable | OpenAI / Anthropic / Google |
| Vibe classifier (offline) | Claude Haiku (5,043 of 46,747 performances = **11% coverage**) | Anthropic API |
| Query understanding | Rule-based regex + song-alias + nickname-lookup | In-app |

Critical observability: the full `/ask` request is phase-timed and logged. Baseline latencies on GPT-5.4-mini default:
- Embed query: ~800ms (OpenAI round-trip)
- Dense SQL: ~60ms
- Sparse SQL: ~5ms
- Rerank: ~470ms (Cohere round-trip)
- Answer LLM: ~5000ms (GPT-5.4-mini on ~3k input tokens)
- **Total: ~7s end-to-end**

Known gaps (from `ask-request-architecture.md` §9 and the memory file):
- 89% of performances have no Type I/II label — queries leaning on vibe filters implicitly filter to the classified 11%
- No eval set; every change is vibes-based
- Embed query failure = `/ask` failure (OpenAI is a single point on the critical path)
- No query expansion (HyDE) — dense retrieval embeds the raw query verbatim

## Baseten surface area

| Baseten product | What it is | How we use it |
|---|---|---|
| **BEI** (Baseten Embeddings Inference) | High-throughput runtime for embedding, reranker, and classifier models (2× throughput vs TEI, 10% lower latency) | Host our embedding model, reranker, and fine-tuned classifier. OpenAI-compatible embeddings API makes integration a `base_url` swap. |
| **Model APIs** | OpenAI-compatible endpoints for DeepSeek / Llama / Qwen with automatic prompt caching | Cheap utility LLM for HyDE query expansion. Caches our HyDE system prompt automatically. |
| **Dedicated Deployments** | Pick exact GPU + autoscaling profile + scale to zero | Right for the embedding and reranker when we move off shared endpoints. Scale to zero matters for hobby traffic. |
| **Chains SDK** | Compose multi-step inference as peer-to-peer Chainlets, each with its own hardware | Reshape `/ask` as a Chain once the monolithic handler shows stress. Not urgent. |
| **Truss** | Package any HuggingFace or custom model into a deployable image | Fine-tune DeBERTa / BGE reranker / embedding model, package, deploy. |

## The plan — 5 phases

Phase dependencies: 0 ⟶ 1 ⟶ 2 ⟶ 3 ⟶ 4. Phase 0 is prerequisite for everything. Phases 1-4 can extend in parallel where resources allow, but quality measurement within each phase requires Phase 0 to be mature.

---

### Phase 0 — Foundation (2 weeks equivalent)

**Ship:**
- **Eval harness** at `backend/phishjams/eval/` with 30+ gold queries graded for:
  - Citation accuracy (does `[N]` actually support the claim in the answer?)
  - Hallucination rate (any invented dates / venues / durations?)
  - Retrieval recall@10 against human-judged relevant-doc sets
  - "I don't know" behavior (does the model say so when context is thin?)
  - Query type coverage: specific-date, vibe-based, comparison, listing, unknowable
- **Thin variant framework** (from `variant-framework.md` weeks 1-2): registry tables, table rename for existing embeddings, routing layer, response metadata with `variants` block. No shadow mode yet.

**Why first:** without the eval harness, every claim in Phases 1-4 ("Gemma is better than OpenAI") is gut feel. The design doc §9.3 already names this as Sprint 6 debt. Without the variant framework, every swap is a risky one-way migration.

**Quality impact:** 0 directly. Infrastructure only. Enables all subsequent measurement.

**Cost:** developer time, no infrastructure. Eval gold set takes a human (you) ~4-6 hours to curate.

---

### Phase 1 — Deploy off-the-shelf models on Baseten (3 weeks equivalent)

Three parallel deployments that prepare the ground for Phase 2's fine-tuning. Order within the phase is by blast radius, not dependency.

#### 1a. Reranker: Cohere `rerank-v3.5` → BAAI `bge-reranker-v2-m3` on BEI

**Rationale:** smallest blast radius (reranker already fails gracefully to identity). Quality parity expected on general retrieval (agentset.ai benchmarks show both show "sharp spikes in select cases" without clear winner). **The real prize: owning the reranker unlocks Phase 2 fine-tuning.**

**Deliverables:**
- `bge-reranker-v2-m3` deployed on BEI via Truss (FP8 quantized per Baseten's docs)
- `RERANKER_VARIANT=cohere_v35 | baseten_bge_v2_m3` in config
- Registered in `component_variants` (shadow status for A/B)
- A/B on eval set: Cohere vs BGE; if parity, promote BGE to active
- Cohere API remains as cross-provider fallback when BGE is primary

**Quality hypothesis:** parity within eval noise. Not a quality win on day 1.

**Cost:** BEI dedicated deployment, ~$50-100/mo at hobby traffic with scale-to-zero.

**Risk:** low. The reranker is an advisory stage — retrieval can complete without it.

#### 1b. Embedding: `text-embedding-3-small` → `EmbeddingGemma-300M` on BEI

**Rationale:** MTEB top-of-class for <500M params. Matryoshka Representation Learning lets us stay at 1536d (zero-migration) or step to 768d. Open-weights unlocks Phase 2 fine-tuning. Cheaper GPU than Qwen3-8B (H100 MIG vs H100 full).

Alternative considered: **Qwen3-Embedding-8B**. Better MTEB scores (70.58 multilingual), wider Matryoshka range (32-4096 dims), 32K context. But needs full H100 and costs 3-5× more. EmbeddingGemma first; upgrade to Qwen3 later if eval demonstrates a ceiling.

**Deliverables:**
- EmbeddingGemma deployed on BEI (OpenAI-compat embeddings API — `_embed_query` needs only a `base_url` swap)
- New table `document_embeddings_gemma_300m` (via variant framework)
- Backfill: 42,291 embeddings in parallel batches; ~5 minutes on BEI at claimed 2× TEI throughput
- Shadow mode at 10% sample rate for 7-10 days
- Analyze: Jaccard @10 agreement with OpenAI; disagreement queries reviewed manually
- Promote to active if Phish-domain retrieval wins

**Quality hypothesis:** modest win on vibe queries where OpenAI's generalist embedding gets confused by Phish-specific descriptors. Larger win on long documents (our show_summary bodies often exceed 1k tokens — OpenAI truncates at 8191 but isn't optimized for that regime).

**Cost:** BEI dedicated deployment for EmbeddingGemma, ~$30-60/mo with scale-to-zero. One-shot backfill cost: ~$1-3. Ongoing query-time embedding cost is negligible at hobby traffic.

**Risk:** medium. Embeddings are the primary retrieval signal. Variant framework keeps both alive, so rollback is a config flag.

#### 1c. Type I/II + vibe classifier on BEI (closes the 11% coverage gap)

**Rationale:** this is the single biggest known gap in the system today. Queries like "peak Type II Tweezer" silently filter to the 11% of performances that Claude Haiku has classified. Running classification across all 46,747 performances requires a cheap, fast classifier — not a Claude call per performance.

**Deliverables:**
- Fine-tune DeBERTa-v3-base (or Qwen3-Embedding-0.6B with a classification head) on BEI via Truss
- Training data: the existing 5,043 Claude-labeled performances as seed + LLM-generated augmentation (prompt Claude to label another 5k from jam chart descriptions + review text, confidence-weighted)
- Multi-label output: `jam_type` (Type I / Type II / unclear), `vibe_tags` (bliss, rage, cowfunk, dark, etc.), `energy_arc` (build / peak / sustain / decline)
- Deploy as BEI classifier endpoint
- Backfill: run inference across all 46,747 performances (~minutes at BEI throughput)
- Store labels in `performances.jam_type`, `performances.vibe_tags`, `performances.energy_arc`
- Update `query_understanding.py` to trust the full catalog (remove implicit 11% filter)

**Quality hypothesis:** **transformative for vibe-oriented queries.** Queries like "dark Ghost" or "peak bliss Tweezer" currently return a heavily biased subset. Full coverage unblocks retrieval for 89% of the catalog that was previously invisible to vibe filters.

**Cost:** training on BEI one-shot (~$5-15). Ongoing inference cost: negligible (classifier runs only during backfill and on new ingests, not per query). Hosted deployment: ~$20-40/mo with scale-to-zero, or $0 if we run it batch-style on-demand.

**Risk:** low. Classifier output is offline data — it sits in database columns. No runtime dependency; if the classifier is wrong, we re-run with a better model. Reversible.

---

### Phase 2 — Fine-tuning: THE MOAT (4 weeks equivalent)

This is the phase that makes Phish Jams AI structurally different from a ChatGPT wrapper. Phase 1 deployed models we *own* — Phase 2 makes them *ours*.

#### 2a. Phish-domain reranker

**Rationale:** the highest-leverage quality change we can make. A reranker that's seen 10,000 (query, correct-document, hard-negative) triplets from Phish will understand the domain in a way no generic model does.

**Training data synthesis** (~5-10k triplets):

| Query template | Positive source | Hard-negative source |
|---|---|---|
| "best Tweezer of 1997" | Jam chart-flagged 1997 Tweezers | Non-chart 1997 Tweezers, Tweezers from other years |
| "Tahoe Tweezer" | 7/31/13 Tweezer performance doc | Other Tweezers from 2013, other Tahoe shows |
| "dark Type II Ghost" | Jam-charted Ghost with dark+Type II vibe tags | Type I Ghost, non-dark Type II Ghost |
| "bustout Fluffhead 2009" | High-gap Fluffhead from 2009 | Low-gap Fluffheads, Fluffheads from other years |
| "cowfunk Fall 1997" | Shows from Fall 1997 with funk tags | Fall 1997 shows without funk, cowfunk shows from other eras |

Each template → 100-500 instances via programmatic enumeration over the catalog. Total: ~5k-10k triplets from the existing data; augment with LLM-paraphrased query variants for another 2-5k.

**Deliverables:**
- `bge-reranker-v2-m3` fine-tuned on the triplet dataset, deployed on BEI via Truss
- Shadow-mode A/B against the off-the-shelf BGE reranker from Phase 1a
- Eval on gold set with emphasis on queries that exercise Phish-specific structure (Type I/II, era, nickname, vibe)

**Quality hypothesis:** double-digit % improvement in NDCG@10 on Phish-specific queries. Parity or mild degradation on purely generic queries ("list all shows from 1993") where specialization doesn't help — that's a fine tradeoff.

**Cost:** training: ~$20-50 one-shot (single H100 hour). Deployed: replaces the off-the-shelf reranker at same ~$50-100/mo BEI cost.

**Risk:** medium-high. Fine-tuning on synthesized data can bias the model toward the synthesis patterns and hurt real-query performance. Mitigated by keeping off-the-shelf BGE in the variant registry as fallback and requiring eval-set + shadow-log wins before promotion.

#### 2b. Phish-domain embedding (fine-tune EmbeddingGemma)

**Rationale:** same logic as the reranker — an embedding model that's seen Phish-domain contrastive pairs will place "Tahoe Tweezer" close to the 7/31/13 document in vector space, where a generic model places it in the general "Tweezer" region.

**Training approach:** contrastive fine-tuning on pairs generated from the same data as Phase 2a. Train for retrieval specifically: (query, correct-doc) are positives; (query, unrelated-doc) are negatives.

**Deliverables:**
- Fine-tuned EmbeddingGemma on BEI
- New table `document_embeddings_gemma_ft_v1`; backfill (~5-10 min)
- Shadow mode against Phase 1b's off-the-shelf EmbeddingGemma

**Quality hypothesis:** clear win over off-the-shelf for queries that the generic embedding handles poorly today — especially vibe and nickname queries. Probably parity on pure keyword queries.

**Cost:** training ~$15-30 one-shot. Deployed: same ~$30-60/mo as Phase 1b.

**Risk:** medium. Catastrophic forgetting is possible — the fine-tuned model might perform worse on generic music-discovery queries. Eval set needs coverage of both Phish-specific and generic queries to catch this.

---

### Phase 3 — Query augmentation: HyDE (2 weeks equivalent)

**Rationale:** users ask underspecified queries ("best Ghost of 2019"). Dense retrieval embeds the raw query verbatim, so "best" becomes noise rather than signal. HyDE generates 2-3 hypothetical *answer* paragraphs, embeds those, and fuses them into retrieval.

**Architecture:**
```
user query ──▶ Baseten Model APIs (Llama 3.3 70B)
                │
                ├─▶ hypothetical answer 1 ──▶ embed ─┐
                ├─▶ hypothetical answer 2 ──▶ embed ─┼──▶ merge into RRF
                └─▶ hypothetical answer 3 ──▶ embed ─┘
```

**Deliverables:**
- HyDE generation path using Baseten Model APIs (OpenAI-compat, automatic prompt caching — our system prompt amortizes to ~free)
- Feature flag: `HYDE_MODE=off | shadow | on`
- Shadow mode first to measure recall@10 delta before enabling
- Final fuse: HyDE-derived candidates and raw-query candidates merge into the existing RRF step

**Quality hypothesis:** +15-25% recall@10 on underspecified vibe queries. Near-zero impact on already-specific queries (HyDE basically re-derives the original query). Worth it only if the delta is meaningful and the latency cost is tolerable.

**Cost:** one extra LLM call (~$0.0002 per request with prompt cache hits) + N extra embedding calls per request. At hobby traffic, ~$1-5/mo. At scale, dominated by the extra embedding calls.

**Risk:** low. Feature-flagged; HyDE can be disabled without code changes.

---

### Phase 4 — Optional: Chains SDK restructure (deferred)

**Rationale:** each step in `/ask` has a different hardware profile. Query understanding + DB calls are CPU-bound; embedding, rerank, and LLM generation are GPU-bound with different optimal instance types. Monolithic FastAPI handler couples all of it on one process.

**Why deferred:** current traffic doesn't stress the monolith. Design doc §9.5 promotion signal: "when we can't diagnose a perf cliff, promote to Chains." We aren't there.

**If/when we go:** each step becomes a Chainlet. Baseten Chains gives independent autoscaling per component, peer-to-peer Chainlet communication (claimed latency win vs centralized orchestrator), Chains-Watch observability for live patching.

**Quality impact:** zero. Operational improvement only.

---

## Cost analysis

### How the costs actually work (read this first)

There are three separable cost buckets. Conflating them is easy and misleading.

**Bucket 1 — One-time: generating document embeddings.** When we add an embedding variant, we run the embedding model over all 42,291 documents once and store the vectors in pgvector. After that, those vectors sit in Postgres forever at zero marginal cost. This is a **one-shot cost per variant** (~$1-3 per variant on BEI).

**Bucket 2 — One-time: fine-tuning.** Training a fine-tuned reranker / embedding / classifier is a single training run on Baseten (~$15-50 each). The output is a model artifact. Pay once, keep the artifact.

**Bucket 3 — Ongoing: hosting the inference endpoint.** Every `/ask` request embeds the user's query text in real time to do vector search. That requires an **always-reachable** embedding endpoint. Same logic for the reranker (needed on every request) and the answer LLM. This is where the monthly cost comes from.

The confusion point: **document embeddings are one-time, but query embeddings are ongoing.** The current system hides this because OpenAI's per-token API is essentially free at hobby traffic (~$0.04/month). Self-hosted on BEI swaps "per-token fee" for "GPU hosting fee."

### Monthly ongoing — inference endpoint hosting

| Endpoint | Why it has to be always-on | Cost (min-instance ≥ 1) | Cost (aggressive scale-to-zero) |
|---|---|---|---|
| Reranker | Every request calls it | $50-100 | $10-25 (cold starts on first query of idle period) |
| Embedding (off-the-shelf or fine-tuned) | Every request embeds the query | $30-60 | $8-20 (cold starts) |
| Classifier | Runs offline during backfill only — can be batch-only | $20-40 / $0 batch-only | $0 (spin up for backfill runs only) |
| HyDE LLM (Model APIs, pay-per-request) | Pay-per-request, no hosting | $1-5 | same (no cold-start issue) |

Note that fine-tuned variants **replace** the off-the-shelf ones in this table — you're not paying for both simultaneously, you're swapping one deployment for another at the same hosting rate.

**Two cost profiles depending on your scale-to-zero aggressiveness:**

| Config | Monthly | Tradeoff |
|---|---|---|
| Min-instance ≥ 1 everywhere (no cold starts) | **~$100-200 incremental** | User-facing latency is consistent; first query of the day is fast |
| Aggressive scale-to-zero on reranker + embedding | **~$20-50 incremental** | First query after any idle period (10+ min) hits 10-30s cold-start latency |

At true hobby traffic (maybe a dozen queries/day, long idle gaps), **aggressive scale-to-zero is probably the right call**. The cold-start hits mostly your own dogfooding sessions and you can tolerate it. If you ever demo the app publicly, switch to min-instance ≥ 1 for the demo window.

### Plus: existing API spend (retained)

| Provider | Why retained | Cost |
|---|---|---|
| Cohere | Cross-provider rerank fallback | <$5 |
| Anthropic / OpenAI / Google | Answer LLMs + cross-provider LLM fallback | ~$10-30 |

### One-shot costs

| Item | Cost | When |
|---|---|---|
| Reranker fine-tuning | $20-50 | Phase 2a |
| Embedding fine-tuning | $15-30 | Phase 2b |
| Classifier fine-tuning + seed augmentation LLM calls | $10-25 | Phase 1c |
| Document embedding backfills (per variant × 3-4 variants) | $5-15 total | Each embedding variant ships |
| **Total one-shot** | **~$50-120** | Over the whole plan |

### Realistic year-1 bill

| Profile | Year-1 total |
|---|---|
| Min-instance ≥ 1 throughout | **~$1,400-2,900** ($110-230/mo × 12 + ~$80 one-shot) |
| Aggressive scale-to-zero | **~$400-900** ($30-70/mo × 12 + ~$80 one-shot) |
| Minimum-viable path, scale-to-zero | **~$250-550** (just the reranker + classifier; skip embedding swap) |

### When NOT to adopt Baseten embeddings

**Moving off OpenAI embeddings is only worth it if we're going to fine-tune on Phish data.** If fine-tuning is off the table (Phase 2b skipped), stay on OpenAI:

- Current OpenAI query-embedding cost: **~$0.04/month** at hobby traffic
- Baseten EmbeddingGemma hosting: **~$30-60/mo** (or $8-20 with aggressive scale-to-zero)

You'd be paying 200-1500× more for marginally better generic-English retrieval. The real reason to switch is to own a model we can retrain on Phish triplets. Without that, the cost doesn't pencil.

**Same logic for the reranker:** Cohere's per-request pricing is cheap at hobby traffic. The case for bge-reranker-v2-m3 on BEI is *fine-tuning the reranker*, not cost reduction.

This is why the plan orders off-the-shelf deployment (Phase 1) right before fine-tuning (Phase 2) — off-the-shelf deployment is prerequisite, not a standalone goal.

### Honest framing for a hobby project

**Current spend: ~$5-15/month.** Full-plan spend with min-instance ≥ 1: ~$110-230/month — 10-40× more. Aggressive scale-to-zero: ~$30-70/month — 3-5× more.

Worth it only if:
- The learning goal justifies it — fine-tuning production embedding / reranker models is genuinely valuable AI-engineering skill to build
- You're willing to budget a real monthly line item for this

If that's a problem, the **minimum-viable path** below cuts spend to **~$20-45/month with aggressive scale-to-zero**.

## Minimum-viable path

If time or budget is tight, the three highest-leverage steps:

1. **Phase 0** (eval harness + thin variant framework) — non-negotiable; everything depends on it
2. **Phase 1c** (classifier on BEI) — closes the 89% coverage gap, transformative for vibe queries, cheap to run
3. **Phase 2a** (fine-tuned Phish reranker) — THE moat; the single biggest quality differentiator

Skip: off-the-shelf embedding swap (Phase 1b), off-the-shelf reranker swap *as an A/B goal* (Phase 1a) — just deploy the off-the-shelf reranker long enough to fine-tune it, then replace with the fine-tuned version. Skip HyDE and Chains entirely.

Ongoing cost on the minimum path: ~$70-130/mo. Timeline: ~6 weeks full-time equivalent.

## Risks and unknowns

### Quality risks

1. **Fine-tuned models might be worse than off-the-shelf.** Synthetic training data can bake in biases that hurt generalization. Mitigation: variant framework keeps both alive; promotion requires eval-set win + shadow-log agreement.
2. **The eval set is load-bearing but thin.** 30 gold queries can't cover every failure mode. Shadow mode closes most of this gap by providing real-traffic signal, but the gold set still anchors the "did it regress?" question.
3. **Catastrophic forgetting during fine-tuning.** A Phish-specialized embedding might lose its grip on generic music queries. Eval set needs both categories.
4. **Classifier quality ceiling from seed data.** Seeding fine-tuning with 5,043 Claude Haiku labels imports whatever biases Haiku has. Mitigation: manual spot-check of 100 labels; LLM-augmented labels should be confidence-weighted, not assumed correct.

### Cost risks

5. **Cold-start latency on scale-to-zero.** If BEI's cold start is >5s, user-facing latency will spike on the first query after idle periods. Need to benchmark before committing to scale-to-zero for user-facing components (embedding, reranker).
6. **Baseten pricing changes.** These estimates are based on public pricing as of 2026. Worth a concrete cost check during Phase 0 planning.
7. **Quota on Baseten free tier vs paid.** Hobby traffic might fit free tier for some components but not others. Needs confirmation.

### Operational risks

8. **Variant framework complexity.** Adding a new abstraction layer has a cost in system understanding. Mitigated by thorough doc + keeping the framework minimal until justified.
9. **Training-data leakage.** Fine-tuning triplets generated from the same catalog used at retrieval time risks overfitting. Mitigation: hold out a slice of the catalog during training.
10. **Dependency sprawl.** We currently depend on OpenAI, Anthropic, Google, Cohere. Adding Baseten is one more provider. Manageable but worth naming.

### Strategic risk

11. **The moat might not matter.** Users might not care about Phish-specific retrieval quality if the current system is "good enough." Worth monitoring: how often do users complain about wrong answers vs praise correct ones? If current quality isn't a complaint source, the ROI on this plan drops.

## Sequencing — the real answer

The question you asked: *how should we sequence this with the variant framework?*

The right order is **neither "framework first" nor "Baseten first" — it's interleaved, with a thin framework prerequisite**:

```
Week 1-2:   Foundation
            • Eval harness + gold set (30 queries)
            • Thin variant framework (registry + routing + response metadata)
            • NOT shadow mode yet

Week 3-4:   First real variant (exercises the framework)
            • Deploy EmbeddingGemma-300M on BEI
            • Backfill parallel table
            • Register as shadow variant
            • ADD shadow-mode dispatch to framework now (justified by real data)

Week 5-6:   Reranker
            • Deploy bge-reranker-v2-m3 on BEI (off-the-shelf)
            • Cohere vs BGE shadow A/B
            • Promote if parity or better

Week 7-8:   Classifier — the coverage gap killer
            • Fine-tune DeBERTa on Claude-seeded + augmented data
            • Deploy on BEI
            • Backfill all 46,747 performances
            • Update query_understanding.py to trust full catalog

Week 9-10:  Fine-tuned reranker — THE MOAT
            • Synthesize 5-10k Phish-domain triplets
            • Fine-tune BGE on Baseten Truss
            • Shadow A/B vs off-the-shelf BGE
            • Promote; this is the big quality win

Week 11-12: Fine-tuned embedding + HyDE
            • Contrastive fine-tune EmbeddingGemma on same triplets
            • HyDE via Baseten Model APIs, feature-flagged

Week 13+:   Optional Chains restructure (only if operational signal justifies)
```

Hobby cadence: **4-6 months** at ~10hrs/week.

**Why this order:**
- Phase 0 is absolute prerequisite (no eval → no confidence)
- Embedding *before* reranker because embedding is lower-risk (smaller quality variance) and exercises the variant-framework's data plane (the hardest part) first
- Classifier after both because its output lives in DB columns independent of the retrieval path — non-blocking
- Fine-tuning (the moat) happens only after off-the-shelf deployment proves the plumbing
- HyDE is last because it compounds on quality improvements in earlier phases; running HyDE with a bad embedding model is wasted compute

**Why shadow mode is built in Week 3-4, not Week 1-2:**
- The framework without shadow mode is ~60% of the code, but shadow mode requires a second variant to be useful
- Building it before any second variant exists is premature; nothing exercises it
- Building it when EmbeddingGemma is ready to become the second variant is natural — it's justified by the immediate use case

## Execution checklist (for future Sprint planning)

**Sprint 6: Foundation**
- [ ] Build eval harness stub at `backend/phishjams/eval/` with runner, gold-set loader, metrics (NDCG@10, MRR, recall@10, citation accuracy, hallucination rate)
- [ ] Curate 30 gold queries spanning specific-date, vibe, comparison, listing, and unknowable types
- [ ] Grade gold queries manually for citation accuracy + relevant-doc sets
- [ ] Alembic migration: rename `document_embeddings` → `document_embeddings_openai_3s`, create `embedding_variants` + `component_variants` tables
- [ ] Refactor `hybrid.py::_embed_query` + dense SQL to take a variant parameter
- [ ] Add `variants` block to `/ask` response metadata
- [ ] Verify eval harness runs against current production config

**Sprint 7: First variant + shadow mode**
- [ ] Deploy EmbeddingGemma-300M on BEI via Truss
- [ ] Write backfill CLI: `phishjams generate embeddings --variant gemma_300m`
- [ ] Implement shadow-mode dispatch in variant framework
- [ ] Implement structured JSONL shadow logger
- [ ] Run EmbeddingGemma at 10% shadow for 7 days
- [ ] Write daily shadow-agreement report job

**Sprint 8: Reranker**
- [ ] Deploy bge-reranker-v2-m3 on BEI (FP8)
- [ ] Route `reranker.py` through variant framework
- [ ] Shadow A/B Cohere vs BGE
- [ ] Eval-set decision + promotion

**Sprint 9: Classifier**
- [ ] Generate augmented training data (Claude-labeled + LLM-augmented)
- [ ] Fine-tune DeBERTa via Truss
- [ ] Deploy on BEI
- [ ] Backfill all performances
- [ ] Update `query_understanding.py` to trust full catalog
- [ ] Eval: vibe queries pre/post coverage expansion

**Sprint 10: Phish-domain reranker (the moat)**
- [ ] Synthesize 5-10k Phish-domain triplets
- [ ] Hold-out validation split
- [ ] Fine-tune bge-reranker-v2-m3 on Baseten Truss
- [ ] Shadow vs off-the-shelf BGE
- [ ] Eval-set decision + promotion
- [ ] Document lessons learned for Sprint 11's embedding fine-tune

**Sprint 11: Phish-domain embedding + HyDE**
- [ ] Contrastive fine-tune EmbeddingGemma
- [ ] Backfill fine-tuned variant
- [ ] Shadow A/B
- [ ] HyDE path using Baseten Model APIs
- [ ] Feature-flag + shadow first
- [ ] Ship if recall@10 delta justifies

**Sprint 12+: optional — Chains restructure; continued eval curation; new variants as models ship**

## Open questions

1. **Which Gemini-level LLM for HyDE?** Llama 3.3 70B is strong and Baseten-hosted; Qwen 3 is smaller and might suffice. Benchmark both during Phase 3.
2. **Matryoshka dim for EmbeddingGemma:** 768 (native), 512 (lighter), or 1536 (zero-migration-compatible with current HNSW)? Lean 1536 for zero-migration, but measure if 768 loses meaningful quality.
3. **Should the classifier variant also surface confidence scores** so low-confidence labels can be flagged for human review during backfill? Probably yes — cheap to emit, valuable later.
4. **Open-weights vs fine-tune-only partnership:** Baseten supports both. Are there cases where we'd prefer to run on a provider like Together or Replicate instead? The main Baseten lock-in is the deployment pipeline (Truss); the models themselves are portable. Tolerable lock-in.

## Summary

The plan is: **build eval and variant infrastructure just thick enough to deploy, then deploy off-the-shelf Baseten models, then fine-tune the reranker and embedding on Phish-domain data.** Fine-tuning is the moat. Everything else is prerequisite.

5 phases, 11-13 weeks fulltime-equivalent. Cost shape depends hard on scale-to-zero aggressiveness: **$30-70/mo with aggressive scale-to-zero**, **$110-230/mo with min-instance ≥ 1**, plus ~$50-120 one-shot. Minimum-viable path drops to ~6 weeks and ~$20-45/mo scale-to-zero. Quality payoff: a RAG system that's structurally better than any generic-LLM wrapper on Phish-specific queries, with measurable evidence from eval + shadow logs.
