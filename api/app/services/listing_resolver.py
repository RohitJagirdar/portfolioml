from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import settings
from app.models.schemas import DetectionConfidence, Listing, RegionBucket

logger = logging.getLogger(__name__)

# ── Exchange → MIC mapping ──────────────────────────────────────────────────

EXCHANGE_TO_MIC: dict[str, str] = {
    "NMS": "XNAS",
    "NGM": "XNGS",
    "NYQ": "XNYS",
    "PCX": "XNYS",
    "BTS": "BATS",
    "LSE": "XLON",
    "JPX": "XJPX",
    "ASX": "XASX",
    "XETRA": "XETR",
    "TSX": "XTSE",
    "NSE": "XNSE",
    "BSE": "XBOM",
    "HKEX": "XHKG",
    "SSE": "XSHG",
    "SHZ": "XSHE",
}

# ── Exchange / country → region mapping ────────────────────────────────────

EXCHANGE_TO_REGION: dict[str, str] = {
    "NMS": "Americas",
    "NGM": "Americas",
    "NYQ": "Americas",
    "PCX": "Americas",
    "BTS": "Americas",
    "TSX": "Americas",
    "LSE": "EMEA",
    "XETRA": "EMEA",
    "JPX": "APAC",
    "ASX": "APAC",
    "HKEX": "APAC",
    "NSE": "APAC",
}

COUNTRY_TO_REGION: dict[str, str] = {
    "US": "Americas",
    "CA": "Americas",
    "MX": "Americas",
    "BR": "Americas",
    "GB": "EMEA",
    "DE": "EMEA",
    "FR": "EMEA",
    "NL": "EMEA",
    "CH": "EMEA",
    "SE": "EMEA",
    "ES": "EMEA",
    "IT": "EMEA",
    "ZA": "EMEA",
    "JP": "APAC",
    "AU": "APAC",
    "SG": "APAC",
    "HK": "APAC",
    "CN": "APAC",
    "IN": "APAC",
    "KR": "APAC",
    "TW": "APAC",
}

# ── In-memory cache ─────────────────────────────────────────────────────────

_cache: dict[str, dict[str, Any]] = {}  # ticker → {data: Listing-dict, cached_at: str}

_LIVE_CACHE_PATH: Path = settings.DATA_DIR / "listing_cache.json"
_FIXTURE_CACHE_PATH: Path = Path(__file__).parent.parent.parent / "tests" / "fixtures" / "listing_cache.json"


def _cache_path() -> Path:
    return _FIXTURE_CACHE_PATH if settings.DEMO_MODE else _LIVE_CACHE_PATH


def load_listing_cache() -> None:
    """Load the listing cache from disk into memory. Called at startup."""
    path = _cache_path()
    if not path.exists():
        logger.warning("Listing cache file not found at %s — starting empty.", path)
        return
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        _cache.update(data)
        logger.info("Loaded %d entries from listing cache at %s.", len(_cache), path)
    except Exception as exc:
        logger.warning("Failed to load listing cache from %s: %s", path, exc)


def _write_cache() -> None:
    """Persist the in-memory cache to disk (skipped in DEMO_MODE)."""
    if settings.DEMO_MODE:
        return
    path = _LIVE_CACHE_PATH
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as fh:
            json.dump(_cache, fh, indent=2)
    except Exception as exc:
        logger.warning("Failed to write listing cache: %s", exc)


def _is_cache_valid(entry: dict[str, Any]) -> bool:
    # In DEMO_MODE, fixture entries are always treated as valid (no expiry).
    if settings.DEMO_MODE:
        return bool(entry.get("cached_at"))
    cached_at_str = entry.get("cached_at", "")
    if not cached_at_str:
        return False
    try:
        cached_at = datetime.fromisoformat(cached_at_str.replace("Z", "+00:00"))
        age_hours = (datetime.now(timezone.utc) - cached_at).total_seconds() / 3600
        return age_hours < settings.LISTING_CACHE_TTL_HOURS
    except ValueError:
        return False


def _infer_region_from_ticker(ticker: str) -> tuple[str | None, str | None]:
    """Return (region_bucket, timezone) hint based on ticker suffix."""
    if ticker.endswith(".T"):
        return "APAC", "Asia/Tokyo"
    if ticker.endswith(".L"):
        return "EMEA", "Europe/London"
    if ticker.endswith(".AX"):
        return "APAC", "Australia/Sydney"
    if ticker.endswith(".HK"):
        return "APAC", "Asia/Hong_Kong"
    if ticker.endswith(".TO"):
        return "Americas", "America/Toronto"
    if ticker.endswith(".DE") or ticker.endswith(".F"):
        return "EMEA", "Europe/Berlin"
    return None, None


