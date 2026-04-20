# Variant Framework — A/B Infrastructure for the RAG Pipeline

> **Status:** Design doc, not yet implemented.
> **Owner:** Tech Lead.
> **Related:** `baseten-rag-upgrade.md` (the plan that consumes this framework).
> **Created:** 2026-04-20.

## Context

Every future improvement to the RAG pipeline — new embedding model, new reranker, fine-tuned Phish-domain classifier, HyDE query expansion, different LLM — is a *swap* of one component for another. Without infrastructure to A/B such swaps, every change is a one-way migration: you replace the production component, hope quality improves, and if it doesn't, you migrate back. At 42,291 embeddings this is not a fire-and-forget operation.

The user's explicit constraint from the original conversation: *"I really want to be able to A/B test as much as possible. For example, for the embeddings with EmbeddingGemma on BEI, I don't want to end up deleting the embeddings we have, but I want it to have the ability to use one or the other."*

This doc specifies the framework that makes variant A/B a first-class primitive.

## Design principle

**Every pluggable component in the pipeline becomes a *variant* behind a single abstraction.** One registry. One routing pattern. One shadow-mode dispatch. One response-metadata contract. One eval-harness interface.

Components that plug into this framework:

| Component | Current | Future variants (examples) |
|---|---|---|
| Embedding model | OpenAI `text-embedding-3-small` (1536d) | EmbeddingGemma 300M (768d), Qwen3-Embedding-8B (variable dims), fine-tuned Phish embedding |
| Reranker | Cohere `rerank-v3.5` | BAAI `bge-reranker-v2-m3`, fine-tuned Phish reranker |
| Answer LLM | GPT-5.4-mini / Claude / Gemini (already routable) | Llama 3.3 on Baseten, DeepSeek, any OpenAI-compat endpoint |
| HyDE query expansion | off | on (any LLM), multiple-query mode |
| Type I/II classifier | Claude Haiku (offline backfill, 11% coverage) | Fine-tuned DeBERTa / Qwen encoder (full coverage) |
| RRF weights | `dense_weight=0.6, sparse_weight=0.4` | `rrf_50_50`, `rrf_70_30`, per-query-type weights |

All of these need the same infrastructure. Build it once.

## Scope

**In scope:**
- Data-plane (schema) for storing multiple embedding variants side-by-side
- Control-plane (env vars + per-request overrides) for routing to the active variant
- Response metadata that always names the variants that served the request
- Shadow-mode dispatch so a sampled fraction of production traffic also runs through candidate variants — logged, not returned
- Eval-harness interface so the matrix of variants can be swept against a gold query set

**Out of scope (separate design docs if/when needed):**
- The specific variants themselves — see `baseten-rag-upgrade.md`
- Auto-tuning (bandit algorithms, Thompson sampling) across variants
- User-visible "choose your model" UX — already shipped for the answer LLM, not generalized here
- Public `GET /api/variants` endpoint — deferred until the allowlist count justifies

## Data plane

### Embedding storage: table-per-variant

The existing `document_embeddings` table has `unique=True` on `document_id` and a hard-coded `Vector(1536)` column. Both forbid multi-variant storage.

Two shapes were considered:

| Shape | Pro | Con |
|---|---|---|
| **A. Multi-row per doc** — drop unique constraint, keep single table, filter by `model_name` | One table, simpler migration | pgvector HNSW indexes are dim-specific; can't mix 1536d and 768d in one column; filtered-HNSW is a known pain point |
| **B. Table-per-variant** — `document_embeddings_<variant_key>` per model | Each HNSW is dim-clean, easy to drop a failed experiment, no NULL sparsity | DDL per experiment, slight routing complexity |

**Decision: Shape B.** The moment Gemma (768d) or Qwen3 (4096d) enters the picture, Shape A forces sparse NULL columns per dim. Shape B keeps each index honest.

### Schema

```sql
-- Registry: the source of truth for what variants exist.
CREATE TABLE embedding_variants (
  variant_key    TEXT PRIMARY KEY,            -- 'openai_3s', 'gemma_300m', 'qwen3_1536'
  provider       TEXT NOT NULL,               -- 'openai', 'baseten'
  model_name     TEXT NOT NULL,               -- 'text-embedding-3-small', 'google/embeddinggemma-300m'
  model_version  TEXT NOT NULL,               -- '2024-01', 'v1', etc.
  dim            INT  NOT NULL,
  table_name     TEXT NOT NULL,               -- 'document_embeddings_openai_3s'
  status         TEXT NOT NULL                -- 'active' | 'shadow' | 'archived'
                 CHECK (status IN ('active','shadow','archived')),
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- One table per embedding variant. Each has its own HNSW on the embedding column.
-- Rename the existing table to establish the first variant with zero re-embedding:
ALTER TABLE document_embeddings RENAME TO document_embeddings_openai_3s;
INSERT INTO embedding_variants (variant_key, provider, model_name, model_version, dim, table_name, status)
VALUES ('openai_3s', 'openai', 'text-embedding-3-small', '2024-01', 1536,
        'document_embeddings_openai_3s', 'active');
```

