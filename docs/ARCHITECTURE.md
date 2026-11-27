# Architecture

```
Browser (web/)                         API (api/app/)
─────────────────                      ──────────────────────────────────────────
AnalyzeForm ── POST /api/analyze ───▶  main.py ── parse CSV ── jobs.create()
                                                   │
                                                   └─ background thread: jobs.run(pipeline.analyze)
ProgressBar ◀─ GET /api/jobs/{id} ───  main.py ── jobs.get()      (polled every second)
Results     ◀─ … status "done" ──────  Job.result (schemas.Result)
```

The browser polls because the first run downloads about 100 price histories, which can take
10–60 seconds. Later runs read the parquet cache in `api/data/prices/`.

## The pipeline (`pipeline.py`)

1. **Load prices** for your holdings plus the NIFTY 100 (`market_data.load_closes`). Symbols
   with no data, or less than ~3 months of it, are skipped and listed under "warnings".
2. **Features** for each stock (`signals.compute_features`):
   - `momentum_1m`, `momentum_3m`: price change over 21 and 63 trading days
   - `volatility`: annualised standard deviation of daily log returns over 63 days
   - `sharpe_3m`: annualised mean return ÷ volatility over 63 days (no risk-free rate)
   - `rsi_14`: only used in the explanation text
3. **Score** (`signals.score`): each signal is clipped and scaled to −1..1, then combined
   with weights that depend on the risk profile:

   | | Sharpe | 1-month momentum | 3-month momentum | Volatility (penalty) |
   |---|---|---|---|---|
   | conservative | 0.40 | 0.10 | 0.20 | 0.30 |
   | balanced | 0.35 | 0.20 | 0.25 | 0.20 |
   | aggressive | 0.25 | 0.30 | 0.35 | 0.10 |

4. **Holdings** (`recommend.holding_action`): the action depends only on the score
   (≥ 0.25 add, ≥ −0.10 hold, ≥ −0.30 trim, else sell), so a stock never gets conflicting advice.
5. **New picks** (`recommend.pick_new_stocks`, `allocate`): the highest-scoring NIFTY 100 stocks
   you don't already own, positive scores only. The budget is split equally and rounded down
   to whole shares; the remainder is reported as cash left.
6. **Forecast** (`forecast.price_ranges`): geometric Brownian motion with the mean and
   volatility of the last 252 daily returns. The band is the 5th to 95th percentile.
7. **Explanation** (`explain.explain`): a template sentence, or Claude when enabled. If the
   Claude call fails, the template is used.

## Backtest (`backtest.py`)

A walk-forward simulation that reuses `signals.score` and `recommend.pick_new_stocks`, so it
tests exactly what the app recommends.

1. **Plan** (`plan_trades`): every 21 trading days, score all stocks using prices up to that
   day only, and choose the top N. Trades happen at the *next* day's close, so the strategy
   never uses a price it couldn't have seen. A test checks this by changing future prices and
   confirming the picks don't change.
2. **Simulate** (`simulate`): each pick gets 1/N of the portfolio; unused slots stay in cash.
   Each position tracks its value and cost basis. Selling books a realised gain, and tax is
   settled every 1 April, with losses carried forward. At the end everything is sold and
   taxed, so the final number is what you would actually keep.
3. **Costs**: STT 0.1% each side, stamp duty 0.015% on buys, about 0.005% exchange/SEBI/GST,
   and optional brokerage (`--brokerage`). Strategy gains are taxed at the 20% short-term rate;
   the buy-and-hold ETF benchmark pays 12.5% long-term tax when sold.

## Known weaknesses

- **Momentum is not a proven edge** on its own, and the score's weights were chosen by hand.
  Tuning them until the backtest looks good would just overfit the past.
- **The forecast assumes the next year looks like the last one.** After a strong run, the
  median will look optimistic.
- **Survivorship bias:** the universe is today's NIFTY 100, so a backtest over past years
  would only include companies that later did well enough to join the index.
