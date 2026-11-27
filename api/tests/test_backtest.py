import numpy as np
import pandas as pd
import pytest

from app import backtest
from app.backtest import Rules, choose_picks, simulate


def _prices(**columns) -> pd.DataFrame:
    days = len(next(iter(columns.values())))
    return pd.DataFrame(columns, index=pd.bdate_range("2024-01-01", periods=days))


DOUBLES = list(np.linspace(100, 200, 50))  # a stock that goes from 100 to 200


def test_no_costs_tracks_the_price():
    values = simulate(_prices(A=DOUBLES), {0: ["A"]}, slots=1, rules=Rules())
    assert values.iloc[0] == pytest.approx(1.0)
    assert values.iloc[-1] == pytest.approx(2.0)


def test_costs_are_charged_on_buy_and_sell():
    rules = Rules(buy_cost=0.01, sell_cost=0.02)
    values = simulate(_prices(A=DOUBLES), {0: ["A"]}, slots=1, rules=rules)
    assert values.iloc[-1] == pytest.approx(2.0 / 1.01 * 0.98)


def test_tax_is_charged_on_the_gain_only():
    rules = Rules(tax_rate=0.2)
    values = simulate(_prices(A=DOUBLES), {0: ["A"]}, slots=1, rules=rules)
    assert values.iloc[-1] == pytest.approx(2.0 - 0.2 * 1.0)


def test_losses_are_not_taxed():
    falls = DOUBLES[::-1]
    values = simulate(_prices(A=falls), {0: ["A"]}, slots=1, rules=Rules(tax_rate=0.2))
    assert values.iloc[-1] == pytest.approx(0.5)


def test_empty_slots_stay_in_cash():
    values = simulate(_prices(A=DOUBLES), {0: ["A"]}, slots=2, rules=Rules())
    assert values.iloc[-1] == pytest.approx(0.5 + 0.5 * 2.0)


def test_rebalance_switches_holdings():
    flat = [100.0] * 50
    prices = _prices(A=DOUBLES, B=flat)
    values = simulate(prices, {0: ["B"], 25: ["A"]}, slots=1, rules=Rules())
    assert values.iloc[-1] == pytest.approx(DOUBLES[-1] / DOUBLES[25])


def test_picks_never_use_future_prices():
    rng = np.random.default_rng(1)
    walk = lambda: 100 * np.exp(np.cumsum(rng.normal(0, 0.02, 200)))  # noqa: E731
    prices = _prices(A=walk(), B=walk(), C=walk())
    day = 120
    future_changed = prices.copy()
    future_changed.iloc[day + 1 :] *= [10, 0.1, 1]  # wildly different future
    assert choose_picks(prices, day, 2, "balanced") == choose_picks(
        future_changed, day, 2, "balanced"
    )


def test_full_run_in_demo_mode():
    report = backtest.run(years=3, picks=5, risk_profile="balanced")
    names = [r["name"] for r in report["results"]]
    assert names[-1].startswith("NIFTY 50")
    before, after_costs, after_tax = (r["final_value"] for r in report["results"][:3])
    assert before >= after_costs >= after_tax
