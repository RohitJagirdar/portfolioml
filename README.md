# PortfolioML

An educational stock portfolio analysis platform. Upload a CSV of holdings, set a budget and constraints, and get ML-driven ranking, multi-horizon price forecasts, and buy/sell/hold recommendations — with optional LLM-generated explanations.

> **Risk disclaimer:** This tool is for **educational and research purposes only**. Nothing it produces constitutes financial, investment, tax, or legal advice. Stock returns are not reliably predictable. All forecasts carry significant uncertainty and **should not be relied upon for investment decisions**. Past performance does not guarantee future results. Consult a qualified financial adviser before investing.

---

## Features

- **CSV portfolio upload** — drag-and-drop, with auto-detected exchange/currency/timezone per ticker
- **Instrument listing detection** — resolves MIC, trading currency, timezone, and region for every holding
- **Multi-horizon forecasts** — 1M / 6M / 1Y / 5Y with confidence bands (GBM analytical quantiles)
- **Risk-adjusted ranking** — Sharpe + momentum composite score, configurable by risk profile
- **Budget-constrained recommendations** — top-K with buy/sell/hold/trim/add actions
- **Optional LLM stories** — template-based by default; richer narratives with an LLM API key
- **Viewer jurisdiction** — regulatory-style disclosure templates per country (not legal advice)
- **Polished React dashboard** — dark/light mode, interactive charts, export to JSON/CSV
- **GitHub-ready** — ruff, pytest, eslint, vitest CI; Docker Compose for one-command demo

---

## Quickstart

### Option A — Docker Compose (recommended)

```bash
git clone <this-repo>
cd stock-market-recommendation

# Copy and edit environment variables
cp .env.example .env
# (Optional) Set LLM_ENABLED=true and add your API key for richer stories

docker compose up
```

- Frontend: http://localhost:5173
- API: http://localhost:8000
- API docs (Swagger): http://localhost:8000/docs

### Option B — Local development

**Requirements:** Python 3.11+, Node.js 20+

```bash
# ── Backend ─────────────────────────────────────────────────────────
cd api
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp ../.env.example .env
uvicorn app.main:app --reload --port 8000

# ── Frontend (new terminal) ──────────────────────────────────────────
cd web
npm install
echo "VITE_API_URL=http://localhost:8000" > .env
npm run dev
```

Open http://localhost:5173.

---

## CSV format

**Required columns:** `ticker`, `shares`

**Optional columns** (improve auto-detection accuracy):

| Column | Description |
|--------|-------------|
| `avg_cost` | Average purchase price per share |
| `isin` | ISIN code (disambiguates cross-listed securities) |
| `exchange_mic` | MIC code override (e.g. `XLON`, `XNAS`) |
| `yahoo_symbol` | Exact Yahoo Finance symbol (overrides auto-detection) |

See [`samples/portfolio_example.csv`](samples/portfolio_example.csv) for an example with international holdings.

```csv
ticker,shares,avg_cost,isin,exchange_mic
AAPL,10,155.50,US0378331005,XNAS
MSFT,5,320.00,US5949181045,XNAS
VOD.L,200,80.50,GB00BH4HKS39,XLON
7203.T,100,2100.00,,XJPX
```

---

## Environment variables

See [`.env.example`](.env.example) for the full reference. Key variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `DEMO_MODE` | `false` | Use fixture data instead of live yfinance calls (for CI/testing) |
| `LLM_ENABLED` | `false` | Enable LLM story generation |
| `LLM_PROVIDER` | `openai` | `openai` \| `anthropic` \| `google` |
| `OPENAI_API_KEY` | — | OpenAI API key (if provider=openai) |
| `ANTHROPIC_API_KEY` | — | Anthropic API key (if provider=anthropic) |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed frontend origins |

---

## LLM integration (optional)

By default the platform runs fully offline — stories are generated from deterministic templates using model feature values. To enable richer, evidence-grounded narratives:

1. Set `LLM_ENABLED=true` in `.env`
2. Set `LLM_PROVIDER` and the matching API key
3. Optionally set `LLM_MODEL` (defaults to a fast model per provider)

The LLM **does not change** numeric forecasts or ranking scores — those come from the ML stack. It only generates the `story` field. Structured facts (score, momentum, volatility) are frozen before the LLM prompt is built, and the prompt instructs the model not to alter them.

Supported providers:
- **OpenAI**: `gpt-4o-mini` (default) or `gpt-4o`
- **Anthropic**: `claude-haiku-4-5-20251001` or `claude-sonnet-4-6`
- **Google**: `gemini-1.5-flash`
- **OpenAI-compatible**: set `LLM_BASE_URL` for Azure OpenAI, Ollama, etc.

---

## Running tests

```bash
# Backend (always uses DEMO_MODE — no network calls)
cd api
DEMO_MODE=true pytest tests/ -v

# Frontend
cd web
npm test
```

---

## Project structure

```
/
├── api/                   # Python FastAPI + ML
│   ├── app/
│   │   ├── main.py        # FastAPI app, CORS, lifespan
│   │   ├── config.py      # pydantic-settings
│   │   ├── routes/        # health, analyze, jobs
│   │   ├── models/        # Pydantic schemas
│   │   ├── services/      # listing resolver, parser, recommender, LLM, disclosures
│   │   └── disclosures/   # by_country.yaml (templates, not legal advice)
│   ├── ml/                # features, GBM forecasts, train, eval
│   ├── models/            # registry.json (model versioning)
│   ├── data/              # runtime cache (gitignored)
│   └── tests/             # pytest + fixtures
├── web/                   # Vite + React + TypeScript
│   └── src/
│       ├── components/    # all UI components
│       ├── hooks/         # useAnalysis (polling), useTheme
│       ├── store/         # Zustand global state
│       ├── api/           # typed fetch client
│       └── types/         # TypeScript API types
├── samples/               # example portfolio CSV
├── docs/                  # ARCHITECTURE.md, api-schema.md
├── .env.example
├── docker-compose.yml
└── .github/workflows/ci.yml
```

---

## Architecture

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full data flow, forecasting methodology (GBM), listing detection pipeline, and known limitations.

See [`docs/api-schema.md`](docs/api-schema.md) for the complete REST API reference with example payloads.

---

## Known limitations

- **No FX conversion** — `estimated_cost` values are in each instrument's trading currency. Mixed-venue portfolios show a warning banner.
- **yfinance** is an unofficial library with no SLA; listing metadata may be incomplete for OTC or thinly-traded securities. Use `exchange_mic` CSV override for production-grade accuracy.
- **5Y forecasts** are GBM scenarios, not predictions. The confidence band at 5Y is intentionally very wide.
- **Viewer jurisdiction disclosures** are template stubs, not legal advice. They require professional review before use in any regulated context.
- **No authentication** in v1 — designed for local/single-user use.
- **Rate limiting** — not implemented in v1. Add slowapi or an nginx rate-limit layer before public deployment.

---

## Contributing

1. Fork and create a feature branch
2. Run `ruff check .` and `pytest` (backend) + `npm run lint && npm test` (frontend) before opening a PR
3. Keep ML forecasts and LLM stories clearly separated in code and API response

---

## License

MIT — see [`LICENSE`](LICENSE).
