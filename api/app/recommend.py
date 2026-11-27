"""Turn scores into decisions.

holding_action(score)                       -> "add" | "hold" | "trim" | "sell"
pick_new_stocks(scores, candidates, count)  -> best-scoring candidates with a positive score
allocate(picks, prices, budget)             -> whole shares per pick, budget split equally
"""

import math

# A holding's action depends only on its score, so the same stock always gets the same advice.
ACTION_THRESHOLDS = [  # (minimum score, action), checked top to bottom
    (0.25, "add"),
    (-0.10, "hold"),
    (-0.30, "trim"),
]


def holding_action(score: float) -> str:
    for minimum, action in ACTION_THRESHOLDS:
        if score >= minimum:
            return action
    return "sell"


def pick_new_stocks(scores: dict[str, float], candidates: set[str], count: int) -> list[str]:
    """The `count` highest-scoring candidates. Stocks with a score <= 0 are never picked,
    so you may get fewer than `count` when the market looks weak."""
    ranked = sorted(candidates, key=lambda s: scores[s], reverse=True)
    return [s for s in ranked if scores[s] > 0][:count]


def allocate(picks: list[str], prices: dict[str, float], budget: float) -> dict[str, int]:
    """Give each pick an equal slice of the budget, rounded down to whole shares."""
    if not picks:
        return {}
    slice_per_stock = budget / len(picks)
    return {s: math.floor(slice_per_stock / prices[s]) for s in picks}
