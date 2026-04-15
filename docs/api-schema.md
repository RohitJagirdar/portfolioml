# API Schema

Base URL: `http://localhost:8000/api/v1`

All error responses follow a standard envelope:
```json
{
  "error": {
    "code": "INVALID_CSV",
    "message": "Human-readable description",
    "details": [{ "field": "shares", "message": "must be a positive number" }]
  }
}
```

Standard error codes: `INVALID_CSV`, `TICKER_RESOLVE_FAILED`, `BUDGET_TOO_SMALL`, `JOB_NOT_FOUND`, `INTERNAL_ERROR`, `FILE_TOO_LARGE`, `INVALID_REQUEST`.

---

## GET /api/v1/health

Liveness check. Always returns 200 if the process is running.

**Response 200**
```json
{ "status": "ok", "version": "0.1.0" }
```

---

## GET /api/v1/ready

Readiness check. Returns whether the service is ready to handle requests (data dir writable, listing cache accessible).

**Response 200**
```json
{
  "ready": true,
  "checks": {
    "data_dir": true,
    "listing_cache": true
  }
}
```

---

## POST /api/v1/analyze

Submit a portfolio analysis job. Returns immediately with a `job_id`; use `GET /jobs/{id}` to poll for results.

**Content-Type:** `multipart/form-data`

**Form fields:**

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `portfolio` | File (.csv) | ✓ | — | Portfolio CSV (max 1MB, 500 rows) |
| `budget` | float | ✓ | — | Investment budget (in native currency) |
| `num_stocks` | int | ✓ | — | Target portfolio size |
| `num_recommendations` | int | ✓ | — | Number of recommendations to return |
| `horizons` | string | | `"1m,6m,1y,5y"` | Comma-separated forecast horizons |
| `use_llm_reasons` | bool | | `false` | Enable LLM story generation (requires `LLM_ENABLED=true`) |
| `viewer_country_code` | string | | `null` | ISO 3166-1 alpha-2 viewer country |
| `viewer_country_source` | string | | `"unspecified"` | `"manual"` \| `"locale_hint"` \| `"unspecified"` |
| `risk_profile` | string | | `"balanced"` | `"conservative"` \| `"balanced"` \| `"aggressive"` |
| `new_names_only` | bool | | `true` | Exclude current holdings from recommendations |

**CSV schema:**

Required columns: `ticker`, `shares`

Optional columns (improve detection accuracy):
- `avg_cost` or `cost_basis` — purchase price per share
- `isin` — ISIN code (helps disambiguate cross-listed securities)
- `exchange_mic` — MIC code override (e.g. `XLON`, `XNAS`)
- `yahoo_symbol` — exact Yahoo Finance symbol override

**Response 200**
```json
{ "job_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6", "status": "pending" }
```

**Error responses:**
- `413` FILE_TOO_LARGE: file exceeds 1MB
- `422` INVALID_REQUEST: form field validation failed
- `400` INVALID_CSV: CSV parse or schema error

---

## GET /api/v1/jobs/{job_id}

Poll a previously submitted job.

**Path params:** `job_id` — UUID returned by `/analyze`

**Response 200 — pending/running**
```json
{
  "job_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "status": "running",
  "progress_pct": 40,
  "result": null,
  "error": null
}
```

