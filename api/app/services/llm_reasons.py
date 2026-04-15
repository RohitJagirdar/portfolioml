from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

from app.config import settings
from app.models.schemas import ExplanationMode, Listing, LlmMeta, ReasonEvidence

logger = logging.getLogger(__name__)

_SAFE_TICKER_RE = re.compile(r"[^A-Za-z0-9.\-]")


def _sanitize_ticker(ticker: str) -> str:
    return _SAFE_TICKER_RE.sub("", ticker)


def build_template_story(
    ticker: str,
    listing: Listing,
    features: dict,
    score: float,
    action: str,
) -> str:
    """Build a rule-based narrative story for a recommendation. No API key required."""
    momentum_21d: float = features.get("momentum_21d", 0.0)
    vol_21d: float = features.get("vol_21d", 0.0)
    sharpe: float = features.get("sharpe_63d", 0.0)
    rsi: float = features.get("rsi_14", 50.0)
    momentum_63d: float = features.get("momentum_63d", 0.0)

    direction = "upward" if momentum_21d > 0 else "downward"
    vol_desc = (
        "elevated" if vol_21d > 0.02 else "moderate" if vol_21d > 0.01 else "low"
    )

    rsi_desc = ""
    if rsi > 70:
        rsi_desc = f" RSI of {rsi:.0f} suggests the stock may be overbought near-term."
    elif rsi < 30:
        rsi_desc = f" RSI of {rsi:.0f} suggests the stock may be oversold near-term."
    else:
        rsi_desc = f" RSI at {rsi:.0f} is within neutral territory."

    mom63_desc = ""
    if abs(momentum_63d) > 0.01:
        mom63_dir = "positive" if momentum_63d > 0 else "negative"
        mom63_desc = f" The 63-day trend is also {mom63_dir} ({momentum_63d:+.1%})."

    return (
        f"{_sanitize_ticker(ticker)} ({listing.exchange_display_name}, "
        f"{listing.trading_currency}) "
        f"shows {direction} momentum over the past 21 days "
        f"({momentum_21d:+.1%}), with {vol_desc} recent volatility ({vol_21d:.1%} daily).{mom63_desc}"
        f" 63-day risk-adjusted score (Sharpe proxy): {sharpe:.2f}.{rsi_desc}"
        f" Composite model score: {score:.3f}."
        f" Model recommendation: {action.upper()}."
        f" This is a model-generated explanation, not financial advice."
    )


def _build_system_prompt() -> str:
    return (
        "You are a financial data summarization assistant. "
        "Your role is to summarize quantitative model outputs into plain language. "
        "IMPORTANT DISCLAIMERS:\n"
        "- You must NOT provide investment advice.\n"
        "- You must NOT change, round, or re-interpret the model score or action.\n"
        "- You must include a disclaimer that this is model-generated output.\n"
        "- Return ONLY valid JSON with keys: headline (str), bullets (list[str]), "
        "risks (list[str]), citations (list[{title, url}]).\n"
        "- Do not wrap in markdown code fences."
    )


def _build_user_prompt(ticker: str, listing: Listing, features: dict, score: float, action: str) -> str:
    safe_ticker = _sanitize_ticker(ticker)
    facts = {
        "ticker": safe_ticker,
        "exchange": listing.exchange_display_name,
        "currency": listing.trading_currency,
        "country": listing.country_code,
        "action": action,
        "composite_score": round(score, 4),
        "features": {
            "momentum_21d": features.get("momentum_21d", 0),
            "momentum_63d": features.get("momentum_63d", 0),
            "vol_21d": features.get("vol_21d", 0),
            "sharpe_63d": features.get("sharpe_63d", 0),
            "rsi_14": features.get("rsi_14", 50),
        },
    }
    return (
        f"Summarize this stock model output. Return JSON only.\n\n"
        f"Facts: {json.dumps(facts, indent=2)}\n\n"
        f"Required JSON structure: "
        f'{{\"headline\": \"...\", \"bullets\": [\"...\"], '
        f'\"risks\": [\"...\"], \"citations\": []}}'
    )


def _call_openai(system: str, user: str) -> tuple[str, float]:
    import httpx

    api_key = settings.OPENAI_API_KEY
    model = settings.LLM_MODEL or "gpt-4o-mini"
    base_url = settings.LLM_BASE_URL or "https://api.openai.com/v1"

    start = time.monotonic()
    resp = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": settings.LLM_MAX_TOKENS,
        },
        timeout=settings.LLM_TIMEOUT_SECS,
    )
    resp.raise_for_status()
    latency = (time.monotonic() - start) * 1000
    content = resp.json()["choices"][0]["message"]["content"]
    return content, latency


