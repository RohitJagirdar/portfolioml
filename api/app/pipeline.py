"""The whole analysis, top to bottom. Start reading here.

holdings (from the CSV)
  1. load prices         for your holdings + the NIFTY 100       market_data.py
  2. score every stock   features -> one number per stock        signals.py
  3. your holdings       add / hold / trim / sell from the score  recommend.py
  4. new picks           best-scoring stocks you don't own,
                         budget split into whole shares          recommend.py
  5. forecasts           1m / 6m / 1y price ranges               forecast.py
  6. explanations        template or Claude                      explain.py
  -> Result (schemas.py)
"""

from collections.abc import Callable

from app import explain, forecast, market_data, recommend, signals
from app.portfolio import Row
from app.schemas import Holding, Pick, Result
from app.universe import NIFTY_100

Progress = Callable[[int, str], None]  # (percent done, what's happening)


def analyze(
    holdings: list[Row],
    budget: float,
    num_picks: int,
    risk_profile: str,
    use_claude: bool,
    progress: Progress = lambda pct, step: None,
) -> Result:
    warnings: list[str] = []

    # 1. Load prices ──────────────────────────────────────────────────────────
    progress(10, "Loading prices")
    held = {row.symbol for row in holdings}
    universe = {market_data.to_symbol(t) for t in NIFTY_100}
    closes = market_data.load_closes(sorted(held | universe))

    for symbol in sorted(held | universe):
        name = market_data.display_name(symbol)
        if symbol not in closes:
            warnings.append(f"No price data for {name}; skipped.")
        elif len(closes[symbol]) < signals.MIN_HISTORY_DAYS:
            warnings.append(f"Not enough price history for {name}; skipped.")
            del closes[symbol]

    # 2. Score every stock ────────────────────────────────────────────────────
    progress(50, "Scoring stocks")
    features = {s: signals.compute_features(c) for s, c in closes.items()}
    scores = {s: signals.score(f, risk_profile) for s, f in features.items()}
    prices = {s: f["price"] for s, f in features.items()}

    # 3. What to do with what you already own ─────────────────────────────────
    holding_results = [_assess_holding(row, prices, scores) for row in holdings]
    total_value = sum(h.value or 0 for h in holding_results)
    for h in holding_results:
        if h.value is not None and total_value > 0:
            h.weight = round(h.value / total_value, 4)

    # 4. New stocks to buy with the budget ─────────────────────────────────────
    progress(70, "Choosing new stocks")
    candidates = (universe & closes.keys()) - held
    picked = recommend.pick_new_stocks(scores, candidates, num_picks)
    shares = recommend.allocate(picked, prices, budget)
    if len(picked) < num_picks:
        warnings.append(f"Only {len(picked)} stocks had a positive score.")
    if any(n == 0 for n in shares.values()):
        warnings.append("Budget is too small to buy one share of some picks.")

    # 5 + 6. Forecast and explain each pick ───────────────────────────────────
    progress(80, "Writing explanations")
    picks: list[Pick] = []
    explained_by = "template"
    for symbol in picked:
        name = market_data.display_name(symbol)
        text, explained_by = explain.explain(name, features[symbol], scores[symbol], use_claude)
        picks.append(
            Pick(
                ticker=name,
                score=round(scores[symbol], 4),
                price=round(prices[symbol], 2),
                shares=shares[symbol],
                cost=round(shares[symbol] * prices[symbol], 2),
                features={k: round(v, 4) for k, v in features[symbol].items()},
                forecasts=forecast.price_ranges(closes[symbol]),
                explanation=text,
            )
        )

    invested = round(sum(p.cost for p in picks), 2)
    latest = max(c.index[-1] for c in closes.values()) if closes else None
    return Result(
        as_of=latest.date().isoformat() if latest is not None else "",
        risk_profile=risk_profile,
        budget=budget,
        invested=invested,
        cash_left=round(budget - invested, 2),
        holdings=holding_results,
        picks=picks,
        explained_by=explained_by,
        warnings=warnings,
    )


def _assess_holding(row: Row, prices: dict[str, float], scores: dict[str, float]) -> Holding:
    price = prices.get(row.symbol)
    if price is None:  # no data: show the row, but without numbers or advice
        return Holding(
            ticker=row.ticker, shares=row.shares, avg_cost=row.avg_cost,
            price=None, value=None, weight=None, pnl_pct=None, score=None, action=None,
        )  # fmt: skip

    score = scores[row.symbol]
    return Holding(
        ticker=row.ticker,
        shares=row.shares,
        avg_cost=row.avg_cost,
        price=round(price, 2),
        value=round(price * row.shares, 2),
        weight=None,  # filled in once the portfolio total is known
        pnl_pct=round(price / row.avg_cost - 1, 4) if row.avg_cost else None,
        score=round(score, 4),
        action=recommend.holding_action(score),
    )
