"""A short plain-English explanation for each pick.

    explain(ticker, features, score, use_claude) -> (text, "template" | "claude")

The template version needs nothing. With LLM_ENABLED and an ANTHROPIC_API_KEY, Claude
rewrites the same facts more naturally. If the Claude call fails for any reason we
fall back to the template, so a pick always has an explanation.
"""

import json
import logging

from app.config import settings

log = logging.getLogger(__name__)


def explain(ticker: str, features: dict[str, float], score: float, use_claude: bool):
    if use_claude:
        try:
            return _ask_claude(ticker, features, score), "claude"
        except Exception as exc:  # network, auth, refusal... the template is good enough
            log.warning("Claude explanation failed for %s, using template: %s", ticker, exc)
    return _template(ticker, features, score), "template"


def _template(ticker: str, f: dict[str, float], score: float) -> str:
    trend = "up" if f["momentum_1m"] > 0 else "down"
    if f["rsi_14"] > 70:
        rsi_note = "RSI above 70 suggests it may be overbought short-term."
    elif f["rsi_14"] < 30:
        rsi_note = "RSI below 30 suggests it may be oversold short-term."
    else:
        rsi_note = "RSI is in the neutral range."
    return (
        f"{ticker} is {trend} {abs(f['momentum_1m']):.1%} over the last month and "
        f"{f['momentum_3m']:+.1%} over three months, with {f['volatility']:.0%} annualised "
        f"volatility (3-month Sharpe {f['sharpe_3m']:.2f}). {rsi_note} "
        f"Model score {score:+.2f}."
    )


SYSTEM_PROMPT = (
    "You explain the output of a simple quantitative stock-screening model to a retail "
    "investor in India. Write 2-3 plain sentences using only the numbers given. Do not "
    "add facts, news, or price targets, and do not tell the reader to buy or sell."
)

_client = None


def _ask_claude(ticker: str, features: dict[str, float], score: float) -> str:
    global _client
    import anthropic

    if _client is None:
        _client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY or None)

    facts = {"ticker": ticker, "score": round(score, 3)}
    facts |= {k: round(v, 4) for k, v in features.items()}
    response = _client.messages.create(
        model=settings.LLM_MODEL,
        max_tokens=2000,
        output_config={"effort": "low"},
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": json.dumps(facts)}],
    )
    if response.stop_reason != "end_turn":
        raise RuntimeError(f"stop_reason={response.stop_reason}")
    return "".join(block.text for block in response.content if block.type == "text").strip()
