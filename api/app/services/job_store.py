from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.models.schemas import (
    AnalyzeResult,
    DisclosureSnippet,
    HorizonForecast,
    JobRecord,
    JobStatus,
    LlmMeta,
    PortfolioHolding,
    PortfolioListingSummary,
    Recommendation,
    ReasonEvidence,
    ViewerJurisdiction,
)

logger = logging.getLogger(__name__)

_jobs: dict[str, JobRecord] = {}


def create_job() -> str:
    """Create a new job record in pending state. Returns job_id."""
    job_id = str(uuid.uuid4())
    _jobs[job_id] = JobRecord(
        job_id=job_id,
        status="pending",
        progress_pct=0,
        result=None,
        error=None,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    return job_id


def get_job(job_id: str) -> JobRecord | None:
    """Retrieve a job by ID. Returns None if not found."""
    return _jobs.get(job_id)


def update_job(job_id: str, **kwargs) -> None:
    """Update job fields by name. Always stamps updated_at."""
    job = _jobs.get(job_id)
    if job:
        for k, v in kwargs.items():
            setattr(job, k, v)
        job.updated_at = datetime.now(timezone.utc)


def cleanup_old_jobs(max_age_seconds: int = 3600) -> int:
    """Remove completed/failed jobs older than max_age_seconds. Returns count removed."""
    now = datetime.now(timezone.utc)
    to_delete = []
    for job_id, job in _jobs.items():
        age = (now - job.created_at).total_seconds()
        if age > max_age_seconds and job.status in ("completed", "failed"):
            to_delete.append(job_id)
    for job_id in to_delete:
        del _jobs[job_id]
    if to_delete:
        logger.info("Cleaned up %d stale jobs.", len(to_delete))
    return len(to_delete)


async def run_pipeline(job_id: str, params: dict) -> None:
    """
    Full analysis pipeline executed as an asyncio background task.

    Params dict keys:
        csv_bytes: bytes              — raw CSV content
        budget: float                 — total investment budget
        num_stocks: int               — universe size hint
        num_recommendations: int      — how many stocks to recommend
        horizons: list[str]           — e.g. ["1m","6m","1y","5y"]
        use_llm_reasons: bool
        viewer_country_code: str|None
        viewer_country_source: str
        risk_profile: str
        new_names_only: bool
    """
    # Lazy imports inside the function to avoid circular imports at module load time
    from app.config import settings
    from app.services.disclosures import resolve_disclosures
    from app.services.listing_resolver import resolve_listing
    from app.services.llm_reasons import build_story
    from app.services.portfolio_parser import parse_portfolio_csv
    from app.services.recommendation_engine import (
        build_recommendations,
        compute_portfolio_actions,
        score_ticker,
        _compute_current_weights,
    )
    from ml.features import compute_features
    from ml.infer import compute_gbm_forecasts, fetch_ohlcv

    try:
        # ── Step 1: Mark as running ──────────────────────────────────────────
        update_job(job_id, status="running", progress_pct=5)
        await asyncio.sleep(0)  # yield to event loop

        csv_bytes: bytes = params["csv_bytes"]
        budget: float = params["budget"]
        num_recommendations: int = params["num_recommendations"]
        horizons: list[str] = params.get("horizons", ["1m", "6m", "1y", "5y"])
        use_llm: bool = params.get("use_llm_reasons", False)
        viewer_country_code: str | None = params.get("viewer_country_code")
        viewer_country_source: str = params.get("viewer_country_source", "unspecified")
        risk_profile: str = params.get("risk_profile", "balanced")
        new_names_only: bool = params.get("new_names_only", True)
        demo_mode: bool = settings.DEMO_MODE

        fixtures_dir: Path | None = None
        if demo_mode:
            fixtures_dir = Path(__file__).parent.parent.parent / "tests" / "fixtures"

        # ── Step 2: Parse CSV → holdings list ───────────────────────────────
        raw_holdings: list[dict] = parse_portfolio_csv(csv_bytes)
        update_job(job_id, progress_pct=20)
        await asyncio.sleep(0)

        # ── Step 3: Resolve listings for all tickers ─────────────────────────
        listings: dict = {}
        for h in raw_holdings:
            ticker = h["ticker"]
            listings[ticker] = resolve_listing(
                ticker=ticker,
                isin=h.get("isin"),
                exchange_mic=h.get("exchange_mic"),
                yahoo_symbol=h.get("yahoo_symbol"),
            )
        update_job(job_id, progress_pct=40)
        await asyncio.sleep(0)

        # ── Step 4: Fetch OHLCV + compute features ───────────────────────────
        all_ohlcv: dict = {}
        all_features: dict = {}
        current_prices: dict = {}

        for h in raw_holdings:
            ticker = h["ticker"]
            ohlcv = fetch_ohlcv(
                ticker=ticker,
                period="2y",
                demo_mode=demo_mode,
                fixtures_dir=fixtures_dir,
                data_dir=settings.DATA_DIR,
            )
            if ohlcv is not None and not ohlcv.empty:
                all_ohlcv[ticker] = ohlcv
                feats = compute_features(ohlcv)
                all_features[ticker] = feats
                current_prices[ticker] = feats.get("last_price", 0.0)
            else:
                # No data: use zero features + avg_cost as price fallback
                all_features[ticker] = {
                    "momentum_5d": 0.0, "momentum_21d": 0.0,
                    "momentum_63d": 0.0, "momentum_252d": 0.0,
                    "vol_21d": 0.02, "vol_63d": 0.02,
                    "sharpe_63d": 0.0, "sharpe_252d": 0.0,
                    "rsi_14": 50.0, "bb_position": 0.0,
                    "volume_trend_5_21": 0.0,
                    "last_price": h.get("avg_cost") or 100.0,
                }
                current_prices[ticker] = h.get("avg_cost") or 100.0

        update_job(job_id, progress_pct=60)
        await asyncio.sleep(0)

        # ── Step 5: Compute GBM forecasts + scores ───────────────────────────
        all_forecasts: dict = {}
        for ticker, ohlcv in all_ohlcv.items():
            all_forecasts[ticker] = compute_gbm_forecasts(ohlcv, horizons)

        # For tickers without OHLCV, build flat forecasts
        for h in raw_holdings:
            ticker = h["ticker"]
            if ticker not in all_forecasts:
                price = current_prices.get(ticker, 100.0)
                from ml.infer import _flat_forecasts
                all_forecasts[ticker] = _flat_forecasts(price, horizons)

        update_job(job_id, progress_pct=75)
        await asyncio.sleep(0)

        # ── Step 6: Build holdings with enriched data ────────────────────────
        total_portfolio_value: float = sum(
            h["shares"] * current_prices.get(h["ticker"], 0.0)
            for h in raw_holdings
        )

        portfolio_holdings: list[PortfolioHolding] = []
        enriched_for_engine: list[dict] = []

        for h in raw_holdings:
            ticker = h["ticker"]
            shares = h["shares"]
            avg_cost = h.get("avg_cost")
            price = current_prices.get(ticker, 0.0)
            current_value = shares * price if price > 0 else None
            current_weight = (current_value / total_portfolio_value) if (total_portfolio_value > 0 and current_value is not None) else None

            unrealized_pnl: float | None = None
            unrealized_pnl_pct: float | None = None
            if avg_cost is not None and avg_cost > 0 and price > 0:
                unrealized_pnl = (price - avg_cost) * shares
                unrealized_pnl_pct = (price - avg_cost) / avg_cost

            portfolio_holdings.append(
                PortfolioHolding(
                    ticker=ticker,
                    shares=shares,
                    avg_cost=avg_cost,
                    current_value=round(current_value, 2) if current_value is not None else None,
                    current_weight=round(current_weight, 6) if current_weight is not None else None,
                    unrealized_pnl=round(unrealized_pnl, 2) if unrealized_pnl is not None else None,
                    unrealized_pnl_pct=round(unrealized_pnl_pct, 6) if unrealized_pnl_pct is not None else None,
                    listing=listings[ticker],
                )
            )
            enriched_for_engine.append({**h, "current_weight": current_weight or 0.0})

        # ── Step 7: Build recommendations ────────────────────────────────────
        rec_dicts = build_recommendations(
            candidate_features=all_features,
            current_holdings=enriched_for_engine,
            current_prices=current_prices,
            budget=budget,
            num_recommendations=num_recommendations,
            risk_profile=risk_profile,
            new_names_only=new_names_only,
            listings=listings,
        )

        update_job(job_id, progress_pct=85)
        await asyncio.sleep(0)

        # ── Step 8: Build stories ─────────────────────────────────────────────
        recommendations: list[Recommendation] = []
        last_llm_meta: LlmMeta | None = None
        overall_explanation_mode = "template"

        for rd in rec_dicts:
            ticker = rd["ticker"]
            feats = rd["features"]
            score = rd["score"]
            action = rd["action"]
            listing = rd["listing"]

            story, mode, llm_meta, evidence = build_story(
                ticker=ticker,
                listing=listing,
                features=feats,
                score=score,
                action=action,
                use_llm=use_llm,
            )
            if mode == "llm_rag":
                overall_explanation_mode = "llm_rag"
                last_llm_meta = llm_meta

            # Build HorizonForecast objects
            ticker_forecasts = all_forecasts.get(ticker, {})
            horizon_objs: dict[str, HorizonForecast] = {}
            for h_key, h_data in ticker_forecasts.items():
                horizon_objs[h_key] = HorizonForecast(
                    lower=h_data["lower"],
                    median=h_data["median"],
                    upper=h_data["upper"],
                    label=h_data["label"],
                    trading_days=h_data["trading_days"],
                )

            recommendations.append(
                Recommendation(
                    ticker=ticker,
                    action=action,
                    score=score,
                    expected_return_proxy=rd["expected_return_proxy"],
                    suggested_weight=rd["suggested_weight"],
                    suggested_shares=rd["suggested_shares"],
                    estimated_cost=rd["estimated_cost"],
                    listing=listing,
                    multi_horizon_forecasts=horizon_objs,
                    story=story,
                    reason_evidence=evidence,
                    explanation_mode=mode,
                )
            )

        # ── Portfolio-level actions for existing holdings ─────────────────────
        current_weights_map = _compute_current_weights(enriched_for_engine, current_prices)
        recommended_tickers = {r.ticker for r in recommendations}
        portfolio_actions = compute_portfolio_actions(
            portfolio_holdings=[h for h in raw_holdings],
            current_weights=current_weights_map,
            recommended_tickers=recommended_tickers,
            risk_profile=risk_profile,
            candidate_features=all_features,
        )

        # ── Step 9: Resolve disclosures + viewer jurisdiction ─────────────────
        disclosure_snippets: list[DisclosureSnippet] = resolve_disclosures(viewer_country_code)
        viewer_jurisdiction = ViewerJurisdiction(
            country_code=viewer_country_code,
            source=viewer_country_source,  # type: ignore[arg-type]
        )

        # ── Portfolio listing summary ─────────────────────────────────────────
        all_currencies = list({h.listing.trading_currency for h in portfolio_holdings})
        all_regions = list({h.listing.region_bucket for h in portfolio_holdings})
        mixed_venues = len({h.listing.mic or h.listing.exchange_display_name for h in portfolio_holdings}) > 1

        portfolio_listing_summary = PortfolioListingSummary(
            currencies=sorted(all_currencies),
            regions=sorted(all_regions),
            mixed_venues=mixed_venues,
        )

        # ── Assemble final result ─────────────────────────────────────────────
        result = AnalyzeResult(
            disclaimer_version="1.0",
            explanation_mode=overall_explanation_mode,  # type: ignore[arg-type]
            viewer_jurisdiction=viewer_jurisdiction,
            disclosure_snippets=disclosure_snippets,
            portfolio_holdings=portfolio_holdings,
            recommendations=recommendations,
            portfolio_actions=portfolio_actions,
            portfolio_listing_summary=portfolio_listing_summary,
            llm_meta=last_llm_meta,
        )

        update_job(job_id, status="completed", progress_pct=100, result=result)
        logger.info("Pipeline completed successfully for job %s", job_id)

    except Exception as exc:
        logger.exception("Pipeline failed for job %s: %s", job_id, exc)
        update_job(
            job_id,
            status="failed",
            error={
                "code": "PIPELINE_ERROR",
                "message": str(exc),
                "details": [],
            },
        )
