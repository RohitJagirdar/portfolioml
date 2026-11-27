import numpy as np
import pandas as pd
import pytest

from app import forecast, recommend, signals


def _series(daily_return: float, noise: float = 0.01, days: int = 300) -> pd.Series:
    rng = np.random.default_rng(0)
    returns = daily_return + rng.normal(0, noise, days)
    dates = pd.bdate_range("2024-01-01", periods=days)
    return pd.Series(100 * np.exp(np.cumsum(returns)), index=dates)


def test_rising_stock_scores_higher_than_falling_stock():
    up = signals.compute_features(_series(+0.003))
    down = signals.compute_features(_series(-0.003))
    assert up["momentum_3m"] > 0 > down["momentum_3m"]
    assert signals.score(up, "balanced") > signals.score(down, "balanced")


@pytest.mark.parametrize("profile", list(signals.WEIGHTS))
def test_score_stays_in_range(profile):
    wild = signals.compute_features(_series(0.05, noise=0.2))
    assert -1 <= signals.score(wild, profile) <= 1


def test_conservative_penalises_volatility_more():
    calm = {"sharpe_3m": 1.0, "momentum_1m": 0.02, "momentum_3m": 0.05, "volatility": 0.15}
    jumpy = {**calm, "volatility": 0.45}  # identical except for volatility
    penalty = {p: signals.score(calm, p) - signals.score(jumpy, p) for p in signals.WEIGHTS}
    assert penalty["conservative"] > penalty["balanced"] > penalty["aggressive"] > 0


def test_forecast_band_is_ordered_and_widens():
    ranges = forecast.price_ranges(_series(0.0005))
    for r in ranges.values():
        assert r.low < r.median < r.high
    assert ranges["1y"].high - ranges["1y"].low > ranges["1m"].high - ranges["1m"].low


def test_holding_action_thresholds():
    actions = [recommend.holding_action(s) for s in (0.5, 0.0, -0.2, -0.5)]
    assert actions == ["add", "hold", "trim", "sell"]


def test_picks_only_positive_scores_best_first():
    scores = {"A": 0.4, "B": 0.1, "C": -0.2, "D": 0.6}
    assert recommend.pick_new_stocks(scores, {"A", "B", "C"}, 5) == ["A", "B"]


def test_allocate_uses_whole_shares_within_budget():
    shares = recommend.allocate(["A", "B"], {"A": 300.0, "B": 7000.0}, budget=10_000)
    assert shares == {"A": 16, "B": 0}
