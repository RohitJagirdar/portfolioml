"""Turn a price history into a few numbers (features), then into one score.

    compute_features(closes) -> {"momentum_1m": 0.04, "momentum_3m": 0.11, "volatility": 0.22, ...}
    score(features, "balanced") -> 0.31      # range -1..1, higher = more attractive

The score is a hand-weighted mix of risk-adjusted return, recent momentum and a
volatility penalty. No training involved, so every number can be explained.
"""

import numpy as np
import pandas as pd

TRADING_DAYS_PER_YEAR = 252
MONTH = 21  # trading days
QUARTER = 63
MIN_HISTORY_DAYS = QUARTER + 1  # need at least this many closes to compute features


def compute_features(closes: pd.Series) -> dict[str, float]:
    price = float(closes.iloc[-1])
    daily_returns = np.log(closes).diff().dropna()
    last_quarter = daily_returns.iloc[-QUARTER:]

    volatility = float(last_quarter.std() * np.sqrt(TRADING_DAYS_PER_YEAR))  # annualised
    annual_return = float(last_quarter.mean() * TRADING_DAYS_PER_YEAR)

    return {
        "price": price,
        "momentum_1m": price / float(closes.iloc[-MONTH - 1]) - 1,
        "momentum_3m": price / float(closes.iloc[-QUARTER - 1]) - 1,
        "volatility": volatility,
        "sharpe_3m": annual_return / volatility if volatility > 0 else 0.0,
        "rsi_14": _rsi(closes, 14),
    }


# How much each signal counts for each risk profile. Each row sums to 1.
WEIGHTS = {
    "conservative": {"sharpe": 0.40, "momentum_1m": 0.10, "momentum_3m": 0.20, "volatility": 0.30},
    "balanced": {"sharpe": 0.35, "momentum_1m": 0.20, "momentum_3m": 0.25, "volatility": 0.20},
    "aggressive": {"sharpe": 0.25, "momentum_1m": 0.30, "momentum_3m": 0.35, "volatility": 0.10},
}


def score(features: dict[str, float], risk_profile: str) -> float:
    # Scale each signal to -1..1 (clipping extremes) so the weights are comparable.
    signals = {
        "sharpe": _scale(features["sharpe_3m"], 3.0),  # Sharpe of ±3 is extreme
        "momentum_1m": _scale(features["momentum_1m"], 0.20),  # ±20% in a month
        "momentum_3m": _scale(features["momentum_3m"], 0.40),  # ±40% in a quarter
        "volatility": -_scale(features["volatility"], 0.60),  # 60% annual vol = max penalty
    }
    weights = WEIGHTS[risk_profile]
    return sum(weights[name] * value for name, value in signals.items())


def _scale(value: float, limit: float) -> float:
    return float(np.clip(value, -limit, limit) / limit)


def _rsi(closes: pd.Series, window: int) -> float:
    """Relative Strength Index: above 70 is often read as overbought, below 30 as oversold."""
    change = closes.diff().iloc[-window:]
    gain = change.clip(lower=0).mean()
    loss = -change.clip(upper=0).mean()
    if loss == 0:
        return 100.0
    return float(100 - 100 / (1 + gain / loss))