**Migration for existing data is a single `ALTER RENAME` — no dump, no re-embed.** All 42,291 current embeddings are preserved with correct HNSW index intact.

Adding a new variant:
```sql
CREATE TABLE document_embeddings_gemma_300m (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id   UUID NOT NULL REFERENCES retrieval_documents(id) ON DELETE CASCADE,
  embedding     VECTOR(768) NOT NULL,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (document_id)
);
CREATE INDEX ON document_embeddings_gemma_300m USING hnsw (embedding vector_cosine_ops);

INSERT INTO embedding_variants VALUES ('gemma_300m', 'baseten', 'google/embeddinggemma-300m',
  'v1', 768, 'document_embeddings_gemma_300m', 'shadow', now());
```

Then backfill via the existing `generate_embeddings` CLI, parameterized on variant.

### Non-embedding components

Reranker / LLM / classifier variants don't need a data plane — they're compute-time substitutions. The registry tracks them logically (so the eval harness and response metadata can reference them) but no tables per variant.

Suggested shape:

```sql
CREATE TABLE component_variants (
  variant_key    TEXT PRIMARY KEY,
  component      TEXT NOT NULL                -- 'reranker' | 'answer_llm' | 'hyde' | 'classifier' | 'retrieval_config'
                 CHECK (component IN ('reranker','answer_llm','hyde','classifier','retrieval_config')),
  provider       TEXT,
  model_name     TEXT,
  config_json    JSONB,                       -- for retrieval_config: {"dense_weight": 0.5, "sparse_weight": 0.5, ...}
  status         TEXT NOT NULL
                 CHECK (status IN ('active','shadow','archived')),
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

One unified registry is tempting but embedding variants have a materially different lifecycle (backfill, index, migrate) vs compute-time variants. Keeping them separate is cleaner.

## Control plane

### Active variant per component

New settings in `backend/phishjams/config.py`:

```python
# Active variants (what production users get by default)
active_embedding_variant: str = "openai_3s"
active_reranker_variant:  str = "cohere_v35"
active_hyde_mode:         str = "off"            # "off" | "on"
active_classifier_variant: str = "claude_haiku_current"
active_retrieval_config:  str = "rrf_60_40"

# Shadow variants — logged, not returned to user
shadow_embedding_variants: str = ""              # comma-separated: "gemma_300m,qwen3_1536"
shadow_reranker_variants:  str = ""
shadow_sample_rate: float = 0.1                   # fraction of requests that fire shadow retrievals
shadow_daily_budget_usd: float = 5.0              # hard stop for runaway shadow costs
```

`active_answer_model` already exists (shipped earlier this sprint as `answer_model`). Generalize naming later; don't break it now.

### Per-request override

`/ask` and `/search` accept optional overrides in the request body:

```json
POST /api/ask
{
  "question": "...",
  "model": "claude-opus-4-7",
  "variants": {
    "embedding": "gemma_300m",
    "reranker": "baseten_bge_v2_m3",
    "hyde": "on"
  }
}
```

Variant overrides are **dev/admin-only** — gated by a header (`X-Phishjams-Admin-Token`) or an env-list of allowed client keys. End users don't choose their own variants; the eval harness does, and specific debug sessions do.

### Routing

A registry module exposes a synchronous resolver:

```python
# phishjams/variants.py
from dataclasses import dataclass

@dataclass(frozen=True)
class EmbeddingVariant:
    key: str
    provider: str
    model_name: str
    dim: int
    table_name: str
    endpoint_url: str | None        # populated from settings for Baseten endpoints
    api_key: str | None

def resolve_embedding_variant(
    override: str | None = None,
) -> EmbeddingVariant:
    """Returns the variant to use for this request: override > active > default."""

def get_shadow_variants(component: str) -> list[str]:
    """Returns shadow variants to fire alongside the active one, respecting sample rate."""