**Response 200 — completed**
```json
{
  "job_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "status": "completed",
  "progress_pct": 100,
  "error": null,
  "result": {
    "disclaimer_version": "1.0.0",
    "explanation_mode": "template",
    "viewer_jurisdiction": {
      "country_code": "US",
      "source": "manual"
    },
    "disclosure_snippets": [
      {
        "id": "global",
        "text": "This tool is for educational and research purposes only. Nothing here constitutes financial, investment, tax, or legal advice..."
      },
      {
        "id": "US",
        "text": "For US viewers: This service is not registered as an investment adviser with the SEC..."
      }
    ],
    "portfolio_holdings": [
      {
        "ticker": "AAPL",
        "shares": 10.0,
        "avg_cost": 155.50,
        "current_value": 1900.00,
        "current_weight": 0.35,
        "unrealized_pnl": 345.00,
        "unrealized_pnl_pct": 0.222,
        "listing": {
          "symbol_as_requested": "AAPL",
          "symbol_canonical": "AAPL",
          "exchange_display_name": "NASDAQ",
          "mic": "XNAS",
          "country_code": "US",
          "region_bucket": "Americas",
          "trading_currency": "USD",
          "timezone": "America/New_York",
          "detection_confidence": "high",
          "detection_notes": null
        }
      }
    ],
    "recommendations": [
      {
        "ticker": "MSFT",
        "action": "buy",
        "score": 0.72,
        "expected_return_proxy": 0.14,
        "suggested_weight": 0.20,
        "suggested_shares": 5.0,
        "estimated_cost": 1850.00,
        "listing": {
          "symbol_as_requested": "MSFT",
          "symbol_canonical": "MSFT",
          "exchange_display_name": "NASDAQ",
          "mic": "XNAS",
          "country_code": "US",
          "region_bucket": "Americas",
          "trading_currency": "USD",
          "timezone": "America/New_York",
          "detection_confidence": "high",
          "detection_notes": null
        },
        "multi_horizon_forecasts": {
          "1m": {
            "lower": 370.00,
            "median": 385.00,
            "upper": 401.00,
            "label": "1 month",
            "trading_days": 21
          },
          "6m": {
            "lower": 340.00,
            "median": 400.00,
            "upper": 470.00,
            "label": "6 months",
            "trading_days": 126
          },
          "1y": {
            "lower": 295.00,
            "median": 430.00,
            "upper": 620.00,
            "label": "1 year",
            "trading_days": 252
          },
          "5y": {
            "lower": 120.00,
            "median": 590.00,
            "upper": 2200.00,
            "label": "5 years (scenario)",
            "trading_days": 1260
          }
        },
        "story": "MSFT (NASDAQ, USD) shows upward momentum over the past 21 days (+3.2%), with moderate recent volatility (1.4% daily). 63-day risk-adjusted score (Sharpe proxy): 1.42. Model recommendation: BUY. This is a model-generated explanation, not financial advice.",
        "reason_evidence": [],
        "explanation_mode": "template"
      }
    ],
    "portfolio_actions": [],
    "portfolio_listing_summary": {
      "currencies": ["USD"],
      "regions": ["Americas"],
      "mixed_venues": false
    },
    "llm_meta": null
  }
}
```

**Response 200 — failed**
```json
{
  "job_id": "...",
  "status": "failed",
  "progress_pct": 20,
  "result": null,
  "error": {
    "code": "TICKER_RESOLVE_FAILED",
    "message": "Could not resolve listing for ticker: ZZZZZ",
    "details": [{ "field": "ticker", "message": "ZZZZZ" }]
  }
}
```

**Response 404** — job_id not found
```json
{ "error": { "code": "JOB_NOT_FOUND", "message": "Job not found", "details": [] } }
```

---

## Listing object (reused across response)

| Field | Type | Description |
|-------|------|-------------|
| `symbol_as_requested` | string | Ticker as submitted in CSV |
| `symbol_canonical` | string | Symbol used for OHLCV lookup (may differ for suffix variants) |
| `exchange_display_name` | string | Human-readable exchange name |
| `mic` | string \| null | ISO 10383 Market Identifier Code |
| `country_code` | string \| null | ISO 3166-1 alpha-2 (where instrument trades) |
| `region_bucket` | `"Americas"` \| `"EMEA"` \| `"APAC"` \| `"Global"` | Broad region for UI grouping |
| `trading_currency` | string | ISO 4217 currency code |
| `timezone` | string | IANA timezone of the exchange |
| `detection_confidence` | `"high"` \| `"medium"` \| `"low"` | Confidence in auto-detection accuracy |
| `detection_notes` | string \| null | Notes on how detection was performed or caveats |

---

## HorizonForecast object

| Field | Type | Description |
|-------|------|-------------|
| `lower` | float | 5th percentile price forecast |
| `median` | float | 50th percentile (median) price forecast |
| `upper` | float | 95th percentile price forecast |
| `label` | string | Human-readable label (e.g. `"1 year"`, `"5 years (scenario)"`) |
| `trading_days` | int | Number of trading days in this horizon |

All forecasts use GBM analytical quantiles. See ARCHITECTURE.md for methodology.
5Y forecasts are intentionally wide and labeled "scenario" to reflect regime uncertainty.
