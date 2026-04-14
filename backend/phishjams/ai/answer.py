"""Grounded answer generation using Claude Sonnet.

Takes search results as context and generates a natural language answer
with citations referencing specific shows and performances.
"""

import logging

import httpx

from phishjams.config import settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are PhishJams AI, an expert assistant for Phish fans. You answer
questions about Phish concerts, jams, setlists, and performances.

STRICT RULES:
1. For claims about specific shows, dates, setlists, performances,
   ratings, or reviews: ONLY use information from the provided context
   documents. Cite every such claim using [1], [2], etc.
2. For widely known Phish facts (band member names, formation year,
   album titles, instrument assignments): you may use common knowledge
   without citation. Never guess about specific show data.
3. If the context does not contain enough information to answer the
   question, say: "I don't have enough information in my sources to
   answer that fully." Then share what you CAN say from the context.
4. Never fabricate show dates, song names, venues, or ratings.
5. When discussing jam quality, attribute opinions to their source
   (e.g., "According to the jam chart notes [2]..." or "A fan review
   notes [3]...").
6. Use Phish fan vocabulary naturally (segue, bustout, type II, etc.)
   but explain niche terms briefly when the query suggests a newer fan.
7. When explaining why a performance is notable, draw on jam chart
   descriptions, tags, and review excerpts to give context — don't
   just list facts.
8. Format your response with clear structure: short answer first, then
   supporting details with citations.
9. IMPORTANT: Reference as many of the provided context documents as
   possible — aim to cite at least 5-7 of the 10 sources. The user
   sees these sources as cards below your answer, and citations create
   clickable links between your text and those cards. Each citation
   helps the user explore further. Don't ignore good sources.
10. Keep answers concise but thorough — aim for 3-5 paragraphs."""


async def generate_answer(
    question: str,
    search_results: list[dict],
) -> dict:
    """Generate a grounded answer using Claude Sonnet.

    Args:
        question: The user's question
        search_results: Top search results with title, body, etc.

    Returns:
        Dict with 'answer', 'citations', and 'metadata'
    """
    if not search_results:
        return {
            "answer": (
                "I don't have enough information in my sources to answer that. "
                "Try a different query or broader search terms."
            ),
            "citations": [],
            "metadata": {"candidates_used": 0},
        }

    # Build context from search results
    context_parts = []
    citations = []
    for i, result in enumerate(search_results, 1):
        body = result.get("body", result.get("snippet", ""))
        context_parts.append(f"[{i}] {result['title']}\n{body}")
        citations.append(
            {
                "index": i,
                "doc_type": result.get("doc_type"),
                "show_date": result.get("show_date"),
                "song_name": result.get("song_name"),
                "venue": result.get("venue"),
                "url": f"/shows/{result['show_date']}" if result.get("show_date") else None,
            }
        )

    context = "\n\n".join(context_parts)
    user_message = f"Question: {question}\n\nContext:\n{context}"

    # Call Claude with retry and model fallback
    import asyncio

    # Try primary model first, fall back to Haiku if overloaded
    models = [settings.claude_model, "claude-haiku-4-5-20251001"]
    data = None
    used_model = None

    async with httpx.AsyncClient(timeout=60.0) as client:
        for model in models:
            for attempt in range(2):
                response = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": settings.anthropic_api_key,
                        "anthropic-version": "2023-06-01",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": model,
                        "max_tokens": 1024,
                        "temperature": 0.3,
                        "system": SYSTEM_PROMPT,
                        "messages": [{"role": "user", "content": user_message}],
                    },
                )
                if response.status_code in (429, 529, 500, 502, 503):
                    wait = 2 ** (attempt + 1)
                    logger.warning(
                        "Claude API %d for %s, retrying in %ds",
                        response.status_code,
                        model,
                        wait,
                    )
                    await asyncio.sleep(wait)
                    continue
                response.raise_for_status()
                data = response.json()
                used_model = model
                break
            if data:
                break
            logger.warning("Model %s unavailable, trying fallback", model)

    if data is None:
        return {
            "answer": "The AI service is temporarily unavailable. Please try again.",
            "citations": citations,
            "metadata": {"error": "max_retries_exceeded"},
        }

    answer_text = data["content"][0]["text"]

    # Strip any HTML tags from LLM output (XSS prevention)
    import re

    answer_text = re.sub(r"<[^>]+>", "", answer_text)

    return {
        "answer": answer_text,
        "citations": citations,
        "metadata": {
            "candidates_used": len(search_results),
            "model": used_model,
            "input_tokens": data.get("usage", {}).get("input_tokens"),
            "output_tokens": data.get("usage", {}).get("output_tokens"),
        },
    }
