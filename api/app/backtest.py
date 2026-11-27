"""Would the score have made money? A walk-forward backtest against the NIFTY 50.

    python -m app.backtest                      # 8 years, 10 picks, balanced
    python -m app.backtest --years 10 --picks 5 --risk aggressive --json results.json

The strategy, repeated every month (21 trading days):
  1. Using only prices up to today, score every NIFTY 100 stock with the app's own
     code (signals.score) and choose the top N with a positive score.
  2. Trade at the NEXT day's close, so we never act on a price we couldn't have seen.
     Hold the picks in equal weights. Slots with no positive-scoring stock stay in cash.
  3. Pay trading costs on everything bought or sold. Book realised gains and pay
     short-term capital-gains tax each financial year (April-March).

The benchmark buys NIFTYBEES (a NIFTY 50 ETF) on the same first day, holds it, and sells
at the end, paying the same trading costs and long-term capital-gains tax.

Read the caveats printed at the end: this is a test of the idea, not proof of an edge.
"""

import argparse
import json
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from app import market_data, recommend, signals
from app.universe import NIFTY_100

BENCHMARK = "NIFTYBEES.NS"
REBALANCE_EVERY = signals.MONTH  # trading days

# Indian delivery-trade costs as a fraction of the amount traded. Check current rates.
STT = 0.001  # Securities Transaction Tax, 0.1% on both buy and sell
STAMP_DUTY = 0.00015  # 0.015%, buy side only
EXCHANGE_AND_GST = 0.00005  # exchange + SEBI fees + GST on them, roughly
SHORT_TERM_TAX = 0.20  # STCG on listed shares held under 12 months (from July 2024)
LONG_TERM_TAX = 0.125  # LTCG on listed shares held over 12 months (from July 2024)


@dataclass
class Rules:
    """Everything that varies between simulation runs."""

    buy_cost: float = 0.0
    sell_cost: float = 0.0
    tax_rate: float = 0.0


def costs_for(brokerage: float) -> tuple[float, float]:
    buy = STT + STAMP_DUTY + EXCHANGE_AND_GST + brokerage
    sell = STT + EXCHANGE_AND_GST + brokerage
    return buy, sell


# ── 1. Decide what to hold at each rebalance ────────────────────────────────


def choose_picks(prices: pd.DataFrame, day: int, count: int, risk_profile: str) -> list[str]:
    """Top `count` stocks by score, using only rows 0..day of `prices`."""
    history = prices.iloc[: day + 1]
    scores = {}
    for symbol in history.columns:
        closes = history[symbol].dropna()
        if len(closes) >= signals.MIN_HISTORY_DAYS:
            scores[symbol] = signals.score(signals.compute_features(closes), risk_profile)
    return recommend.pick_new_stocks(scores, set(scores), count)


def plan_trades(prices: pd.DataFrame, count: int, risk_profile: str) -> dict[int, list[str]]:
    """{day to trade on: symbols to hold}. Decided on `day`, traded on `day + 1`."""
    first = signals.MIN_HISTORY_DAYS
    return {
        day + 1: choose_picks(prices, day, count, risk_profile)
        for day in range(first, len(prices) - 1, REBALANCE_EVERY)
    }


# ── 2. Simulate a portfolio that follows the plan ───────────────────────────


@dataclass
class Position:
    value: float  # current market value
    basis: float  # what we paid for it, for capital-gains tax


def simulate(prices: pd.DataFrame, plan: dict[int, list[str]], slots: int, rules: Rules):
    """Daily portfolio value, starting at 1.0 on the first trade day.

    Each pick gets 1/slots of the portfolio; unused slots stay in cash (earning nothing).
    """
    daily_growth = (prices / prices.shift(1)).fillna(1.0)
    first_day = min(plan)
    cash, positions = 1.0, {}
    gains_this_year, losses_carried = 0.0, 0.0
    values = []

    def sell(symbol: str, amount: float) -> None:
        nonlocal cash, gains_this_year
        pos = positions[symbol]
        fraction = amount / pos.value
        gains_this_year += fraction * (pos.value - pos.basis)
        pos.value -= amount
        pos.basis -= fraction * pos.basis
        cash += amount * (1 - rules.sell_cost)
        if pos.value < 1e-12:
            del positions[symbol]

    def pay_tax() -> None:
        nonlocal cash, gains_this_year, losses_carried
        taxable = gains_this_year - losses_carried
        if taxable > 0:
            cash -= taxable * rules.tax_rate
            losses_carried = 0.0
        else:
            losses_carried = -taxable  # losses can be set off against future gains
        gains_this_year = 0.0

    for day in range(first_day, len(prices)):
        date = prices.index[day]

        # Overnight: every position moves with its stock's price.
        for symbol, pos in positions.items():
            pos.value *= daily_growth.iloc[day][symbol]

        # A new financial year started (1 April): settle last year's tax.
        if day > first_day and date.month == 4 and prices.index[day - 1].month == 3:
            pay_tax()

        # Rebalance: sell what's no longer wanted, trim, then buy up to target.
        if day in plan:
            total = cash + sum(p.value for p in positions.values())
            target = {symbol: total / slots for symbol in plan[day]}
            for symbol in list(positions):
                excess = positions[symbol].value - target.get(symbol, 0.0)
                if excess > 0:
                    sell(symbol, excess)
            for symbol, want in target.items():
                have = positions[symbol].value if symbol in positions else 0.0
                spend = min(want - have, cash / (1 + rules.buy_cost))
                if spend > 0:
                    pos = positions.setdefault(symbol, Position(0.0, 0.0))
                    pos.value += spend
                    pos.basis += spend
                    cash -= spend * (1 + rules.buy_cost)

        values.append(cash + sum(p.value for p in positions.values()))

    # The end: sell everything and settle the tax, so results are what you'd actually keep.
    for symbol in list(positions):
        sell(symbol, positions[symbol].value)
    pay_tax()
    values[-1] = cash

    return pd.Series(values, index=prices.index[first_day:])


