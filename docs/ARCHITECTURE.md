# Architecture

## Overview

PortfolioML is a monorepo containing a Python ML/API service (`api/`) and a Node.js frontend (`web/`). The frontend calls the API via REST. There is no server-side rendering.

```
Browser (Vite+React)  ──POST multipart──►  FastAPI (Python)
                       ◄──job_id──────────
                       ──GET /jobs/{id}──►  (polls until done)
                       ◄──AnalyzeResult───

FastAPI orchestrates:
  CSV parser → Listing resolver → OHLCV ingestion
  → Feature engineering → GBM forecaster → Ranking
  → Recommendation engine → Story builder → Response assembler
```

## Why Python for ML, Node for frontend

Python has first-class support for time-series libraries, scikit-learn, pandas, and model serialization. Node/Vite provides a better developer experience for the browser UI without forcing ML into JavaScript.

## Job pattern (async)

`POST /api/v1/analyze` returns a `job_id` immediately. The heavy pipeline runs in an asyncio background task. The frontend polls `GET /api/v1/jobs/{job_id}` every 2 seconds until `status` is `"completed"` or `"failed"`. This avoids browser/proxy timeouts for large portfolios.

```
POST /analyze  →  { job_id, status: "pending" }
                       │
                background task starts
                       │
GET /jobs/{id} →  { status: "running",  progress_pct: 40 }
GET /jobs/{id} →  { status: "completed", result: {...} }
```

## Data flow

```
CSV upload
    │
portfolio_parser.py
    │  validates schema, normalizes tickers
    ▼
listing_resolver.py
    │  yfinance metadata → MIC, currency, timezone, region
    │  file cache (data/listing_cache.json, TTL 24h)
    ▼
ml/infer.py::fetch_ohlcv
    │  yfinance download → parquet cache (data/ohlcv_cache/, TTL 1h)
    ▼
ml/features.py::compute_features
    │  rolling Sharpe, momentum (5d/21d/63d/252d), vol, RSI
    ▼
ml/infer.py::compute_gbm_forecasts
    │  GBM analytical quantiles for 1m/6m/1y/5y
    ▼
services/recommendation_engine.py
    │  risk-adjusted composite score → rank → top-K
    │  action mapping vs current holdings + budget constraints
    ▼
services/llm_reasons.py
    │  template story (always) or LLM story (if LLM_ENABLED)
    ▼
services/disclosures.py
    │  global disclaimer + viewer jurisdiction snippet
    ▼
AnalyzeResult JSON
```

## Forecasting model

### Ranking score (rule-based, no training required)

Each candidate ticker receives a composite score:

```
score = 0.4 × sharpe_63d_normalized
      + 0.3 × momentum_21d_normalized   (aggressive: higher weight)
      + 0.2 × momentum_63d_normalized
      - 0.1 × vol_21d_normalized        (conservative: higher penalty)
```

Risk profile adjusts weights. All inputs are clipped and normalized to [-1, 1] before weighting so no single feature dominates.

### Price forecasts (Geometric Brownian Motion)

We model daily log returns as i.i.d. normal: `r_t ~ N(μ, σ²)`, giving the analytical GBM result:

```
S_T = S_0 × exp((μ - σ²/2) × T + σ × √T × Z)
```

where `Z ~ N(0,1)`. Analytical quantiles:

| Quantile | Formula |
|----------|---------|
| Median (50th pct) | `S_0 × exp((μ - σ²/2) × T)` |
| Upper (95th pct)  | `S_0 × exp((μ - σ²/2) × T + 1.645 × σ × √T)` |
| Lower (5th pct)   | `S_0 × exp((μ - σ²/2) × T - 1.645 × σ × √T)` |

`μ` and `σ` are estimated from 2 years of historical daily log returns. `T` is the forecast horizon in trading days.

**Limitations and honest caveats:**

- GBM assumes constant drift and volatility — invalid over multi-year horizons (regime changes, structural breaks).
- 5Y forecasts are labeled "scenario" in the response and UI, not "prediction".
- Historical drift `μ` includes look-ahead if computed on the same data used for features — mitigated by using only adjusted close prices from a rolling 2-year window ending at the analysis date.
- No risk-free rate is subtracted (Sharpe proxy uses total return; label this clearly).
- Survivorship bias: the candidate universe is user-defined; if you cherry-pick past winners, scores are misleading.

