"""Grounded answer generation.

Takes search results as context and generates a natural language answer with
citations referencing specific shows and performances.

Multi-provider: dispatches on the model prefix of ``settings.answer_model``.
- ``gpt-*``    → OpenAI ``/v1/chat/completions``
- ``claude-*`` → Anthropic ``/v1/messages``
- ``gemini-*`` → Google Gemini ``/v1beta/models/{model}:generateContent``

Claude Haiku 4.5 remains as a cross-provider fallback so an outage in any
single provider still yields an answer.
"""

import asyncio
import logging
import re

import httpx

from phishjams.api.timing import phase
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

_FALLBACK_MODEL = "claude-haiku-4-5-20251001"

# Allowlist of user-selectable answer models. Kept small so UI remains simple
# and we don't expose expensive tiers. Must match the frontend ModelSelector.
ALLOWED_MODELS: dict[str, str] = {
    "gpt-5.4-mini": "GPT-5.4 mini",
    "claude-haiku-4-5-20251001": "Claude Haiku 4.5",
    "claude-sonnet-4-20250514": "Claude Sonnet 4",
    "claude-opus-4-7": "Claude Opus 4.7",
    "gemini-2.5-flash": "Gemini 2.5 Flash",
}


def _is_openai(model: str) -> bool:
    return model.startswith("gpt-")


def _is_gemini(model: str) -> bool:
    return model.startswith("gemini-")


def _build_request(model: str, user_message: str) -> tuple[str, dict, dict]:
    """Return (url, headers, payload) for the given model's provider."""
    if _is_openai(model):
        return (
            "https://api.openai.com/v1/chat/completions",
            {
                "Authorization": f"Bearer {settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            {
                "model": model,
                "max_completion_tokens": 4096,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
            },
        )

    if _is_gemini(model):
        # x-goog-api-key header form — keeps the key out of the URL.
        return (
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            {
                "x-goog-api-key": settings.gemini_api_key,
                "Content-Type": "application/json",
            },
            {
                "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                "contents": [{"role": "user", "parts": [{"text": user_message}]}],
                "generationConfig": {"maxOutputTokens": 4096},
            },
        )

    # Anthropic
    payload: dict = {
        "model": model,
        "max_tokens": 4096,
        "system": SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": user_message}],
    }
    # claude-opus-4-7 rejects the temperature parameter.
    if model != "claude-opus-4-7":
        payload["temperature"] = 0.3
    return (
        "https://api.anthropic.com/v1/messages",
        {
            "x-api-key": settings.anthropic_api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        },
        payload,
    )


def _parse_response(model: str, data: dict) -> tuple[str, int | None, int | None]:
    """Return (text, input_tokens, output_tokens) from a provider response."""
    if _is_openai(model):
        text = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        return text, usage.get("prompt_tokens"), usage.get("completion_tokens")

    if _is_gemini(model):
        # Gemini's safety filter can return a candidate with no content.parts —
        # raise a clean error so the cross-provider fallback picks it up instead
        # of crashing on an IndexError.
        candidates = data.get("candidates") or []
        if not candidates:
            raise ValueError(f"Gemini returned no candidates: {data.get('promptFeedback')}")
        parts = candidates[0].get("content", {}).get("parts") or []
        if not parts:
            finish = candidates[0].get("finishReason", "unknown")
            raise ValueError(f"Gemini returned empty content (finishReason={finish})")
        text = parts[0].get("text", "")
        usage = data.get("usageMetadata", {})
        return text, usage.get("promptTokenCount"), usage.get("candidatesTokenCount")

    # Anthropic
    text = data["content"][0]["text"]
    usage = data.get("usage", {})
    return text, usage.get("input_tokens"), usage.get("output_tokens")


async def generate_answer(
    question: str,
    search_results: list[dict],
    model: str | None = None,
) -> dict:
    """Generate a grounded answer using the configured (or overridden) model.

    Args:
        question: The user's question.
        search_results: Top search results with title, body, etc.
        model: Optional override. Must be in ``ALLOWED_MODELS`` if provided;
            validation happens at the API boundary. Falls back to
            ``settings.answer_model`` when ``None``.

    Returns:
        Dict with 'answer', 'citations', and 'metadata'.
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

    # Primary model first, then the cross-provider fallback.
    primary = model or settings.answer_model
    models = [primary]
    if primary != _FALLBACK_MODEL:
        models.append(_FALLBACK_MODEL)

    answer_text: str | None = None
    used_model: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None

    async with httpx.AsyncClient(timeout=60.0) as client:
        for model in models:
            url, headers, payload = _build_request(model, user_message)
            for attempt in range(2):
                with phase(f"answer_call[{model}]"):
                    response = await client.post(url, headers=headers, json=payload)
                if response.status_code in (429, 529, 500, 502, 503):
                    wait = 2 ** (attempt + 1)
                    logger.warning(
                        "Answer API %d for %s, retrying in %ds",
                        response.status_code,
                        model,
                        wait,
                    )
                    await asyncio.sleep(wait)
                    continue
                if response.status_code >= 400:
                    logger.error(
                        "Answer API %d for %s: %s",
                        response.status_code,
                        model,
                        response.text[:500],
                    )
                # Non-retryable failures (4xx, or unparseable success responses
                # like Gemini's safety-filter case) break the attempt loop so
                # the outer model loop falls through to the cross-provider
                # fallback. Without this, exceptions escape both loops and the
                # route returns ai_unavailable without ever trying Haiku.
                try:
                    response.raise_for_status()
                    data = response.json()
                    answer_text, input_tokens, output_tokens = _parse_response(model, data)
                    used_model = model
                    break
                except (httpx.HTTPStatusError, ValueError) as exc:
                    logger.warning("Model %s failed non-retryably: %s", model, exc)
                    break
            if answer_text is not None:
                break
            logger.warning("Model %s unavailable, trying fallback", model)

    if answer_text is None:
        return {
            "answer": "The AI service is temporarily unavailable. Please try again.",
            "citations": citations,
            "metadata": {"error": "max_retries_exceeded"},
        }

    # Strip any HTML tags from LLM output (XSS prevention)
    answer_text = re.sub(r"<[^>]+>", "", answer_text)

    return {
        "answer": answer_text,
        "citations": citations,
        "metadata": {
            "candidates_used": len(search_results),
            "model": used_model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
        },
    }
