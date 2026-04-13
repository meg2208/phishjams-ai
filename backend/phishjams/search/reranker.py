"""Cohere reranking for search results."""

import logging

import httpx

from phishjams.config import settings

logger = logging.getLogger(__name__)


async def rerank_results(
    query: str,
    results: list[dict],
    top_n: int = 10,
) -> list[dict]:
    """Rerank search results using Cohere rerank API.

    Takes the RRF-fused results and rescores them with a cross-encoder
    for better relevance. Falls back to original order on failure.
    """
    if not results or not settings.cohere_api_key:
        return results[:top_n]

    documents = [r.get("body", r.get("snippet", "")) for r in results]

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.cohere.com/v2/rerank",
                headers={
                    "Authorization": f"Bearer {settings.cohere_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.cohere_model,
                    "query": query,
                    "documents": documents,
                    "top_n": top_n,
                },
            )
            if response.status_code != 200:
                logger.warning(
                    "Cohere rerank failed: %d %s",
                    response.status_code,
                    response.text[:200],
                )
                return results[:top_n]

            data = response.json()
            reranked = []
            for item in data["results"]:
                idx = item["index"]
                result = results[idx].copy()
                result["rerank_score"] = item["relevance_score"]
                reranked.append(result)

            logger.info(
                "Reranked %d results (top score: %.3f)",
                len(reranked),
                reranked[0]["rerank_score"] if reranked else 0,
            )
            return reranked

    except Exception:
        logger.exception("Cohere rerank error — falling back to original order")
        return results[:top_n]
