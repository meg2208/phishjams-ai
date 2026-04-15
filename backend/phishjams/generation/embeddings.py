"""Embedding generation using OpenAI text-embedding-3-small."""

import logging
import uuid

import httpx
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from phishjams.config import settings
from phishjams.models.document_embeddings import DocumentEmbedding
from phishjams.models.retrieval_documents import RetrievalDocument

logger = logging.getLogger(__name__)

BATCH_SIZE = 1000  # Larger batches now that billing is active
MODEL = "text-embedding-3-small"


async def _call_openai_embeddings(client: httpx.AsyncClient, texts: list[str]) -> list[list[float]]:
    """Call OpenAI embeddings API for a batch of texts with retry."""
    import asyncio

    for attempt in range(5):
        response = await client.post(
            "https://api.openai.com/v1/embeddings",
            headers={
                "Authorization": f"Bearer {settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": MODEL,
                "input": texts,
            },
        )
        if response.status_code == 429:
            wait = min(2 ** (attempt + 1), 60)
            logger.warning("Rate limited, waiting %ds (attempt %d)", wait, attempt + 1)
            await asyncio.sleep(wait)
            continue
        response.raise_for_status()
        data = response.json()
        sorted_data = sorted(data["data"], key=lambda x: x["index"])
        return [item["embedding"] for item in sorted_data]

    msg = "Max retries exceeded for OpenAI embeddings"
    raise RuntimeError(msg)


async def _embed_and_store(db: AsyncSession, docs: list) -> int:
    """Batch-embed `docs` (each with .id, .title, .body) and persist rows.

    Caller is responsible for ensuring no DocumentEmbedding row already exists
    for these document_ids (the unique constraint will reject duplicates).
    """
    if not docs:
        return 0

    total = len(docs)
    count = 0
    async with httpx.AsyncClient(timeout=120.0) as client:
        for batch_start in range(0, total, BATCH_SIZE):
            batch = docs[batch_start : batch_start + BATCH_SIZE]
            texts = [f"{doc.title}\n{doc.body}" for doc in batch]

            try:
                embeddings = await _call_openai_embeddings(client, texts)
            except Exception:
                logger.exception(
                    "Failed to embed batch %d-%d", batch_start, batch_start + len(batch)
                )
                raise

            for doc, embedding in zip(batch, embeddings, strict=True):
                db.add(
                    DocumentEmbedding(
                        document_id=doc.id,
                        embedding=embedding,
                        model_name=MODEL,
                        model_version="2024-01",
                    )
                )
                count += 1

            await db.commit()
            logger.info(
                "Embeddings: %d/%d done (batch %d-%d)",
                count,
                total,
                batch_start,
                batch_start + len(batch),
            )
    return count


async def generate_embeddings(db: AsyncSession) -> int:
    """Generate embeddings for all retrieval documents that don't have one yet."""
    result = await db.execute(
        select(RetrievalDocument.id, RetrievalDocument.title, RetrievalDocument.body)
        .outerjoin(
            DocumentEmbedding,
            RetrievalDocument.id == DocumentEmbedding.document_id,
        )
        .where(DocumentEmbedding.id.is_(None))
        .order_by(RetrievalDocument.id)
    )
    docs = list(result.all())
    if not docs:
        logger.info("All documents already have embeddings")
        return 0
    logger.info("Generating embeddings for %d documents", len(docs))
    count = await _embed_and_store(db, docs)
    logger.info("Embedding generation complete: %d embeddings created", count)
    return count


async def regenerate_embeddings_for(db: AsyncSession, document_ids: list[uuid.UUID]) -> int:
    """Re-embed specific documents.

    Used after a downstream process mutates document bodies (e.g., the
    Tweezerfest backfill appends ranking-signal phrases to show summaries) and
    needs the dense index to reflect the new content. Atomic from the caller's
    view: deletes existing rows, re-fetches the (now-mutated) body, embeds.
    """
    if not document_ids:
        return 0
    await db.execute(
        delete(DocumentEmbedding).where(DocumentEmbedding.document_id.in_(document_ids))
    )
    result = await db.execute(
        select(RetrievalDocument.id, RetrievalDocument.title, RetrievalDocument.body)
        .where(RetrievalDocument.id.in_(document_ids))
        .order_by(RetrievalDocument.id)
    )
    docs = list(result.all())
    logger.info("Re-embedding %d documents", len(docs))
    return await _embed_and_store(db, docs)
