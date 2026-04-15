from __future__ import annotations

import io
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True, scope="session")
def demo_mode_env():
    """Force DEMO_MODE=true for all tests — no network calls."""
    os.environ["DEMO_MODE"] = "true"
    os.environ["LLM_ENABLED"] = "false"
    yield
    os.environ.pop("DEMO_MODE", None)
    os.environ.pop("LLM_ENABLED", None)


@pytest.fixture(scope="session", autouse=True)
def create_ohlcv_fixtures():
    """
    Generate synthetic OHLCV parquet fixtures for tickers used in tests.
    Uses a reproducible random walk so tests are deterministic.
    """
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)

    tickers = {
        "AAPL": 180.0,
        "MSFT": 380.0,
        "VOD.L": 80.0,
    }

    rng = np.random.default_rng(seed=42)
    trading_days = 504  # ~2 years

    for ticker, start_price in tickers.items():
        safe_name = ticker.replace("/", "_").replace("\\", "_")
        fixture_path = FIXTURES_DIR / f"ohlcv_{safe_name}.parquet"

        if fixture_path.exists():
            continue  # Already created

        # Generate synthetic daily data
        daily_returns = rng.normal(loc=0.0003, scale=0.015, size=trading_days)
        prices = start_price * np.cumprod(1 + daily_returns)

        dates = pd.bdate_range(end="2025-01-01", periods=trading_days, freq="B")

        df = pd.DataFrame(
            {
                "Open": prices * rng.uniform(0.99, 1.005, size=trading_days),
                "High": prices * rng.uniform(1.005, 1.02, size=trading_days),
                "Low": prices * rng.uniform(0.98, 0.995, size=trading_days),
                "Close": prices,
                "Volume": rng.integers(1_000_000, 50_000_000, size=trading_days).astype(float),
            },
            index=dates,
        )

        df.to_parquet(fixture_path)

    yield


@pytest.fixture(scope="session")
def client(demo_mode_env, create_ohlcv_fixtures):
    """FastAPI TestClient with DEMO_MODE active."""
    # Re-import settings so DEMO_MODE is picked up
    import importlib
    import app.config as cfg_module

    importlib.reload(cfg_module)

    from app.main import app as fastapi_app

    with TestClient(fastapi_app) as c:
        yield c


@pytest.fixture
def sample_csv_bytes() -> bytes:
    return (FIXTURES_DIR / "portfolio_sample.csv").read_bytes()


@pytest.fixture
def minimal_csv_bytes() -> bytes:
    return b"ticker,shares\nAAPL,10\nMSFT,5\n"
