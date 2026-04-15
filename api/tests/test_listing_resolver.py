from __future__ import annotations

from app.services.listing_resolver import resolve_listing


def test_aapl_from_fixture_cache():
    listing = resolve_listing("AAPL")
    assert listing.symbol_as_requested == "AAPL"
    assert listing.detection_confidence in ("high", "medium", "low")
    assert listing.trading_currency  # non-empty
    assert listing.region_bucket in ("Americas", "EMEA", "APAC", "Global")


def test_msft_from_fixture_cache():
    listing = resolve_listing("MSFT")
    assert listing.symbol_as_requested == "MSFT"
    assert listing.trading_currency == "USD"
    assert listing.region_bucket == "Americas"


def test_l_suffix_hint():
    """Tickers ending in .L should get EMEA region hint when not in cache."""
    listing = resolve_listing("ZZZZZ.L")
    assert listing.region_bucket == "EMEA"
    assert listing.timezone == "Europe/London"
    assert listing.detection_confidence == "low"


def test_t_suffix_hint():
    listing = resolve_listing("ZZZZZ.T")
    assert listing.region_bucket == "APAC"
    assert listing.timezone == "Asia/Tokyo"


def test_ax_suffix_hint():
    listing = resolve_listing("ZZZZZ.AX")
    assert listing.region_bucket == "APAC"
    assert listing.timezone == "Australia/Sydney"


def test_unknown_ticker_low_confidence():
    listing = resolve_listing("ZZZZZ_UNKNOWN_TICKER")
    assert listing.detection_confidence == "low"
    assert listing.detection_notes is not None