# ── 3. Summarise ────────────────────────────────────────────────────────────


@dataclass
class Summary:
    name: str
    cagr: float  # compound annual growth rate
    volatility: float  # annualised
    sharpe: float  # annual return / volatility, risk-free rate taken as 0
    max_drawdown: float  # worst peak-to-trough fall
    final_value: float  # what ₹1,00,000 became


def summarise(name: str, values: pd.Series) -> Summary:
    years = (values.index[-1] - values.index[0]).days / 365.25
    daily = values.pct_change().dropna()
    volatility = float(daily.std() * np.sqrt(signals.TRADING_DAYS_PER_YEAR))
    annual_return = float(daily.mean() * signals.TRADING_DAYS_PER_YEAR)
    return Summary(
        name=name,
        cagr=float((values.iloc[-1] / values.iloc[0]) ** (1 / years) - 1),
        volatility=volatility,
        sharpe=annual_return / volatility if volatility > 0 else 0.0,
        max_drawdown=float((values / values.cummax() - 1).min()),
        final_value=float(100_000 * values.iloc[-1] / values.iloc[0]),
    )


# ── Putting it together ──────────────────────────────────────────────────────


def run(years: int, picks: int, risk_profile: str, brokerage: float = 0.0) -> dict:
    symbols = sorted({market_data.to_symbol(t) for t in NIFTY_100})
    closes = market_data.load_closes(symbols + [BENCHMARK], years=years)
    if BENCHMARK not in closes:
        raise SystemExit(f"No price data for the benchmark {BENCHMARK}.")

    # One table, one column per stock. Forward-fill covers days a stock didn't trade;
    # stocks that listed later stay empty (NaN) until their first price.
    prices = pd.DataFrame(closes).sort_index().ffill()
    stocks = prices.drop(columns=[BENCHMARK])

    plan = plan_trades(stocks, picks, risk_profile)
    buy, sell = costs_for(brokerage)
    with_costs = Rules(buy_cost=buy, sell_cost=sell)
    after_tax = Rules(buy_cost=buy, sell_cost=sell, tax_rate=SHORT_TERM_TAX)
    etf_plan = {min(plan): [BENCHMARK]}
    etf_rules = Rules(buy_cost=buy, sell_cost=sell, tax_rate=LONG_TERM_TAX)

    results = [
        summarise("Strategy, before costs", simulate(stocks, plan, picks, Rules())),
        summarise("Strategy, after costs", simulate(stocks, plan, picks, with_costs)),
        summarise("Strategy, after costs + tax", simulate(stocks, plan, picks, after_tax)),
        summarise("NIFTY 50 ETF, after costs + tax", simulate(prices, etf_plan, 1, etf_rules)),
    ]  # fmt: skip

    turnover = _average_turnover(plan)
    first, last = prices.index[min(plan)], prices.index[-1]
    return {
        "period": f"{first.date()} to {last.date()}",
        "settings": {"years": years, "picks": picks, "risk_profile": risk_profile},
        "stocks_with_data": len(stocks.columns),
        "rebalances": len(plan),
        "average_monthly_turnover": turnover,
        "results": [asdict(r) for r in results],
    }


def _average_turnover(plan: dict[int, list[str]]) -> float:
    """Average share of picks replaced at each rebalance (0 = no change, 1 = all new)."""
    days = sorted(plan)
    changes = []
    for before, after in zip(days, days[1:], strict=False):
        old, new = set(plan[before]), set(plan[after])
        if new:
            changes.append(len(new - old) / len(new))
    return float(np.mean(changes)) if changes else 0.0


CAVEATS = """\
Caveats:
- Survivorship bias: the universe is TODAY's NIFTY 100. Stocks that crashed out of the
  index in past years are missing, which flatters any strategy that picks from this list.
- Prices are Yahoo Finance adjusted closes (dividends included) and may have errors.
- Tax is simplified: all strategy gains are taxed as short-term; the yearly LTCG
  exemption, surcharge and cess are ignored. Rates and costs are as of 2025.
- One backtest is one sample. Try several --years, --picks and --risk values before
  trusting a result, and remember the weights in signals.py were chosen by hand."""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--years", type=int, default=8)
    parser.add_argument("--picks", type=int, default=10)
    parser.add_argument("--risk", default="balanced", choices=list(signals.WEIGHTS))
    parser.add_argument("--brokerage", type=float, default=0.0, help="per side, e.g. 0.0003")
    parser.add_argument("--json", help="also save the report to this file")
    args = parser.parse_args()

    report = run(args.years, args.picks, args.risk, args.brokerage)

    print(f"\nBacktest {report['period']}: top {args.picks}, {args.risk}, monthly rebalance")
    print(
        f"{report['stocks_with_data']} stocks with data, {report['rebalances']} rebalances, "
        f"{report['average_monthly_turnover']:.0%} of picks replaced each month on average\n"
    )
    print(f"{'':34} {'CAGR':>7} {'Vol':>7} {'Sharpe':>7} {'Max DD':>8} {'₹1L becomes':>13}")
    for r in report["results"]:
        print(
            f"{r['name']:34} {r['cagr']:>7.1%} {r['volatility']:>7.1%} {r['sharpe']:>7.2f} "
            f"{r['max_drawdown']:>8.1%} {r['final_value']:>13,.0f}"
        )
    print("\n" + CAVEATS)

    if args.json:
        with open(args.json, "w") as f:
            json.dump(report, f, indent=2)
        print(f"\nSaved to {args.json}")


if __name__ == "__main__":
    main()
