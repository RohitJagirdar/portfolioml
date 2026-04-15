from __future__ import annotations

import io
import logging

import pandas as pd

from app.config import settings

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = {"ticker", "shares"}
OPTIONAL_COLUMNS = {"avg_cost", "cost_basis", "isin", "exchange_mic", "yahoo_symbol"}


def parse_portfolio_csv(raw_bytes: bytes) -> list[dict]:
    """
    Parse CSV bytes into a list of validated holding dicts.

    Required columns: ticker, shares
    Optional columns: avg_cost (or cost_basis), isin, exchange_mic, yahoo_symbol

    Raises ValueError with a descriptive message on any validation failure.
    Returns list of dicts with keys: ticker, shares, avg_cost, isin, exchange_mic, yahoo_symbol
    """
    if not raw_bytes.strip():
        raise ValueError("Uploaded CSV file is empty.")

    try:
        df = pd.read_csv(io.BytesIO(raw_bytes), dtype=str, skip_blank_lines=True)
    except Exception as exc:
        raise ValueError(f"Could not parse CSV: {exc}") from exc

    if df.empty:
        raise ValueError("CSV file contains no data rows.")

    # Normalize column names: strip whitespace + lowercase
    df.columns = [c.strip().lower() for c in df.columns]

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(
            f"CSV is missing required column(s): {sorted(missing)}. "
            f"Found columns: {sorted(df.columns.tolist())}"
        )

    # Alias: cost_basis → avg_cost
    if "cost_basis" in df.columns and "avg_cost" not in df.columns:
        df = df.rename(columns={"cost_basis": "avg_cost"})

    # Check row count
    if len(df) > settings.MAX_PORTFOLIO_ROWS:
        raise ValueError(
            f"Portfolio has {len(df)} rows, which exceeds the maximum of "
            f"{settings.MAX_PORTFOLIO_ROWS} rows."
        )

    results: list[dict] = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 2  # 1-based, skip header

        # ticker
        ticker_raw = str(row.get("ticker", "")).strip()
        if not ticker_raw:
            raise ValueError(f"Row {row_num}: 'ticker' is empty.")
        ticker = ticker_raw.upper()

        # shares
        shares_raw = str(row.get("shares", "")).strip()
        try:
            shares = float(shares_raw)
        except (ValueError, TypeError):
            raise ValueError(
                f"Row {row_num} (ticker={ticker}): 'shares' is not a valid number: "
                f"'{shares_raw}'"
            )
        if shares <= 0:
            raise ValueError(
                f"Row {row_num} (ticker={ticker}): 'shares' must be positive, got {shares}."
            )

        # avg_cost (optional)
        avg_cost: float | None = None
        if "avg_cost" in df.columns:
            ac_raw = str(row.get("avg_cost", "")).strip()
            if ac_raw and ac_raw.lower() not in ("nan", "none", ""):
                try:
                    avg_cost = float(ac_raw)
                except (ValueError, TypeError):
                    raise ValueError(
                        f"Row {row_num} (ticker={ticker}): 'avg_cost' is not a valid "
                        f"number: '{ac_raw}'"
                    )
                if avg_cost < 0:
                    raise ValueError(
                        f"Row {row_num} (ticker={ticker}): 'avg_cost' must be "
                        f"non-negative, got {avg_cost}."
                    )

        # Optional string fields
        def _opt_str(col: str) -> str | None:
            if col not in df.columns:
                return None
            val = str(row.get(col, "")).strip()
            return val if val and val.lower() not in ("nan", "none") else None

        results.append(
            {
                "ticker": ticker,
                "shares": shares,
                "avg_cost": avg_cost,
                "isin": _opt_str("isin"),
                "exchange_mic": _opt_str("exchange_mic"),
                "yahoo_symbol": _opt_str("yahoo_symbol"),
            }
        )

    if not results:
        raise ValueError("No valid holdings found in CSV after parsing.")

    logger.info("Parsed %d portfolio holdings from CSV.", len(results))
    return results
