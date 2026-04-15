from __future__ import annotations

import numpy as np
import pandas as pd


def compute_features(ohlcv: pd.DataFrame) -> dict:
    """
    Compute technical features for a single asset from OHLCV data.

    Input: DataFrame with columns [Open, High, Low, Close, Volume], DatetimeIndex.
           Assumes 'Close' is adjusted close.
    Returns: dict of scalar features for the most recent bar.
    """
    if ohlcv.empty or "Close" not in ohlcv.columns:
        return _empty_features()

    close = ohlcv["Close"].dropna()
    if len(close) < 2:
        return _empty_features()

    log_ret = np.log(close / close.shift(1)).dropna()
    features: dict = {}

    # ── Momentum: cumulative return over window ──────────────────────────────
    for window, name in [
        (5, "momentum_5d"),
        (21, "momentum_21d"),
        (63, "momentum_63d"),
        (252, "momentum_252d"),
    ]:
        if len(close) >= window + 1:
            features[name] = float(close.iloc[-1] / close.iloc[-(window + 1)] - 1)
        else:
            features[name] = 0.0

    # ── Volatility: annualized daily std ────────────────────────────────────
    for window, name in [(21, "vol_21d"), (63, "vol_63d")]:
        if len(log_ret) >= window:
            features[name] = float(log_ret.iloc[-window:].std() * np.sqrt(252))
        else:
            features[name] = 0.02  # default 2% daily vol

    # ── Sharpe proxy (no risk-free rate) ────────────────────────────────────
    for window, name in [(63, "sharpe_63d"), (252, "sharpe_252d")]:
        if len(log_ret) >= window:
            mu = log_ret.iloc[-window:].mean() * 252
            sigma = log_ret.iloc[-window:].std() * np.sqrt(252)
            features[name] = float(mu / sigma) if sigma > 0 else 0.0
        else:
            features[name] = 0.0

    # ── RSI (14-day) ─────────────────────────────────────────────────────────
    if len(close) >= 15:
        delta = close.diff().dropna()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean()
        last_loss = loss.iloc[-1]
        last_gain = gain.iloc[-1]
        rs = last_gain / last_loss if last_loss != 0 else 100.0
        features["rsi_14"] = float(100 - 100 / (1 + rs))
    else:
        features["rsi_14"] = 50.0

    # ── Bollinger Band position ──────────────────────────────────────────────
    if len(close) >= 20:
        sma20 = close.rolling(20).mean().iloc[-1]
        std20 = close.rolling(20).std().iloc[-1]
        last_close = float(close.iloc[-1])
        if std20 > 0:
            features["bb_position"] = float((last_close - sma20) / (2 * std20))
        else:
            features["bb_position"] = 0.0
    else:
        features["bb_position"] = 0.0

    # ── Volume trend ─────────────────────────────────────────────────────────
    if "Volume" in ohlcv.columns:
        vol_series = ohlcv["Volume"].dropna()
        if len(vol_series) >= 21:
            vol_5 = float(vol_series.iloc[-5:].mean())
            vol_21 = float(vol_series.iloc[-21:].mean())
            features["volume_trend_5_21"] = float(vol_5 / vol_21 - 1) if vol_21 > 0 else 0.0
        else:
            features["volume_trend_5_21"] = 0.0
    else:
        features["volume_trend_5_21"] = 0.0

    # ── Current price ─────────────────────────────────────────────────────────
    features["last_price"] = float(close.iloc[-1])

    return features


def _empty_features() -> dict:
    """Return zero-valued features when data is insufficient."""
    return {
        "momentum_5d": 0.0,
        "momentum_21d": 0.0,
        "momentum_63d": 0.0,
        "momentum_252d": 0.0,
        "vol_21d": 0.02,
        "vol_63d": 0.02,
        "sharpe_63d": 0.0,
        "sharpe_252d": 0.0,
        "rsi_14": 50.0,
        "bb_position": 0.0,
        "volume_trend_5_21": 0.0,
        "last_price": 0.0,
    }