def _determine_confidence(info: dict) -> DetectionConfidence:
    """Determine detection confidence from yfinance info dict."""
    exchange = info.get("exchange", "")
    currency = info.get("currency", "")
    timezone_str = info.get("exchangeTimezoneName", "")
    quote_type = info.get("quoteType", "")

    has_exchange = bool(exchange)
    has_currency = bool(currency)
    has_timezone = bool(timezone_str)

    if has_exchange and has_currency and has_timezone:
        if quote_type in ("OTC", "") or not info.get("shortName"):
            return "medium"
        return "high"
    elif has_exchange or has_currency:
        return "medium"
    return "low"


def _build_listing_from_info(ticker: str, info: dict) -> Listing:
    """Build a Listing object from a yfinance info dict."""
    exchange_code = info.get("exchange", "")
    timezone_str = info.get("exchangeTimezoneName", "") or info.get("timeZoneFullName", "")
    currency = info.get("currency", "USD") or "USD"
    country_code: str | None = info.get("country", None)
    if country_code:
        # yfinance sometimes returns full country name; try to normalise to 2-letter
        if len(country_code) > 2:
            country_code = None  # can't reliably map; leave None

    short_name = info.get("shortName") or info.get("longName") or exchange_code or "Unknown"

    mic = EXCHANGE_TO_MIC.get(exchange_code)

    # Region: prefer exchange mapping, then country, then suffix hint
    region_hint, tz_hint = _infer_region_from_ticker(ticker)
    region: str = (
        EXCHANGE_TO_REGION.get(exchange_code)
        or (COUNTRY_TO_REGION.get(country_code) if country_code else None)
        or region_hint
        or "Global"
    )

    # Timezone fallback to suffix hint
    if not timezone_str and tz_hint:
        timezone_str = tz_hint
    if not timezone_str:
        timezone_str = "America/New_York"

    confidence = _determine_confidence(info)

    return Listing(
        symbol_as_requested=ticker,
        symbol_canonical=ticker,
        exchange_display_name=short_name,
        mic=mic,
        country_code=country_code,
        region_bucket=region,  # type: ignore[arg-type]
        trading_currency=currency,
        timezone=timezone_str,
        detection_confidence=confidence,
        detection_notes=None,
    )


def resolve_listing(
    ticker: str,
    isin: str | None = None,
    exchange_mic: str | None = None,
    yahoo_symbol: str | None = None,
) -> Listing:
    """
    Resolve a ticker to a full Listing object.

    Resolution order:
    1. Check in-memory + file cache (with TTL)
    2. DEMO_MODE + not in fixture → return low-confidence placeholder
    3. Fetch from yfinance, cache, return
    """
    lookup_key = yahoo_symbol or ticker

    # Check in-memory cache
    cached_entry = _cache.get(lookup_key)
    if cached_entry and _is_cache_valid(cached_entry):
        try:
            return Listing(**cached_entry["data"])
        except Exception:
            pass  # fall through to re-fetch

    # DEMO_MODE: if not cached, return a low-confidence placeholder
    if settings.DEMO_MODE:
        region_hint, tz_hint = _infer_region_from_ticker(ticker)
        return Listing(
            symbol_as_requested=ticker,
            symbol_canonical=lookup_key,
            exchange_display_name="Unknown (demo)",
            mic=None,
            country_code=None,
            region_bucket=region_hint or "Global",  # type: ignore[arg-type]
            trading_currency="USD",
            timezone=tz_hint or "America/New_York",
            detection_confidence="low",
            detection_notes="demo mode - fixture not found",
        )

    # Live fetch from yfinance
    try:
        import yfinance as yf  # lazy import to avoid startup cost

        symbol = yahoo_symbol or ticker
        yf_ticker = yf.Ticker(symbol)
        info: dict = yf_ticker.info or {}

        listing = _build_listing_from_info(ticker, info)

        # Cache the result
        _cache[lookup_key] = {
            "data": listing.model_dump(),
            "cached_at": datetime.now(timezone.utc).isoformat(),
        }
        _write_cache()
        return listing

    except Exception as exc:
        logger.warning("Failed to resolve listing for %s via yfinance: %s", ticker, exc)
        region_hint, tz_hint = _infer_region_from_ticker(ticker)
        return Listing(
            symbol_as_requested=ticker,
            symbol_canonical=lookup_key,
            exchange_display_name="Unknown",
            mic=None,
            country_code=None,
            region_bucket=region_hint or "Global",  # type: ignore[arg-type]
            trading_currency="USD",
            timezone=tz_hint or "America/New_York",
            detection_confidence="low",
            detection_notes=f"resolution failed: {exc}",
        )
