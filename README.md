# PortfolioML

Upload your NSE/BSE holdings and get:

- **add / hold / trim / sell** for each stock you own, from a transparent risk-adjusted score
- **new stocks to consider** from the NIFTY 100, sized to your budget in whole shares
- **1-month / 6-month / 1-year price ranges** for each pick
- a short **explanation** of each pick (template text, or written by Claude if enabled)

> **Not investment advice.** This is an educational project. The author is not registered with
> SEBI. Scores come from simple price statistics and can be badly wrong.

## Quickstart

**Docker:**

```bash
cp .env.example .env
```

```bash
docker compose up --build
```

Open http://localhost:5173. Set `DEMO_MODE=true` in `.env` to try it offline with synthetic prices.

**Without Docker** (Python 3.11+, Node 20+), in two terminals:

```bash
cd api && pip install -e ".[dev]" && uvicorn app.main:app --reload
```

```bash
cd web && npm install && npm run dev
```

## CSV format

```csv
ticker,shares,avg_cost
RELIANCE,20,2450
TCS,10,3600
500325.BO,5,2400
```

`ticker` and `shares` are required. Tickers are NSE symbols by default; add `.BO` for BSE.
There's a sample in [`samples/portfolio_example.csv`](samples/portfolio_example.csv), and the
app has a "Use a sample portfolio" button.

## How it works

Start with [`api/app/pipeline.py`](api/app/pipeline.py). It runs the whole analysis top to bottom,
and each step lives in its own small module:

| Step | Module | What it does |
|---|---|---|
| Read CSV | `portfolio.py` | Validates rows, maps `RELIANCE` → `RELIANCE.NS` |
| Prices | `market_data.py` | 2 years of daily closes from Yahoo Finance, cached on disk |
| Score | `signals.py` | 1- and 3-month momentum, volatility and Sharpe → one score in −1..1 |
| Decide | `recommend.py` | Score → action for holdings; top new names → whole shares |
| Forecast | `forecast.py` | Price ranges from a random-walk model fitted to the last year |
| Explain | `explain.py` | Template sentence, or Claude if `LLM_ENABLED=true` |

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the scoring formula and its limits.

## Backtest

Does the score actually beat just buying the index? [`api/app/backtest.py`](api/app/backtest.py)
replays it month by month, using only prices available at the time, with Indian trading costs
and capital-gains tax, against a NIFTY 50 ETF (NIFTYBEES):

```bash
cd api && python -m app.backtest --years 8 --picks 10 --risk balanced
```

It prints CAGR, volatility, Sharpe, max drawdown and what ₹1,00,000 would have become, before
costs, after costs, and after tax. The first run downloads ~8 years of prices for 100 stocks.
Results so far: _not yet run on live data._

## Tests

```bash
cd api && pytest
```

```bash
cd web && npm test
```

Backend tests run in demo mode, with no network.

## Configuration

See [`.env.example`](.env.example). The ones you're likely to change:

| Variable | Default | |
|---|---|---|
| `DEMO_MODE` | `false` | Synthetic prices, no network |
| `PRICE_CACHE_HOURS` | `12` | How long downloaded prices are reused |
| `LLM_ENABLED` | `false` | Use Claude for explanations |
| `ANTHROPIC_API_KEY` | | Required when `LLM_ENABLED=true` |

## Limitations

- **Backtests are optimistic.** The universe is today's NIFTY 100 (survivorship bias), and the
  score's weights were chosen by hand. Treat a good backtest as "not ruled out", not "proven".
- Yahoo Finance data is unofficial and can have gaps or bad adjustments.
- The NIFTY 100 list in `api/app/universe.py` is maintained by hand; refresh it from niftyindices.com.
- Jobs are kept in memory: one server process, lost on restart.

## License

MIT, see [`LICENSE`](LICENSE).