```

`hybrid.py::_embed_query` becomes `_embed_query(variant: EmbeddingVariant, text: str)`. The dense-retrieval SQL builder takes `table_name` from the variant. Reranker and LLM clients route the same way.

## Response metadata contract

Every `/ask` response carries a `variants` block naming what actually served the request:

```json
{
  "answer": "...",
  "citations": [...],
  "metadata": {
    "candidates_used": 10,
    "model": "gpt-5.4-mini",
    "variants": {
      "embedding": "openai_3s",
      "reranker": "cohere_v35",
      "answer_llm": "gpt-5.4-mini",
      "hyde": "off"
    },
    "shadow_ran": ["gemma_300m"],
    "input_tokens": 3236,
    "output_tokens": 404
  }
}
```

**Why this matters:**
- Log analysis is self-describing — you can reconstruct what produced any answer months later
- Frontend can render a dev-mode "Answered with: OpenAI embeddings + Cohere rerank + GPT-5.4-mini" badge during active experiments
- The eval harness replays the exact same variant set by reading this block

## Shadow mode

Shadow mode is where this framework earns its keep. The idea: for a sampled fraction of production traffic (default 10%), run candidate variants *in addition to* the active one — and log the results without affecting the user response.

### Architecture

```
              ┌─────────────────────────────┐
  /ask        │    ask() handler            │
  request ──▶ │  ┌──────────────────────┐   │
              │  │ active pipeline      │───┼──▶ user response
              │  │ (embedding, rerank,  │   │
              │  │  LLM, citations)     │   │
              │  └──────────────────────┘   │
              │                             │
              │  if sample_rate hit:        │
              │  ┌──────────────────────┐   │
              │  │ asyncio.create_task( │   │    (fire-and-forget;
              │  │  shadow_run(…))      │───┼──▶  writes structured log)
              │  └──────────────────────┘   │
              └─────────────────────────────┘
```

### Dispatch rules

1. Active pipeline runs normally, returns to user, done.
2. After the response is constructed, `asyncio.create_task` dispatches N shadow jobs — one per `status='shadow'` variant of each component.
3. Shadow jobs never block the user response. If they fail, it's a log line and a counter bump.
4. Sample rate is per-request, not per-user — a coin flip gate before dispatch.
5. Daily shadow-cost budget is tracked; over-budget days disable shadow dispatch with a WARN log.

### Structured shadow log

Each shadow run writes one JSON line to `logs/shadow.jsonl` (or stdout with structured logging):

```json
{
  "ts": "2026-04-20T17:03:22Z",
  "request_id": "req_abc123",
  "component": "embedding",
  "variant_key": "gemma_300m",
  "active_variant_key": "openai_3s",
  "query": "best Tweezer 1997",
  "active_dense_ids": ["doc_id_1", "doc_id_2", ...],
  "shadow_dense_ids": ["doc_id_1", "doc_id_7", ...],
  "jaccard_at_10": 0.7,
  "shadow_latency_ms": 820,
  "active_latency_ms": 790,
  "cost_usd_est": 0.0002
}
```

### Analysis jobs (offline)

A daily batch job (Python script, not live-serving) computes:
- Jaccard agreement @10 between active and each shadow variant, bucketed by query type
- Position delta distributions (how often does a shadow variant rank a doc 5+ positions differently?)
- Disagreement cases for human review — lowest-agreement queries get exported to a human-QA spreadsheet
- Cost totals per variant per day
- Latency p50/p95 per variant

Output: a dashboard or a daily markdown report in `docs/eval/shadow-reports/YYYY-MM-DD.md`.

### Why shadow mode is worth the infrastructure

A static eval set of 30 gold queries is useful but thin. Shadow mode turns **live production traffic into an eval signal** — within a week you have thousands of real queries with agreement metrics against any candidate variant. That's the difference between "Gemma seems to work on my test set" and "Gemma agrees with OpenAI on 87% of top-10 retrievals, with the disagreements concentrated on vibe queries where Gemma actually looks better on manual review."

This is the single most important feature in this framework.

## Eval harness integration

The eval harness at `backend/phishjams/eval/` (stub today, built in Sprint 6) consumes variants via an explicit matrix:

```python
# backend/phishjams/eval/run.py
from phishjams.variants import resolve_all_variants

variants_matrix = {
    "embedding": ["openai_3s", "gemma_300m", "qwen3_1536"],
    "reranker":  ["cohere_v35", "baseten_bge_v2_m3"],
    "hyde":      ["off", "on"],
    "answer_llm": ["gpt-5.4-mini", "claude-haiku-4-5-20251001"],
}

