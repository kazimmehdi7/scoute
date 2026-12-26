"""What we need to know about the configured OpenAI model, from data/llm_models.json."""
from __future__ import annotations

from .engine.tables import load


def sampling(model: str, temperature: float) -> dict:
    """Request settings for a short answer without reasoning. Unlisted models get their own defaults,
    because an unsupported reasoning effort or temperature is an HTTP 400."""
    known = load("llm_models").get(model) or {}
    return {"reasoning_effort": "none", "temperature": temperature} if known.get("can_skip_reasoning") else {}


def estimate_cost(model: str, usage: dict) -> float | None:
    """Dollars for one response's `usage`, or None when we don't have the model's price."""
    price = load("llm_models").get(model)
    if not price:
        return None
    details = usage.get("prompt_tokens_details") or {}
    cached, written = details.get("cached_tokens") or 0, details.get("cache_write_tokens") or 0
    plain = usage.get("prompt_tokens", 0) - cached - written
    return (plain * price["input"] + cached * price["cached_input"] + written * price["cache_write"]
            + usage.get("completion_tokens", 0) * price["output"]) / 1_000_000
