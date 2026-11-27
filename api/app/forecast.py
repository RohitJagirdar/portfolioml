"""Price ranges for future horizons, from a geometric Brownian motion fitted to the last year.

    price_ranges(closes) -> {"1m": Forecast(low=..., median=..., high=...), "6m": ..., "1y": ...}

This assumes the next year behaves like the last one (same average return and
volatility). That is a strong assumption: treat the band as "what the past implies",
not as a prediction.
"""

import numpy as np
import pandas as pd

from app.schemas import Forecast

HORIZONS = {"1m": 21, "6m": 126, "1y": 252}  # trading days
Z_90 = 1.645  # 90% of a normal distribution lies within ±1.645 standard deviations


def price_ranges(closes: pd.Series) -> dict[str, Forecast]:
    daily_returns = np.log(closes).diff().dropna().iloc[-252:]
    mu = float(daily_returns.mean())
    sigma = float(daily_returns.std())
    price = float(closes.iloc[-1])

    ranges = {}
    for name, days in HORIZONS.items():
        # Log-price after `days` is normal with this mean and spread.
        centre = (mu - sigma**2 / 2) * days
        spread = sigma * np.sqrt(days)
        ranges[name] = Forecast(
            low=round(price * np.exp(centre - Z_90 * spread), 2),
            median=round(price * np.exp(centre), 2),
            high=round(price * np.exp(centre + Z_90 * spread), 2),
        )
    return ranges