## Listing detection

For every ticker the system fetches `yfinance.Ticker(symbol).info` and maps:

```
exchange string → MIC code (via static EXCHANGE_TO_MIC dict)
country         → ISO 3166-1 alpha-2
exchangeTimezoneName → IANA timezone name
currency        → trading_currency (ISO 4217)
```

Confidence levels:
- `high`: exchange, currency, and timezone all present
- `medium`: some fields missing or inferred from suffix
- `low`: OTC tickers, ETFs with thin metadata, or fixture-not-found in DEMO_MODE

CSV overrides (`exchange_mic`, `yahoo_symbol`, `isin`) take priority over auto-detected values.

### Instrument listing vs viewer jurisdiction

These are always **separate fields** and should never be conflated:

| Field | What it represents |
|-------|--------------------|
| `listing.country_code` | Where the security trades |
| `viewer_jurisdiction.country_code` | Where the user is located |

The UI shows a "Listed in X · viewing from Y" banner when both differ.

## Currency handling (v1)

No FX conversion is applied in v1. All `estimated_cost` and `current_value` fields are in the **instrument's trading currency**. The UI notes this explicitly. Budget math assumes the user's budget is in the same currency as the primary holdings. A "mixed venues" banner appears when multiple currencies are detected.

**v2 enhancement**: Add a FX rate lookup (e.g. ECB data or `yfinance.download("EURUSD=X")`) and convert all values to a user-selected display currency.

## LLM reasons (optional)

The LLM layer does **not** change numeric forecasts or scores. It only generates the `story` field. The ML numbers are frozen in the `facts` JSON before the LLM prompt is built.

Prompt injection mitigation: ticker symbols and company names are sanitized (stripped of non-alphanumeric except `.` and `-`) before interpolation into LLM prompts.

When `LLM_ENABLED=false` (default), a deterministic template builds the story from the feature values. The repo runs fully offline without any LLM API.

## Security notes

- File uploads: validated for content-type (`text/csv`) and size (max 1MB) before parsing.
- Rate limiting: **TODO** — add slowapi or nginx rate-limit in front of the API for public deployments.
- No auth in v1. Designed for local/single-user use. Add session auth and API-key proxy via an Express BFF for multi-user deployments.
- Secrets: API keys are read from environment variables, never from uploaded files or query params.

## Caching

| Cache | Location | TTL | Format |
|-------|----------|-----|--------|
| Listing metadata | `data/listing_cache.json` | 24h | JSON dict keyed by ticker |
| OHLCV prices | `data/ohlcv_cache/{ticker}.parquet` | 1h | Parquet (pandas/pyarrow) |

In `DEMO_MODE=true`, caches are read-only from `tests/fixtures/`.

## Evaluation harness

`ml/eval.py` provides a walk-forward backtesting script. It:
1. Loads tickers from `api/config/universe.txt`
2. Splits history into training/test folds
3. Scores each fold using the same `compute_features` + composite scorer
4. Reports MAPE, RMSE, and directional accuracy per horizon
5. Saves results to `docs/eval_results.json`

Run with: `python -m ml.eval`

## Model versioning

`models/registry.json` tracks model versions. The v1 baseline scorer is rule-based (no training), so `trained_at` is `null`. When a supervised model is trained via `ml/train.py`, update the registry with version, trained_at timestamp, and evaluation metrics.

## Known limitations and risks

1. **Survivorship bias**: If the universe is cherry-picked from past winners, all metrics are inflated. Document the universe source clearly.
2. **Look-ahead leakage**: Features must be lagged. The current feature engineering lags by 1 bar (previous day's close); verify this before adding new signals.
3. **Overfitting**: Rule-based scorer is resistant to overfitting, but adding a supervised model on a small universe risks severe overfitting. Always evaluate on a held-out period.
4. **Exchange/MIC mapping**: `yfinance` exchange strings are provider-specific and may change. Surface `detection_confidence` and allow CSV overrides for production-grade accuracy.
5. **Viewer jurisdiction**: Disclosure templates are **not** a substitute for compliance review. Wrong self-reported country yields wrong stub text. The UI makes "Clear" obvious.
6. **5Y forecasts**: GBM at 5Y is dominated by drift uncertainty and unknown regime changes. Always label as "scenario" and show wide confidence bands.