# 3 × 2 × 2 × 2 = 24 combinations, run against the 30-query gold set.
# Output: CSV with NDCG@10, MRR, recall@10, citation accuracy, hallucination
# rate, latency p50/p95, cost per query.
```

Each row is one variant combination against one query. Promote a variant from `shadow` → `active` only when it beats baseline on (a) the gold set **and** (b) production shadow logs.

## Applying the pattern per component

### Embedding (needs data plane)

Full table-per-variant schema above. Routing: `hybrid.py::_embed_query` takes a variant; SQL builder parameterizes on `table_name`.

### Reranker (compute only)

`reranker.py::rerank_results` routes on variant to either Cohere (cloud API), Baseten BEI endpoint, or an identity no-op. Gracefully falls back to identity on failure (already the case).

### Answer LLM (already routable)

`answer.py::_build_request` / `_parse_response` already dispatches on model-ID prefix. The variant framework just adds a registry-backed override path. The existing `ALLOWED_MODELS` allowlist becomes one view on the registry.

### HyDE (feature flag with variants)

`HYDE_MODE=off|on|shadow`. When active or shadow, use the registered HyDE variant (which specifies the LLM, the prompt template, and how many hypothetical queries to generate). Results fuse into the dense-retrieval branch of the RRF step.

### Classifier (offline)

Classifier variants aren't query-path components — they produce tags that live on `performances`. The variant here selects which model produces the labels during backfill. Register variants in `component_variants`, but the variant affects *data*, not per-request routing.

Shadow mode for the classifier = run both the active (e.g., Claude Haiku) and candidate (e.g., fine-tuned DeBERTa) on the same 1000 performances, diff the labels, measure agreement. Can ride on the same shadow-log schema with `component: "classifier"` entries.

### Retrieval config (RRF weights + limits)

Lightest-weight variant: just a JSON blob in `component_variants.config_json`. `hybrid.py` reads weights from the resolved config. Free A/B of dense-vs-sparse balance.

## Cost + storage

- **Storage:** 42k docs × ~6KB per 1536d embedding = ~250MB per variant. Three variants = ~750MB. Trivial on modern Postgres.
- **Backfill cost:** depends on the variant. OpenAI `text-embedding-3-small` re-embed of 42k docs is ~$0.30. Qwen3-Embedding-8B on BEI dedicated deployment is ~$2-5 for the one-shot backfill. EmbeddingGemma is cheaper still.
- **Shadow runtime cost:** at 10% sample rate and current traffic (~1 QPS peak, realistically <100 queries/day), shadowing one variant adds ~$0.05/day in embedding calls. Negligible. The budget cap protects against runaway config.
- **Framework overhead:** ~100ms per request for variant resolution + metadata assembly. Shadow dispatch is async, doesn't block user path.

## Rollout plan

### Prerequisites
- Eval harness stub with at least 20 gold queries graded for citation accuracy + hallucination. Without this, variant promotion is vibes.

### Week 1: Migration + schema
- Alembic migration: rename `document_embeddings` → `document_embeddings_openai_3s`; create `embedding_variants` and `component_variants` tables; seed the first active variant.
- No runtime changes yet. Verify app still works.

### Week 2: Routing
- Refactor `hybrid.py::_embed_query` and the dense-SQL builder to take a `variant` parameter.
- Refactor `reranker.py` similarly.
- Add `resolve_*_variant()` functions in `phishjams/variants.py`.
- Add `variants` block to the `/ask` response metadata.
- **Still one variant per component — just proving the plumbing.**

### Week 3: Shadow mode
- Implement `shadow_dispatch()` using `asyncio.create_task`.
- Structured JSONL log writer.
- Config: `SHADOW_EMBEDDING_VARIANTS`, `SHADOW_SAMPLE_RATE`, daily budget cap.
- Nothing to shadow yet — framework is idle until a second variant lands.

### Week 4: First real variant (embeddings)
- Deploy EmbeddingGemma-300M on BEI.
- Backfill `document_embeddings_gemma_300m`.
- Register as `shadow` variant at 10% sample rate.
- Let it run for 7-10 days.
- Analyze agreement. Decide whether to promote to `active`.

### Week 5+: Reranker, HyDE, etc.
- Each subsequent variant fits the same pattern. Infrastructure is now free.

## Open questions

1. **Do we need per-user variant routing?** Useful for canary rollout ("5% of users get Gemma"). Not in v1 — random sampling is simpler and sufficient until traffic justifies per-user stickiness.
2. **Variant composition.** When embedding is shadow=Gemma and reranker is shadow=BGE, do we shadow both independently, or also the Gemma+BGE combination? v1 answer: shadow each independently; the combination gets surfaced only in the eval harness. Can extend later.
3. **Promotion automation.** Should `status='shadow' → 'active'` require a manual approval step, or auto-promote when agreement + eval thresholds are met? Start manual; automation is premature.
4. **Archive policy.** When do we drop a variant table? After 30 days of `status='archived'` and no reads in the last week — flagged as a Sprint backlog item.

## Summary

- Register, don't hardcode. Every swappable component lives in a registry.
- Keep embedding variants in separate tables so HNSW indexes stay clean across dims.
- Shadow mode is the highest-leverage feature — turns live traffic into eval signal at near-zero cost.
- Response metadata always names the variants that served the request — makes log analysis and eval replay trivial.
- Rolls out in 4 weeks of measured work, with no user-visible changes until the first real variant (EmbeddingGemma) lands in Week 4.
