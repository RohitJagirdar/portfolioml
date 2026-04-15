# PortfolioML — Technical Deep Dive

> This document explains the full technical design of the PortfolioML platform — covering the ML pipeline, financial mathematics, backend architecture, and data engineering decisions. It is intended for technical audiences (interviewers, contributors, or anyone wanting to understand *why* things are built the way they are, not just *what* they do).

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Data Ingestion & Validation](#2-data-ingestion--validation)
3. [Instrument Listing Detection](#3-instrument-listing-detection)
4. [OHLCV Data Fetching & Caching](#4-ohlcv-data-fetching--caching)
5. [Feature Engineering](#5-feature-engineering)
6. [GBM Price Forecasting](#6-gbm-price-forecasting)
7. [Risk-Adjusted Scoring & Ranking](#7-risk-adjusted-scoring--ranking)
8. [Action Determination](#8-action-determination)
9. [LLM Story Generation](#9-llm-story-generation)
10. [Async Job Architecture](#10-async-job-architecture)
11. [API Design](#11-api-design)
12. [Disclosure System](#12-disclosure-system)
13. [Testing Strategy](#13-testing-strategy)
14. [Known Limitations & Future Work](#14-known-limitations--future-work)

---

## 1. System Overview

PortfolioML is a portfolio analysis service with two components:

- **Backend** (`api/`): A Python FastAPI service that accepts a portfolio CSV, runs an ML analysis pipeline, and returns structured recommendations with price forecasts.
- **Frontend** (`web/`): A React + TypeScript single-page app that handles file upload, polls for job results, and renders interactive charts and tables.

The overall data flow is:

```
User CSV upload
    │
    ▼
[CSV Validation & Parse]          api/app/services/portfolio_parser.py
    │
    ▼
[Instrument Listing Resolution]   api/app/services/listing_resolver.py
    │  (exchange MIC, currency, timezone, region)
    ▼
[OHLCV Data Fetch + Cache]        api/ml/infer.py → fetch_ohlcv()
    │  (2 years of daily price data per ticker)
    ▼
[Feature Engineering]             api/ml/features.py → compute_features()
    │  (momentum, volatility, Sharpe, RSI, Bollinger, volume)
    ▼
[GBM Price Forecasting]           api/ml/infer.py → compute_gbm_forecasts()
    │  (1M / 6M / 1Y / 5Y quantile forecasts)
    ▼
[Scoring & Ranking]               api/app/services/recommendation_engine.py
    │  (composite score weighted by risk profile)
    ▼
[Story Generation]                api/app/services/llm_reasons.py
    │  (template or LLM-generated narrative)
    ▼
[Disclosure Resolution]           api/app/services/disclosures.py
    │  (jurisdiction-appropriate regulatory disclaimers)
    ▼
AnalyzeResult JSON
```

Everything after CSV upload runs as a **background job** — the HTTP response is immediate (202 Accepted + job_id), and the client polls for completion.

---

## 2. Data Ingestion & Validation

**File:** `api/app/services/portfolio_parser.py`

### What the function does

`parse_portfolio_csv(csv_bytes: bytes) -> list[dict]` accepts raw CSV bytes and returns a validated list of holding dicts. It handles several real-world messiness problems:

### Column aliasing

Different brokerage exports use different column names. The parser handles:

```python
"avg_cost" ← aliases: "cost_basis", "average_cost", "avg_price"
"ticker"   ← required; no alias
"shares"   ← required; no alias
```

This matters because Robinhood exports call it `avg_cost`, while Schwab exports use `cost_basis`. Without aliasing, users would need to manually rename columns before uploading.

### Validation rules

| Rule | Reason |
|---|---|
| `ticker` and `shares` columns must exist | Minimum to compute anything |
| Shares must be a positive number | Zero or negative shares is meaningless; text like "ten" is a user error |
| Ticker is uppercased | `aapl` and `AAPL` are the same security; case normalization prevents duplicate lookups |
| Row count ≤ `MAX_PORTFOLIO_ROWS` (default 50) | Prevents abuse / runaway yfinance calls |

### Why bytes not strings?

File uploads over HTTP arrive as bytes. Decoding to string before validation introduces charset ambiguity. The parser uses `io.StringIO` internally after decoding as UTF-8, but the public interface accepts bytes — matching the raw multipart upload payload exactly.

---

## 3. Instrument Listing Detection

**File:** `api/app/services/listing_resolver.py`

### The problem

A ticker like `VOD` is ambiguous — it could be Vodafone on the NYSE (ADR, USD) or Vodafone on the LSE (`VOD.L`, GBP). The correct exchange, currency, and timezone affect:

- How P&L is calculated (USD vs GBP returns)
- What regulatory disclosures apply
- Which market session hours are relevant

### Resolution strategy

```
resolve_listing(ticker, isin, exchange_mic, yahoo_symbol)
    │
    ├─ 1. Check in-memory cache (+ file cache)
    │     └─ valid? → return cached Listing
    │
    ├─ 2. DEMO_MODE + not in fixture?
    │     └─ return low-confidence placeholder (no network call)
    │
    └─ 3. yfinance .info fetch
          └─ build Listing from info dict → cache → return
```

### The Listing object

```python
class Listing(BaseModel):
    symbol_as_requested: str        # what the user typed ("VOD")
    symbol_canonical: str           # Yahoo Finance symbol ("VOD.L")
    exchange_display_name: str      # "London Stock Exchange"
    mic: str | None                 # Market Identifier Code: "XLON"
    country_code: str | None        # "GB"
    region_bucket: RegionBucket     # "EMEA" | "Americas" | "APAC" | "Global"
    trading_currency: str           # "GBP"
    timezone: str                   # "Europe/London"
    detection_confidence: str       # "high" | "medium" | "low"
    detection_notes: str | None
```

### MIC codes

A **Market Identifier Code (MIC)** is an ISO 10383 standard identifier for exchanges. Examples:
- `XNAS` — NASDAQ
- `XNYS` — New York Stock Exchange
- `XLON` — London Stock Exchange
- `XJPX` — Japan Exchange Group (Tokyo)

MICs are more precise than exchange names (which vary by data source) and are used in financial messaging standards (FIX protocol, Bloomberg).

### Detection confidence

| Confidence | Condition |
|---|---|
| `high` | yfinance returned exchange + currency + timezone, and the security has a recognizable quote type |
| `medium` | Partial metadata (e.g. exchange but no timezone, or OTC-listed) |
| `low` | Lookup failed entirely — placeholder values used |

Low confidence is surfaced visually in the UI with a warning icon so users know to double-check.

### Ticker suffix heuristics

Before any network call, ticker suffixes give free region/timezone hints:

| Suffix | Exchange | Region | Timezone |
|---|---|---|---|
| `.T` | Tokyo (JPX) | APAC | Asia/Tokyo |
| `.L` | London (LSE) | EMEA | Europe/London |
| `.AX` | Australian Securities Exchange | APAC | Australia/Sydney |
| `.HK` | Hong Kong (HKEX) | APAC | Asia/Hong_Kong |
| `.TO` | Toronto (TSX) | Americas | America/Toronto |
| `.DE`, `.F` | Frankfurt (XETRA) | EMEA | Europe/Berlin |

These are used as fallbacks when the yfinance response is incomplete.

### Caching

Listing data changes infrequently (exchange listings rarely change). The cache uses:
- **In-memory dict** (process lifetime) — fastest lookup
- **File cache** (`data/listing_cache.json`) — survives restarts
- **TTL** (default 24 hours) — forces refresh on stale data

In `DEMO_MODE`, the TTL check is skipped entirely — fixture files have old timestamps but are always treated as valid. This prevents test failures caused by "the test fixture was cached in January and now it's April."

---

## 4. OHLCV Data Fetching & Caching

**File:** `api/ml/infer.py` → `fetch_ohlcv()`

### What is OHLCV?

**OHLCV** stands for **Open, High, Low, Close, Volume** — the standard representation of a trading day's price action:

- **Open**: price at market open (9:30 AM ET for US markets)
- **High**: highest traded price during the session
- **Low**: lowest traded price during the session
- **Close**: price at market close (4:00 PM ET) — the most commonly used price for analysis
- **Volume**: total number of shares traded

The `Close` used here is **adjusted close** — this corrects for corporate actions like stock splits and dividend payments. Without adjustment, a 2-for-1 stock split would appear as a 50% price drop in the raw data, corrupting all technical indicators.

### Fetch period

2 years (`period="2y"`) by default. This provides:
- Enough data for 252-day (1 year) rolling calculations
- Exposure to different market regimes (bull/bear phases)
- Sufficient sample size for robust volatility estimation

### Parquet cache

Downloaded data is stored as [Apache Parquet](https://parquet.apache.org/) files in `data/ohlcv_cache/`. Parquet is:
- **Columnar** — reading just the `Close` column doesn't load Open/High/Low/Volume into memory
- **Compressed** — 2 years of daily OHLCV for one ticker is ~100KB parquet vs ~500KB CSV
- **Typed** — timestamps and floats are stored natively, no string parsing on load

Cache TTL defaults to 4 hours. After that, a fresh download is triggered. This means intraday re-analysis uses fresh prices.

### MultiIndex column handling

yfinance sometimes returns a DataFrame with `pd.MultiIndex` columns (e.g. `("Close", "AAPL")`) when downloading multiple tickers at once, or due to internal version differences. The code flattens this:

```python
if isinstance(df.columns, pd.MultiIndex):
    df.columns = df.columns.get_level_values(0)
```

Without this, `df["Close"]` would raise a `KeyError`.

---

## 5. Feature Engineering

**File:** `api/ml/features.py` → `compute_features(ohlcv) -> dict`

Given 2 years of daily OHLCV data for one stock, this function outputs ~11 scalar features that summarize the stock's recent behavior. All computation is on the **most recent bar** (today's data), using rolling windows into the past.

### Log Returns — the foundation

```python
log_ret = np.log(close / close.shift(1)).dropna()
```

**Why log returns instead of simple returns?**

Simple (arithmetic) return: `r_t = (P_t - P_{t-1}) / P_{t-1}`

Log (geometric) return: `r_t = ln(P_t / P_{t-1})`

Key properties of log returns that make them preferable for analysis:

1. **Additivity over time**: The multi-period log return is the sum of single-period log returns:
   `ln(P_T/P_0) = Σ ln(P_t/P_{t-1})`
   This is not true for simple returns.

2. **Symmetry**: A +50% move followed by a -50% move with simple returns leaves you at `1.5 × 0.5 = 0.75` (down 25%). With log returns: `+0.405 + (-0.693) = -0.288` — the arithmetic correctly reflects the loss.

3. **Statistical properties**: Log returns are approximately normally distributed for short horizons. This is the core assumption of GBM (see Section 6) and makes volatility calculations meaningful.

### Momentum

```python
features[name] = float(close.iloc[-1] / close.iloc[-(window + 1)] - 1)
```

**Windows:** 5d (1 week), 21d (1 month), 63d (1 quarter), 252d (1 year)

Momentum measures the **cumulative price return** over a window. Example: if AAPL was at $150 sixty-three trading days ago and is at $180 today, `momentum_63d = 180/150 - 1 = 0.20` (20% gain over the quarter).

**Why does momentum matter?**

The **momentum factor** is one of the most replicated findings in academic finance. Jegadeesh & Titman (1993) showed that stocks with the highest returns over the past 3–12 months tend to continue outperforming over the next 3–12 months. This anomaly persists across markets and asset classes.

The economic explanations include:
- **Underreaction**: investors are slow to incorporate new information; prices drift toward fair value gradually
- **Herding**: institutional investors incrementally build positions, sustaining the trend

The model uses 21d and 63d momentum in scoring — short enough to be current signal, long enough to filter out single-day noise.

### Volatility (Annualized)

```python
features[name] = float(log_ret.iloc[-window:].std() * np.sqrt(252))
```

**Windows:** 21d and 63d

`log_ret.std()` gives the standard deviation of *daily* log returns. To make this comparable across time horizons, it's **annualized** by multiplying by `√252`.

**Why √252 and not 252?**

Variance scales linearly with time (property of independent random variables), so standard deviation scales with the **square root** of time. 252 is the approximate number of trading days in a US market year (365 days minus weekends minus ~9 US holidays).

Example interpretation: If a stock has daily log-return std of 1.3%, its annualized volatility is `1.3% × √252 ≈ 20%`. This is how volatility is quoted in options markets — "AAPL is a 20% vol stock" means its annualized standard deviation of log returns is ~20%.

Higher volatility = higher risk = lower score in the ranking (via the `vol_penalty` term).

### Sharpe Ratio

```python
mu    = log_ret.iloc[-window:].mean() * 252     # annualized return
sigma = log_ret.iloc[-window:].std() * np.sqrt(252)  # annualized volatility
sharpe = mu / sigma
```

The **Sharpe Ratio** measures return per unit of risk. Developed by William Sharpe (1966) and widely used in portfolio management:

```
Sharpe = (Portfolio Return − Risk-Free Rate) / Portfolio Standard Deviation
```

Here, no risk-free rate is subtracted (a simplification valid for relative ranking, since the risk-free rate affects all stocks equally). The result is a **proxy Sharpe**, useful for comparison across stocks.

**Interpretation:**
- Sharpe > 1: earning more return than risk taken — acceptable
- Sharpe > 2: excellent risk-adjusted performance
- Sharpe 0–1: modest, below ideal
- Sharpe < 0: negative alpha — losing money on average

**Why is Sharpe the most important feature?**

Momentum alone rewards volatile stocks that happened to go up. A stock up 40% in 63 days might have a daily volatility of 5% (100% annualized) — a terrible risk profile. Sharpe penalizes this. A stock up 15% with 10% annualized volatility has a much better risk-adjusted profile and gets ranked higher.

**Windows:** 63d and 252d computed, but only `sharpe_63d` used in scoring. 252d Sharpe is too backward-looking to reflect current regime.

### RSI (Relative Strength Index, 14-day)

```python
delta = close.diff().dropna()
gain  = delta.clip(lower=0).rolling(14).mean()
loss  = (-delta.clip(upper=0)).rolling(14).mean()
rs    = last_gain / last_loss
rsi   = 100 - 100 / (1 + rs)
```

RSI is a **momentum oscillator** developed by J. Welles Wilder (1978). It measures the speed and magnitude of recent price changes on a 0–100 scale:

- `gain` = rolling average of only up-day moves
- `loss` = rolling average of only down-day moves (sign-flipped to positive)
- `RS = gain / loss`
- The final formula normalizes RS into [0, 100]

**Thresholds:**
- RSI > 70: **overbought** — stock has moved up rapidly; potential for reversal
- RSI < 30: **oversold** — stock has moved down rapidly; potential for bounce
- RSI ≈ 50: neutral momentum

RSI is computed as a feature (visible to users) but not directly used in the composite scoring function. In practice, a high-RSI stock would already be penalized through high momentum being clipped, and may have inflated vol too.

### Bollinger Band Position

```python
sma20 = close.rolling(20).mean().iloc[-1]
std20 = close.rolling(20).std().iloc[-1]
bb_position = (last_close - sma20) / (2 * std20)
```

Bollinger Bands (John Bollinger, 1980s) place bands at ±2 standard deviations around a 20-day moving average (SMA). The `bb_position` feature measures where the current price sits relative to these bands:

- `bb_position = 0`: price is at the 20-day SMA
- `bb_position = 1`: price is at the upper band (2σ above mean) — typically considered overbought
- `bb_position = -1`: price is at the lower band — typically considered oversold
- Values beyond ±1 indicate the price has broken outside the bands — a relatively rare event by construction (since ~95% of observations fall within ±2σ of a normal distribution)

### Volume Trend

```python
vol_5  = vol_series.iloc[-5:].mean()
vol_21 = vol_series.iloc[-21:].mean()
volume_trend = vol_5 / vol_21 - 1
```

Compares recent 5-day average volume to the 21-day average volume. A positive value means trading activity is picking up.

**Why does volume matter?**

Price moves on high volume are generally considered more meaningful than moves on low volume. A stock rising 5% on 3× normal volume suggests strong conviction from buyers. A stock rising 5% on 20% of normal volume might be a temporary illiquidity blip. Volume trend corroborates or challenges price momentum signals.

---

## 6. GBM Price Forecasting

**File:** `api/ml/infer.py` → `compute_gbm_forecasts(ohlcv, horizons) -> dict`

### What is Geometric Brownian Motion?

**Geometric Brownian Motion (GBM)** is the stochastic process that underlies the **Black-Scholes options pricing model** (Black & Scholes, 1973; Merton, 1973). It models the evolution of a stock price `S(t)` as:

```
dS = μ·S·dt + σ·S·dW
```

Where:
- `μ` (mu) = expected drift (annualized mean log return)
- `σ` (sigma) = volatility (annualized standard deviation of log returns)
- `dW` = Wiener process increment (normally distributed random noise)
- `dt` = infinitesimal time step

The solution to this SDE (stochastic differential equation) gives:

```
S(T) = S(0) · exp((μ - σ²/2)·T + σ·√T·Z)
```

Where `Z ~ N(0, 1)` is a standard normal random variable.

### The Itô Correction: Why `μ - σ²/2`?

This is the single most important mathematical detail. The term `σ²/2` is called the **Itô correction** or **variance drag**.

**Intuition:** Consider a stock that alternates between +10% and -10%:
```
1.10 × 0.90 = 0.99   (you end up at 99¢ per $1, not $1)
```
The arithmetic mean of the returns is 0%, but the geometric (compound) mean is negative. The `σ²/2` term corrects for this: it converts from the arithmetic expected return to the **geometric (median) expected return**. Without it, forecasts would systematically overstate the expected median price.

The correction comes from **Itô's lemma** — a stochastic calculus result that says the differential of a function `f(S)` has an additional second-order term that doesn't appear in ordinary calculus. For log-normal processes, this second-order term is `σ²/2`.

### Analytical Quantile Forecasts

Rather than running Monte Carlo simulations, the model uses **closed-form analytical quantiles** — exact formulas derived from the properties of the log-normal distribution.

Since `S(T) = S(0) · exp(normal_random_variable)`, the price at time T follows a **log-normal distribution**. The quantiles of this distribution are known analytically:

```python
drift     = (mu_daily - 0.5 * sigma_daily²) * T   # log-space drift
diffusion = sigma_daily * sqrt(T)                  # log-space spread

median = S0 * exp(drift)                           # 50th percentile
upper  = S0 * exp(drift + 1.645 * diffusion)       # 95th percentile
lower  = S0 * exp(drift - 1.645 * diffusion)       # 5th percentile
```

**Why 1.645?** From the standard normal distribution table:
- `Φ(1.645) ≈ 0.95` → 95th percentile
- `Φ(-1.645) ≈ 0.05` → 5th percentile

Together, `[lower, upper]` form a **90% confidence interval**: 90% of GBM paths are expected to stay between these bounds.

**Why analytical quantiles instead of Monte Carlo?**

Monte Carlo simulation (running thousands of random price paths) would give the same result on average but:
- Is slower (thousands of path calculations vs one formula per horizon)
- Introduces sampling noise (results differ slightly between runs)
- Adds no accuracy for a GBM model where the distribution is known analytically

Monte Carlo becomes necessary only when the model is more complex (e.g. stochastic volatility, jump-diffusion).

### Horizon mapping

| Label | Trading days | Rationale |
|---|---|---|
| 1 month | 21 | ~21 trading days per calendar month |
| 6 months | 126 | 21 × 6 |
| 1 year | 252 | Standard US market year |
| 5 years | 1260 | 252 × 5 — labeled "scenario" |

5Y is labeled a **scenario** not a forecast. At T=1260 days, the GBM confidence band is extremely wide (diffusion term grows as `√1260 ≈ 35.5`), reflecting the genuine uncertainty of long-horizon projections. This is honest — any tool claiming narrow 5-year confidence intervals is overfitting.

### Parameter estimation

```python
mu_daily    = log_ret.mean()   # historical average daily log return
sigma_daily = log_ret.std()    # historical daily log return standard deviation
```

Using historical mean and std as GBM parameters is called **historical calibration** (as opposed to risk-neutral calibration used in options pricing). Key assumption: the historical return distribution is representative of future returns. This is a strong assumption — drift (`mu`) is particularly unstable over time, while volatility is more persistent.

A floor of `sigma_daily = 0.01` (1% daily) prevents division-by-zero and avoids degenerate forecasts for extremely stable instruments.

---

## 7. Risk-Adjusted Scoring & Ranking

**File:** `api/app/services/recommendation_engine.py` → `score_ticker()`, `build_recommendations()`

### Normalization

Before weighting, each feature is clipped to a physically meaningful range and rescaled to [-1, 1]:

```python
sharpe      = clip(sharpe_63d,    -3,    3)   / 3     → [-1, 1]
mom21       = clip(momentum_21d,  -0.5,  0.5) / 0.5  → [-1, 1]
mom63       = clip(momentum_63d,  -0.5,  0.5) / 0.5  → [-1, 1]
vol_penalty = -clip(vol_21d,       0,    0.1) / 0.1  → [-1, 0]
```

**Why clip?** Outliers would otherwise dominate. A meme stock with 300% 21-day momentum would overwhelm every other signal. Clipping at ±50% caps extreme values while preserving the rank ordering of normal stocks.

**Why divide to normalize?** The scoring formula is a weighted sum. Without normalization, features measured in different units (Sharpe is unitless, momentum is a fraction, volatility is annualized %) would be incommensurable — changing one feature by 0.1 would have a completely different effect depending on its scale.

### Risk Profile Weights

```
Composite Score = w₁·Sharpe + w₂·mom21 + w₃·mom63 + w₄·vol_penalty
```

| Feature | Conservative | Balanced | Aggressive |
|---|---|---|---|
| `sharpe_63d` | **0.50** | 0.40 | 0.20 |
| `momentum_21d` | 0.10 | 0.20 | **0.30** |
| `momentum_63d` | 0.20 | 0.20 | **0.30** |
| `vol_penalty` | 0.20 | 0.20 | 0.20 |
| **Sum** | 1.00 | 1.00 | 1.00 |

**Design rationale:**

- **Conservative**: Dominated by Sharpe (0.50). The investor prioritizes capital preservation — they want return per unit of risk, not raw momentum. A high-Sharpe, low-volatility stock (e.g. a consumer staples company) scores well here even if momentum is modest.

- **Aggressive**: Momentum dominates (0.60 combined). The investor accepts higher risk for higher return potential. A high-momentum, high-vol growth stock scores well here even if the Sharpe is moderate.

- **Vol penalty is always 0.20** — regardless of profile, nobody wants to hold pathologically volatile instruments. This prevents the aggressive profile from recommending pure noise.

The output score is in **[-1, 1]**:
- +1: maximum positive signal across all features
- 0: neutral
- -1: maximum negative signal (strong sell candidate)

### Portfolio Weight Allocation

Recommendations receive **equal weight**:

```python
suggested_weight = 1.0 / len(top_k)
per_stock_budget = budget / len(top_k)
```

If the user requests 3 recommendations with a $10,000 budget, each gets a suggested weight of 33.3% and a budget allocation of $3,333.

**Why equal weight?**

Equal weighting (1/N) is a well-studied portfolio construction method. DeMiguel et al. (2009) showed that for realistic estimation errors, 1/N weighting often outperforms mean-variance optimization (Markowitz) out-of-sample because it doesn't overfit to noisy sample estimates of expected returns and covariances. For a v1 system with no covariance estimation, 1/N is the correct and defensible default.

### Suggested Shares Calculation

```python
suggested_shares = per_stock_budget / price
estimated_cost   = suggested_shares * price
```

This calculates the number of (fractional) shares that can be purchased with the allocated budget. A warning is logged if `per_stock_budget < price` (i.e. the budget cannot afford even one share), since many brokerages don't support fractional shares.

---

## 8. Action Determination

**File:** `api/app/services/recommendation_engine.py` → `determine_action()`

### For new recommendations

| Condition | Action |
|---|---|
| Not currently held, score > 0.1 | `buy` |
| Not currently held, score < -0.1 | `sell` (short signal) |
| Not currently held, neutral score | `hold` |

### For existing holdings

The action compares the **suggested portfolio weight** (from the 1/N allocation) vs the **current weight** (the holding's market value as a fraction of total portfolio):

```python
weight_diff = suggested_weight - current_weight

if weight_diff > +0.05:          → "add"    (underweight, should buy more)
elif weight_diff < -0.05:
    if score < -0.2:             → "sell"   (overweight AND negative signal)
    else:                        → "trim"   (overweight but neutral/positive signal)
else:                            → "hold"
```

The 5% threshold (`0.05`) is a **rebalancing tolerance band** — small deviations from target weight don't warrant a transaction, since brokerage fees would offset the benefit. This concept is standard in systematic portfolio management.

The distinction between `trim` and `sell` matters:
- `trim`: the stock is still worth holding, just at a smaller weight
- `sell`: the model's signal is actively negative — the stock should be exited

---

## 9. LLM Story Generation

**File:** `api/app/services/llm_reasons.py`

### Template mode (default, no API key required)

When `LLM_ENABLED=false`, stories are generated from deterministic templates that incorporate the computed feature values:

```
"AAPL shows strong 63-day momentum (+18.3%) with a Sharpe of 1.42 over the same 
period, suggesting disciplined risk-adjusted performance. Volatility (21d) is 
moderate at 22.1% annualized. RSI at 58.3 is neutral, not yet overbought."
```

Templates are deterministic — the same inputs always produce the same story. This is important for reproducibility and auditability.

### LLM mode (optional)

When `LLM_ENABLED=true`, the feature dict is injected into a structured prompt sent to an LLM (OpenAI, Anthropic, or Google). The prompt:

1. Provides all numeric features as structured context
2. Instructs the model to explain *why* these numbers are bullish/bearish in plain English
3. Explicitly instructs the model **not to invent numbers or change the recommendation** — it can only narrate what the model computed

**Security note:** Ticker symbols are sanitized with `_SAFE_TICKER_RE = re.compile(r'^[A-Z0-9.\-]{1,12}$')` before being included in prompts, preventing prompt injection through maliciously crafted ticker values in the CSV.

### Why keep LLM stories separate from numeric forecasts?

The LLM cannot and does not alter scores, forecasts, or actions. These are computed deterministically before the LLM is invoked. The LLM only fills the `story` field. This separation is important because:
- LLMs can hallucinate — a hallucinated narrative about a stock is far less dangerous if the underlying numbers are correct
- Auditability: every recommendation can be traced back to specific feature values regardless of what the LLM said

---

## 10. Async Job Architecture

**Files:** `api/app/routes/analyze.py`, `api/app/services/job_store.py`

### The problem with synchronous ML APIs

A naive implementation would:
```
POST /analyze
    → parse CSV
    → fetch OHLCV for all tickers (network I/O, potentially 10–30s)
    → compute features and forecasts
    → return results
```

HTTP requests have timeout limits (often 30–60s in browsers, load balancers, and CDNs). An ML pipeline that takes 45 seconds would routinely time out, and the client would receive no result despite the server having completed the work.

### The POST → Poll pattern

```
POST /api/v1/analyze
    → validate inputs (fast, < 1s)
    → create job record {id, status: "pending"}
    → fire asyncio background task
    → return 202 Accepted + {job_id}

GET /api/v1/jobs/{job_id}   (polled every 2s by frontend)
    → status: "pending" | "running" | "completed" | "failed"
    → on "completed": full result payload in response
    → on "failed": error details
```

This pattern is used by:
- OpenAI Batch API
- AWS SageMaker training jobs
- Google Cloud AI Platform
- Any long-running compute service that can't guarantee sub-second response

### Job store

The job store (`_jobs: dict[str, JobRecord]`) is an **in-memory dictionary**. This is intentional for v1 — no database dependency, simple to reason about, trivial to test. The tradeoff:

- ✓ Zero infrastructure dependencies
- ✓ Sub-millisecond reads/writes
- ✗ Lost on server restart
- ✗ Not shared across multiple server processes (horizontal scaling requires Redis or a DB)

For a production multi-instance deployment, replace with Redis (with TTL on keys to auto-expire completed jobs).

### Background task isolation

```python
asyncio.create_task(run_pipeline(job_id, ...))
```

`asyncio.create_task` schedules the pipeline as a concurrent coroutine within the same event loop. It does not block the HTTP response. If the pipeline raises an unhandled exception, it's caught and written to the job record as a `failed` state — the polling client sees the error cleanly rather than timing out.

---

## 11. API Design

**Files:** `api/app/routes/`, `api/app/main.py`

### Endpoint summary

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/analyze` | Submit portfolio for analysis |
| `GET` | `/api/v1/jobs/{job_id}` | Poll job status / retrieve result |
| `GET` | `/api/v1/health` | Liveness probe |
| `GET` | `/api/v1/ready` | Readiness probe (checks data dir + cache) |

### Error envelope

All errors follow a consistent `{"error": {"code": "...", "message": "...", "details": {...}}}` envelope. This was non-trivial: FastAPI's default exception handler wraps `HTTPException.detail` under `{"detail": ...}`, which conflicts with the envelope format. A custom exception handler unwraps pre-formatted error dicts:

```python
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        content = exc.detail   # already our envelope, don't re-wrap
    else:
        content = ErrorResponse(error=ErrorBody(...)).model_dump()
    return JSONResponse(status_code=exc.status_code, content=content)
```

### Request ID middleware

Every request gets an `X-Request-ID` header in the response (either echoed from the incoming header or generated as a UUID). This enables end-to-end request tracing — correlating a frontend error with a specific backend log line.

### Validation

FastAPI + Pydantic validates all incoming JSON automatically. The multipart upload additionally validates:
- Content-type must be `text/csv` or `application/octet-stream`
- File size ≤ `MAX_UPLOAD_BYTES` (default 5MB)
- CSV successfully dry-run parses before a job is created (fail fast before background work starts)

---

## 12. Disclosure System

**File:** `api/app/services/disclosures.py`, `api/app/disclosures/by_country.yaml`

### Structure

The disclosure system loads a YAML file at startup containing jurisdiction-specific disclaimer text:

```yaml
global:
  text: "For educational purposes only. Not financial advice..."
  reviewed_date: "2025-01-15"

US:
  text: "Securities discussed are not registered investment advice..."
  reviewed_date: "2025-01-15"

GB:
  text: "This analysis does not constitute a financial promotion..."
  reviewed_date: "2025-01-15"
```

### Staleness warning

At startup, the service checks whether any `reviewed_date` is older than 365 days and logs a warning. Regulatory disclaimer text can become outdated as laws change — this nudge prevents the content from silently aging.

### EU fallback

European Union member states not explicitly listed fall back to the EU-level disclosure. This avoids needing to enumerate all 27 EU countries while still applying the correct MiFID II-adjacent disclaimer language.

### Separation from legal advice

Critically: these disclosures are **template stubs**. They must be reviewed and approved by a qualified legal professional before use in any regulated financial service. The system surfaces them prominently in the UI with this caveat.

---

## 13. Testing Strategy

**Files:** `api/tests/`

### Test categories

| Test file | What it covers |
|---|---|
| `test_portfolio_parser.py` | CSV parsing: valid, missing cols, aliasing, empty, non-numeric, zero shares, row limits, uppercase normalization |
| `test_listing_resolver.py` | Fixture cache hits, suffix heuristics, unknown ticker → low confidence |
| `test_health.py` | Liveness + readiness endpoints |
| `test_analyze.py` | Full integration: submit job → poll → assert complete result structure |

### DEMO_MODE

All tests run with `DEMO_MODE=true` (set in `conftest.py`). This means:
- No yfinance network calls (fixture data used instead)
- Listing cache TTL check is bypassed
- OHLCV data comes from pre-generated synthetic parquet files

### Synthetic OHLCV fixtures

`conftest.py` generates synthetic price data using a **numpy random walk**:

```python
prices = 100 * np.exp(np.random.randn(500).cumsum() * 0.01)
```

This produces realistic-looking price series (log-normal, no negative prices) without needing real market data. The seed is fixed per-ticker so tests are deterministic.

### Monkeypatching settings

The `test_too_many_rows` test demonstrates a subtle but important pattern:

```python
# WRONG — patches the module-level settings object, not the one in portfolio_parser
monkeypatch.setattr(settings, "MAX_PORTFOLIO_ROWS", 2)

# CORRECT — patches the settings reference inside portfolio_parser's namespace
import app.services.portfolio_parser as pp_module
monkeypatch.setattr(pp_module.settings, "MAX_PORTFOLIO_ROWS", 2)
```

Python modules import objects by reference. When `portfolio_parser.py` does `from app.config import settings`, it gets a reference to the `settings` singleton. Patching the original `settings` object in `app.config` only works if the module imports the module (not the object). Patching `pp_module.settings` directly patches the exact reference that the code under test reads.

---

## 14. Known Limitations & Future Work

### Current limitations

| Limitation | Impact | Mitigation |
|---|---|---|
| No FX normalization | Mixed-currency portfolios show a warning banner; P&L comparisons across currencies are not meaningful | Convert all values to a base currency using FX rates |
| GBM assumes constant drift and volatility | Volatility clusters (GARCH effect); drift is non-stationary | Use GARCH(1,1) for volatility; regime-detection for drift |
| Equal-weight allocation | Ignores covariance between holdings; may be suboptimal | Add Markowitz mean-variance optimization with shrinkage estimators |
| No survivorship bias correction | Backtesting on this universe would be biased toward winners | Use a point-in-time universe database |
| In-memory job store | Lost on restart; no horizontal scaling | Replace with Redis |
| yfinance is unofficial | No SLA; data quality varies for international securities | License a professional data feed (Refinitiv, Bloomberg, Polygon.io) |
| Rule-based scorer | Cannot learn from data; weights are expert-set | Train a cross-sectional ML model (XGBoost, LightGBM) on factor returns |
| No authentication | Any client can submit jobs | Add OAuth2 / API key authentication |

### Suggested v2 improvements

1. **Covariance-aware allocation**: Replace 1/N weights with a minimum-variance or maximum-Sharpe portfolio using estimated covariance. Apply Ledoit-Wolf shrinkage to stabilize the covariance matrix.

2. **GARCH volatility**: Use GARCH(1,1) instead of rolling standard deviation for the GBM sigma parameter. GARCH captures volatility clustering (periods of high vol follow high vol) and produces better short-horizon forecasts.

3. **Factor model**: Decompose returns into systematic factors (market, size, value, momentum) using Fama-French factor data. This allows attributing a recommendation to a factor tilt rather than stock-specific signal.

4. **Backtesting framework**: Add `api/ml/backtest.py` to evaluate the scorer's historical predictive power. Critical: use **expanding-window** (not rolling) training to avoid look-ahead bias.

5. **Streaming job updates**: Replace polling with WebSockets or Server-Sent Events. The backend sends progress events (e.g. "fetching AAPL data...") instead of the client polling blindly.

6. **Universe expansion**: The current system only analyzes tickers the user provides. A v2 could screen a broader universe (e.g. S&P 500, Russell 2000) and recommend stocks not currently in the portfolio.
