from __future__ import annotations

import logging
import math
from typing import Any

import numpy as np

from app.models.schemas import Action, Listing, Recommendation

logger = logging.getLogger(__name__)

_WEIGHT_PROFILES: dict[str, dict[str, float]] = {
    "conservative": {
        "sharpe_63d": 0.5,
        "momentum_21d": 0.1,
        "momentum_63d": 0.2,
        "vol_penalty": 0.2,
    },
    "balanced": {
        "sharpe_63d": 0.4,
        "momentum_21d": 0.2,
        "momentum_63d": 0.2,
        "vol_penalty": 0.2,
    },
    "aggressive": {
        "sharpe_63d": 0.2,
        "momentum_21d": 0.3,
        "momentum_63d": 0.3,
        "vol_penalty": 0.2,
    },
}


def score_ticker(features: dict, risk_profile: str) -> float:
    """Compute a risk-adjusted composite score in [-1, 1]."""
    weights = _WEIGHT_PROFILES.get(risk_profile, _WEIGHT_PROFILES["balanced"])

    sharpe = float(np.clip(features.get("sharpe_63d", 0.0), -3, 3)) / 3
    mom21 = float(np.clip(features.get("momentum_21d", 0.0), -0.5, 0.5)) / 0.5
    mom63 = float(np.clip(features.get("momentum_63d", 0.0), -0.5, 0.5)) / 0.5
    vol_penalty = -float(np.clip(features.get("vol_21d", 0.02), 0, 0.1)) / 0.1

    return (
        weights["sharpe_63d"] * sharpe
        + weights["momentum_21d"] * mom21
        + weights["momentum_63d"] * mom63
        + weights["vol_penalty"] * vol_penalty
    )


def determine_action(
    ticker: str,
    current_holdings: list[dict],
    suggested_weight: float,
    score: float,
) -> Action:
    """
    Compare the suggested portfolio weight vs the current holding weight
    to determine the appropriate action.
    """
    # Find existing holding for this ticker
    current_weight: float = 0.0
    for h in current_holdings:
        if h.get("ticker", "").upper() == ticker.upper():
            current_weight = float(h.get("current_weight") or 0.0)
            break

    weight_diff = suggested_weight - current_weight

    if current_weight == 0.0:
        # Not currently held
        if score > 0.1:
            return "buy"
        elif score < -0.1:
            return "sell"  # short signal, returned as sell signal
        return "hold"

    # Currently held
    if weight_diff > 0.05:
        return "add"
    elif weight_diff < -0.05:
        if score < -0.2:
            return "sell"
        return "trim"
    return "hold"


def _compute_current_weights(
    holdings: list[dict], prices: dict[str, float]
) -> dict[str, float]:
    """Compute each holding's fraction of total portfolio value."""
    values: dict[str, float] = {}
    for h in holdings:
        ticker = h.get("ticker", "")
        shares = float(h.get("shares", 0))
        price = prices.get(ticker, 0.0)
        values[ticker] = shares * price

    total = sum(values.values())
    if total == 0:
        return {t: 0.0 for t in values}
    return {t: v / total for t, v in values.items()}


def build_recommendations(
    candidate_features: dict[str, dict],
    current_holdings: list[dict],
    current_prices: dict[str, float],
    budget: float,
    num_recommendations: int,
    risk_profile: str,
    new_names_only: bool,
    listings: dict[str, Listing] | None = None,
) -> list[dict]:
    """
    Score all candidates, filter, sort, and return the top-K as recommendation dicts.

    Returns list of dicts (not full Recommendation objects — caller assembles those
    after adding stories/forecasts).
    """
    if listings is None:
        listings = {}

    # Identify current tickers
    current_tickers: set[str] = {h.get("ticker", "").upper() for h in current_holdings}

    # Compute current weights for action determination
    current_weights = _compute_current_weights(current_holdings, current_prices)
    # Enrich holdings with current_weight for action determination
    enriched_holdings = []
    for h in current_holdings:
        enriched = dict(h)
        enriched["current_weight"] = current_weights.get(h.get("ticker", "").upper(), 0.0)
        enriched_holdings.append(enriched)

    # Score all candidates
    scored: list[tuple[str, float]] = []
    for ticker, feats in candidate_features.items():
        if new_names_only and ticker.upper() in current_tickers:
            continue
        s = score_ticker(feats, risk_profile)
        scored.append((ticker, s))

    # Sort descending by score
    scored.sort(key=lambda x: x[1], reverse=True)

    # Take top-K
    top_k = scored[:num_recommendations]

    if not top_k:
        logger.warning("No candidates survived filtering (new_names_only=%s)", new_names_only)
        return []

    # Equal-weight allocation among recommendations
    suggested_weight = 1.0 / len(top_k)

    recs: list[dict] = []
    per_stock_budget = budget / len(top_k)

    for ticker, score in top_k:
        feats = candidate_features[ticker]
        price = current_prices.get(ticker, feats.get("last_price", 0.0))

        if price > 0:
            suggested_shares = per_stock_budget / price
            estimated_cost = suggested_shares * price
        else:
            suggested_shares = 0.0
            estimated_cost = 0.0

        # Feasibility warning
        if estimated_cost < price and price > 0:
            logger.warning(
                "Budget per stock (%.2f) is less than share price (%.2f) for %s. "
                "Fractional share may be needed.",
                per_stock_budget,
                price,
                ticker,
            )

        action = determine_action(ticker, enriched_holdings, suggested_weight, score)

        # Expected return proxy: weighted average of 21d and 63d momentum
        expected_return_proxy = (
            0.4 * feats.get("momentum_21d", 0.0) + 0.6 * feats.get("momentum_63d", 0.0)
        )

        listing = listings.get(ticker)
        if listing is None:
            from app.services.listing_resolver import resolve_listing
            listing = resolve_listing(ticker)

        recs.append(
            {
                "ticker": ticker,
                "action": action,
                "score": round(score, 6),
                "expected_return_proxy": round(expected_return_proxy, 6),
                "suggested_weight": round(suggested_weight, 6),
                "suggested_shares": round(suggested_shares, 4),
                "estimated_cost": round(estimated_cost, 2),
                "listing": listing,
                "features": feats,
                "price": price,
            }
        )

    return recs


def compute_portfolio_actions(
    portfolio_holdings: list[dict],
    current_weights: dict[str, float],
    recommended_tickers: set[str],
    risk_profile: str,
    candidate_features: dict[str, dict],
) -> dict[str, Action]:
    """
    Determine portfolio-level actions for existing holdings not in recommendations.
    """
    actions: dict[str, Action] = {}

    for holding in portfolio_holdings:
        ticker = holding.get("ticker", "").upper()
        feats = candidate_features.get(ticker, {})
        score = score_ticker(feats, risk_profile)
        cw = current_weights.get(ticker, 0.0)

        if ticker in recommended_tickers:
            # Already covered in recommendations
            actions[ticker] = determine_action(ticker, [holding], 1.0 / max(len(recommended_tickers), 1), score)
        else:
            # Not recommended: consider trimming or holding
            if score < -0.3:
                actions[ticker] = "sell"
            elif score < -0.1:
                actions[ticker] = "trim"
            else:
                actions[ticker] = "hold"

    return actions
