"""Parse the uploaded CSV into a list of holdings.

Expected columns: ticker, shares, and optionally avg_cost.

    ticker,shares,avg_cost
    RELIANCE,20,2450
    500325.BO,5,2400
"""

import csv
import io
from dataclasses import dataclass

from app.config import settings
from app.market_data import to_symbol


@dataclass
class Row:
    ticker: str  # as written in the CSV, upper-cased
    symbol: str  # Yahoo Finance symbol, e.g. RELIANCE.NS
    shares: float
    avg_cost: float | None


def parse_csv(raw: bytes) -> list[Row]:
    """Return one Row per CSV line. Raises ValueError with a readable message on bad input."""
    try:
        text = raw.decode("utf-8-sig")  # -sig strips the BOM Excel adds
    except UnicodeDecodeError as exc:
        raise ValueError("File is not UTF-8 text. Save it as CSV and try again.") from exc

    reader = csv.DictReader(io.StringIO(text))
    columns = {c.strip().lower() for c in reader.fieldnames or []}
    missing = {"ticker", "shares"} - columns
    if missing:
        raise ValueError(
            f"CSV must have columns 'ticker' and 'shares' (missing {sorted(missing)})."
        )

    rows: list[Row] = []
    seen: set[str] = set()
    for line_no, record in enumerate(reader, start=2):  # line 1 is the header
        record = {k.strip().lower(): (v or "").strip() for k, v in record.items() if k}
        if not any(record.values()):
            continue  # skip blank lines

        ticker = record["ticker"].upper()
        if not ticker:
            raise ValueError(f"Line {line_no}: ticker is empty.")
        if ticker in seen:
            raise ValueError(f"Line {line_no}: {ticker} appears more than once.")
        seen.add(ticker)

        shares = _number(record["shares"], f"Line {line_no} ({ticker}): shares")
        if shares <= 0:
            raise ValueError(f"Line {line_no} ({ticker}): shares must be positive.")

        avg_cost = None
        if record.get("avg_cost"):
            avg_cost = _number(record["avg_cost"], f"Line {line_no} ({ticker}): avg_cost")

        rows.append(Row(ticker=ticker, symbol=to_symbol(ticker), shares=shares, avg_cost=avg_cost))

    if not rows:
        raise ValueError("CSV has no holdings.")
    if len(rows) > settings.MAX_HOLDINGS:
        raise ValueError(f"Too many holdings ({len(rows)}); the limit is {settings.MAX_HOLDINGS}.")
    return rows


def _number(text: str, label: str) -> float:
    try:
        return float(text.replace(",", ""))
    except ValueError:
        raise ValueError(f"{label} is not a number: {text!r}") from None