def _call_anthropic(system: str, user: str) -> tuple[str, float]:
    import httpx

    api_key = settings.ANTHROPIC_API_KEY
    model = settings.LLM_MODEL or "claude-3-haiku-20240307"

    start = time.monotonic()
    resp = httpx.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "max_tokens": settings.LLM_MAX_TOKENS,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        },
        timeout=settings.LLM_TIMEOUT_SECS,
    )
    resp.raise_for_status()
    latency = (time.monotonic() - start) * 1000
    content = resp.json()["content"][0]["text"]
    return content, latency


def _call_google(system: str, user: str) -> tuple[str, float]:
    import httpx

    api_key = settings.GOOGLE_API_KEY
    model = settings.LLM_MODEL or "gemini-1.5-flash"

    start = time.monotonic()
    resp = httpx.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        params={"key": api_key},
        headers={"Content-Type": "application/json"},
        json={
            "contents": [
                {"role": "user", "parts": [{"text": f"{system}\n\n{user}"}]}
            ],
            "generationConfig": {"maxOutputTokens": settings.LLM_MAX_TOKENS},
        },
        timeout=settings.LLM_TIMEOUT_SECS,
    )
    resp.raise_for_status()
    latency = (time.monotonic() - start) * 1000
    content = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    return content, latency


def build_llm_story(
    ticker: str,
    listing: Listing,
    features: dict,
    score: float,
    action: str,
) -> tuple[str, LlmMeta, list[ReasonEvidence]]:
    """
    Attempt to build an LLM-generated story. Falls back to template on any error.
    Returns (story, llm_meta, evidence_list).
    """
    system = _build_system_prompt()
    user = _build_user_prompt(ticker, listing, features, score, action)

    provider = settings.LLM_PROVIDER
    raw_content = ""
    latency_ms: float | None = None
    fallback_reason: str | None = None

    try:
        if provider == "openai":
            raw_content, latency_ms = _call_openai(system, user)
        elif provider == "anthropic":
            raw_content, latency_ms = _call_anthropic(system, user)
        elif provider == "google":
            raw_content, latency_ms = _call_google(system, user)
        else:
            raise ValueError(f"Unknown LLM provider: {provider}")

        parsed: dict[str, Any] = json.loads(raw_content)
        headline = parsed.get("headline", "")
        bullets = parsed.get("bullets", [])
        risks = parsed.get("risks", [])
        citations = parsed.get("citations", [])

        story_parts = [headline] if headline else []
        if bullets:
            story_parts.extend(f"• {b}" for b in bullets)
        if risks:
            story_parts.append("Risks: " + "; ".join(risks))
        story_parts.append("This is a model-generated explanation, not financial advice.")
        story = " ".join(story_parts)

        evidence: list[ReasonEvidence] = []
        for c in citations:
            if isinstance(c, dict) and c.get("url"):
                evidence.append(
                    ReasonEvidence(
                        title=c.get("title", "Reference"),
                        url=c["url"],
                        published_at=c.get("published_at"),
                    )
                )

        meta = LlmMeta(
            provider=provider,
            model=settings.LLM_MODEL or "unknown",
            rag_used=False,
            fallback_reason=None,
            llm_latency_ms=latency_ms,
        )
        logger.info("LLM story built for %s in %.0f ms", ticker, latency_ms or 0)
        return story, meta, evidence

    except Exception as exc:
        fallback_reason = str(exc)
        logger.warning("LLM story failed for %s (%s), falling back to template: %s", ticker, provider, exc)
        story = build_template_story(ticker, listing, features, score, action)
        meta = LlmMeta(
            provider=provider,
            model=settings.LLM_MODEL or "unknown",
            rag_used=False,
            fallback_reason=fallback_reason,
            llm_latency_ms=latency_ms,
        )
        return story, meta, []


def build_story(
    ticker: str,
    listing: Listing,
    features: dict,
    score: float,
    action: str,
    use_llm: bool = False,
) -> tuple[str, ExplanationMode, LlmMeta | None, list[ReasonEvidence]]:
    """
    Top-level story builder. Returns (story, mode, llm_meta, evidence).
    """
    if use_llm and settings.LLM_ENABLED:
        story, meta, evidence = build_llm_story(ticker, listing, features, score, action)
        return story, "llm_rag", meta, evidence
    else:
        story = build_template_story(ticker, listing, features, score, action)
        return story, "template", None, []
