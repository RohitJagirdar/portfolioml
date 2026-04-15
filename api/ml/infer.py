from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

HORIZON_TRADING_DAYS: dict[str, int] = {
    "1m": 21,
    "6m": 126,
    "1y": 252,
    "5y": 1260,
}

HORIZON_LABELS: dict[str, str] = {
    "1m": "1 month",
    "6m": "6 months",
    "1y": "1 year",
    "5y": "5 years (scenario)",
}


def compute_gbm_forecasts(ohlcv: pd.DataFrame, horizons: list[str]) -> dict:
    """
    Compute Geometric Brownian Motion analytical quantile forecasts.

    Uses historical log-return mean (mu) and std (sigma) from available data.

    Formula:
        median = S0 * exp((mu - sigma^2/2) * T)
        upper (95th pct) = S0 * exp((mu - sigma^2/2)*T + 1.645 * sigma * sqrt(T))
        lower (5th pct)  = S0 * exp((mu - sigma^2/2)*T - 1.645 * sigma * sqrt(T))

    Where T is the number of trading days for the horizon.

    Returns dict: horizon_key → {lower, median, upper, label, trading_days}
    """
    if ohlcv.empty or "Close" not in ohlcv.columns:
        return _flat_forecasts(100.0, horizons)

    close = ohlcv["Close"].dropna()
    if len(close) < 5:
        return _flat_forecasts(float(close.iloc[-1]) if len(close) > 0 else 100.0, horizons)

    log_ret = np.log(close / close.shift(1)).dropna()

    S0 = float(close.iloc[-1])
    mu_daily = float(log_ret.mean())
    sigma_daily = float(log_ret.std())

    if sigma_daily <= 0:
        sigma_daily = 0.01  # floor to avoid division by zero

    results: dict = {}
    for h in horizons:
        T = HORIZON_TRADING_DAYS.get(h, 21)
        drift = (mu_daily - 0.5 * sigma_daily**2) * T
        diffusion = sigma_daily * np.sqrt(T)

        results[h] = {
            "lower": round(float(S0 * np.exp(drift - 1.645 * diffusion)), 2),
            "median": round(float(S0 * np.exp(drift)), 2),
            "upper": round(float(S0 * np.exp(drift + 1.645 * diffusion)), 2),
            "label": HORIZON_LABELS.get(h, h),
            "trading_days": T,
        }

    return results


def _flat_forecasts(price: float, horizons: list[str]) -> dict:
    """Return flat (no-change) forecasts when data is insufficient."""
    return {
        h: {
            "lower": round(price * 0.9, 2),
            "median": round(price, 2),
            "upper": round(price * 1.1, 2),
            "label": HORIZON_LABELS.get(h, h),
            "trading_days": HORIZON_TRADING_DAYS.get(h, 21),
        }
        for h in horizons
    }


def fetch_ohlcv(
    ticker: str,
    period: str = "2y",
    demo_mode: bool = False,
    fixtures_dir: Path | None = None,
    data_dir: Path | None = None,
) -> pd.DataFrame | None:
    """
    Fetch OHLCV data with a parquet file cache.

    In DEMO_MODE: tries to load from fixtures_dir/ohlcv_{ticker}.parquet.
    Otherwise: downloads via yfinance and caches as parquet.

    Returns a DataFrame with columns [Open, High, Low, Close, Volume] or None on failure.
    """
    if data_dir is None:
        from app.config import settings as _settings
        data_dir = _settings.DATA_DIR

    cache_dir = data_dir / "ohlcv_cache"
    safe_ticker = ticker.replace("/", "_").replace("\\", "_")
    cache_file = cache_dir / f"{safe_ticker}.parquet"

    # DEMO_MODE: load from fixture file if it exists
    if demo_mode:
        if fixtures_dir is not None:
            fixture_file = fixtures_dir / f"ohlcv_{safe_ticker}.parquet"
            if fixture_file.exists():
                try:
                    df = pd.read_parquet(fixture_file)
                    logger.debug("Loaded OHLCV fixture for %s from %s", ticker, fixture_file)
                    return df
                except Exception as exc:
                    logger.warning("Failed to read OHLCV fixture for %s: %s", ticker, exc)
        # No fixture — return None (caller handles gracefully)
        return None

    # Check live parquet cache (TTL check based on file mtime)
    if cache_file.exists():
        try:
            from app.config import settings as _settings

            mtime = datetime.fromtimestamp(cache_file.stat().st_mtime, tz=timezone.utc)
            age_hours = (datetime.now(timezone.utc) - mtime).total_seconds() / 3600
            if age_hours < _settings.OHLCV_CACHE_TTL_HOURS:
                df = pd.read_parquet(cache_file)
                logger.debug("Loaded cached OHLCV for %s (%.1f hours old)", ticker, age_hours)
                return df
        except Exception as exc:
            logger.warning("Failed to read OHLCV cache for %s: %s", ticker, exc)

    # Download from yfinance
    try:
        import yfinance as yf

        logger.info("Downloading OHLCV for %s (period=%s)", ticker, period)
        df = yf.download(
            ticker,
            period=period,
            auto_adjust=True,
            progress=False,
            show_errors=False,
        )

        if df is None or df.empty:
            logger.warning("yfinance returned empty DataFrame for %s", ticker)
            return None

        # Flatten MultiIndex columns if present (can happen with single ticker too)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        # Ensure standard columns exist
        for col in ["Open", "High", "Low", "Close", "Volume"]:
            if col not in df.columns:
                logger.warning("Column %s missing from yfinance data for %s", col, ticker)

        # Cache to parquet
        cache_dir.mkdir(parents=True, exist_ok=True)
        df.to_parquet(cache_file)
        logger.debug("Cached OHLCV for %s to %s", ticker, cache_file)
        return df

    except Exception as exc:
        logger.warning("Failed to download OHLCV for %s: %s", ticker, exc)
        return None
