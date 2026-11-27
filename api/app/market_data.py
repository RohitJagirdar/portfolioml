"""Daily closing prices for Indian stocks.

    to_symbol("RELIANCE")            -> "RELIANCE.NS"   (NSE unless .BO is given)
    load_closes(["RELIANCE.NS", ...]) -> {"RELIANCE.NS": pd.Series of closes, ...}
    load_closes(symbols, years=10)    -> same, with a longer history (for the backtest)

Prices come from Yahoo Finance via yfinance and are cached as one parquet file per
symbol. In DEMO_MODE they are generated instead, so tests and demos run offline.
Symbols with no data are left out of the result; the caller decides what to do.
"""

import logging
import time
import zlib

import numpy as np
import pandas as pd

from app.config import settings

log = logging.getLogger(__name__)


def to_symbol(ticker: str) -> str:
    ticker = ticker.strip().upper()
    return ticker if ticker.endswith((".NS", ".BO")) else f"{ticker}.NS"


def display_name(symbol: str) -> str:
    """RELIANCE.NS -> RELIANCE (BSE symbols keep their .BO suffix)."""
    return symbol.removesuffix(".NS")


def load_closes(symbols: list[str], years: int = 2) -> dict[str, pd.Series]:
    if settings.DEMO_MODE:
        return {s: _synthetic_closes(s, days=years * 252) for s in symbols}

    closes: dict[str, pd.Series] = {}
    to_download: list[str] = []
    for symbol in symbols:
        cached = _read_cache(symbol, years)
        if cached is not None:
            closes[symbol] = cached
        else:
            to_download.append(symbol)

    if to_download:
        log.info("Downloading prices for %d symbols", len(to_download))
        closes.update(_download(to_download, years))
    return closes


# ── Yahoo Finance ────────────────────────────────────────────────────────────


def _download(symbols: list[str], years: int) -> dict[str, pd.Series]:
    import yfinance as yf

    data = yf.download(symbols, period=f"{years}y", auto_adjust=True, progress=False, threads=True)
    if data is None or data.empty:
        return {}

    close = data["Close"]
    if isinstance(close, pd.Series):  # older yfinance returns a Series for one symbol
        close = close.to_frame(symbols[0])

    result: dict[str, pd.Series] = {}
    for symbol in symbols:
        if symbol not in close.columns:
            continue
        series = close[symbol].dropna()
        if series.empty:
            continue
        _write_cache(symbol, years, series)
        result[symbol] = series
    return result


# ── Cache: data/prices/<SYMBOL>_<YEARS>y.parquet ──────────────────────────────────────


def _cache_file(symbol: str, years: int):
    return settings.DATA_DIR / "prices" / f"{symbol}_{years}y.parquet"


def _read_cache(symbol: str, years: int) -> pd.Series | None:
    path = _cache_file(symbol, years)
    if not path.exists():
        return None
    age_hours = (time.time() - path.stat().st_mtime) / 3600
    if age_hours > settings.PRICE_CACHE_HOURS:
        return None
    return pd.read_parquet(path)["close"]


def _write_cache(symbol: str, years: int, series: pd.Series) -> None:
    path = _cache_file(symbol, years)
    path.parent.mkdir(parents=True, exist_ok=True)
    series.rename("close").to_frame().to_parquet(path)


# ── Demo data ────────────────────────────────────────────────────────────────


def _synthetic_closes(symbol: str, days: int) -> pd.Series:
    """A random walk that is always the same for a given symbol."""
    rng = np.random.default_rng(zlib.crc32(symbol.encode()))
    drift = rng.uniform(-0.0006, 0.0012)
    volatility = rng.uniform(0.010, 0.025)
    start_price = rng.uniform(100, 4000)
    returns = rng.normal(drift, volatility, size=days)
    prices = start_price * np.exp(np.cumsum(returns))
    dates = pd.bdate_range(end="2025-06-30", periods=days)
    return pd.Series(prices, index=dates, name="close")
