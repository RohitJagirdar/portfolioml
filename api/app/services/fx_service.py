from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# ── Supported currencies ────────────────────────────────────────────────────

CURRENCIES: dict[str, dict[str, str]] = {
    "USD": {"name": "US Dollar",            "symbol": "$",   "flag": "🇺🇸"},
    "EUR": {"name": "Euro",                 "symbol": "€",   "flag": "🇪🇺"},
    "GBP": {"name": "British Pound",        "symbol": "£",   "flag": "🇬🇧"},
    "JPY": {"name": "Japanese Yen",         "symbol": "¥",   "flag": "🇯🇵"},
    "AUD": {"name": "Australian Dollar",    "symbol": "A$",  "flag": "🇦🇺"},
    "CAD": {"name": "Canadian Dollar",      "symbol": "C$",  "flag": "🇨🇦"},
    "CHF": {"name": "Swiss Franc",          "symbol": "Fr",  "flag": "🇨🇭"},
    "CNY": {"name": "Chinese Yuan",         "symbol": "¥",   "flag": "🇨🇳"},
    "HKD": {"name": "Hong Kong Dollar",     "symbol": "HK$", "flag": "🇭🇰"},
    "SGD": {"name": "Singapore Dollar",     "symbol": "S$",  "flag": "🇸🇬"},
    "INR": {"name": "Indian Rupee",         "symbol": "₹",   "flag": "🇮🇳"},
    "KRW": {"name": "South Korean Won",     "symbol": "₩",   "flag": "🇰🇷"},
    "NZD": {"name": "New Zealand Dollar",   "symbol": "NZ$", "flag": "🇳🇿"},
    "SEK": {"name": "Swedish Krona",        "symbol": "kr",  "flag": "🇸🇪"},
    "NOK": {"name": "Norwegian Krone",      "symbol": "kr",  "flag": "🇳🇴"},
    "DKK": {"name": "Danish Krone",         "symbol": "kr",  "flag": "🇩🇰"},
    "MXN": {"name": "Mexican Peso",         "symbol": "$",   "flag": "🇲🇽"},
    "BRL": {"name": "Brazilian Real",       "symbol": "R$",  "flag": "🇧🇷"},
    "ZAR": {"name": "South African Rand",   "symbol": "R",   "flag": "🇿🇦"},
    "THB": {"name": "Thai Baht",            "symbol": "฿",   "flag": "🇹🇭"},
    "MYR": {"name": "Malaysian Ringgit",    "symbol": "RM",  "flag": "🇲🇾"},
    "IDR": {"name": "Indonesian Rupiah",    "symbol": "Rp",  "flag": "🇮🇩"},
    "PHP": {"name": "Philippine Peso",      "symbol": "₱",   "flag": "🇵🇭"},
    "PLN": {"name": "Polish Zloty",         "symbol": "zł",  "flag": "🇵🇱"},
    "CZK": {"name": "Czech Koruna",         "symbol": "Kč",  "flag": "🇨🇿"},
    "HUF": {"name": "Hungarian Forint",     "symbol": "Ft",  "flag": "🇭🇺"},
    "ILS": {"name": "Israeli Shekel",       "symbol": "₪",   "flag": "🇮🇱"},
    "TRY": {"name": "Turkish Lira",         "symbol": "₺",   "flag": "🇹🇷"},
    "RON": {"name": "Romanian Leu",         "symbol": "lei", "flag": "🇷🇴"},
    "BGN": {"name": "Bulgarian Lev",        "symbol": "лв",  "flag": "🇧🇬"},
    "ISK": {"name": "Icelandic Krona",      "symbol": "kr",  "flag": "🇮🇸"},
    "TWD": {"name": "Taiwan Dollar",        "symbol": "NT$", "flag": "🇹🇼"},
    "AED": {"name": "UAE Dirham",           "symbol": "د.إ", "flag": "🇦🇪"},
    "SAR": {"name": "Saudi Riyal",          "symbol": "﷼",   "flag": "🇸🇦"},
    "QAR": {"name": "Qatari Riyal",         "symbol": "﷼",   "flag": "🇶🇦"},
}

# Frankfurter.app supports these natively; others use yfinance fallback
_FRANKFURTER_CURRENCIES = {
    "USD", "EUR", "GBP", "JPY", "AUD", "CAD", "CHF", "CNY", "HKD", "SGD",
    "INR", "KRW", "NZD", "SEK", "NOK", "DKK", "MXN", "BRL", "ZAR", "THB",
    "MYR", "IDR", "PHP", "PLN", "CZK", "HUF", "ILS", "TRY", "RON", "BGN", "ISK",
}

# Fallback hardcoded rates vs USD for currencies not on Frankfurter
_FALLBACK_RATES_VS_USD: dict[str, float] = {
    "TWD": 32.5,
    "AED": 3.67,
    "SAR": 3.75,
    "QAR": 3.64,
}

# ── In-memory rate cache ─────────────────────────────────────────────────────

_rate_cache: dict[str, dict[str, Any]] = {}
_CACHE_TTL_SECONDS = 3600  # 1 hour


def _is_cache_valid(entry: dict[str, Any]) -> bool:
    cached_at = entry.get("cached_at")
    if not cached_at:
        return False
    age = (datetime.now(timezone.utc) - cached_at).total_seconds()
    return age < _CACHE_TTL_SECONDS


async def get_rates(base: str = "USD") -> dict[str, float]:
    """
    Fetch exchange rates for all supported currencies relative to `base`.
    Uses frankfurter.app for ECB-sourced rates, with a fallback for unlisted pairs.
    Results are cached for 1 hour.
    """
    base = base.upper()
    if base not in CURRENCIES:
        raise ValueError(f"Unsupported base currency: {base}")

    cached = _rate_cache.get(base)
    if cached and _is_cache_valid(cached):
        return cached["rates"]

    # Determine which currencies to fetch from Frankfurter
    targets = _FRANKFURTER_CURRENCIES - {base}

    rates: dict[str, float] = {base: 1.0}

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            symbols = ",".join(sorted(targets))
            url = f"https://api.frankfurter.app/latest?from={base}&to={symbols}"
            resp = await client.get(url)
            resp.raise_for_status()
            data = resp.json()
            rates.update(data.get("rates", {}))
    except Exception as exc:
        logger.warning("Frankfurter API error for base=%s: %s — using stale cache or fallback", base, exc)
        # Return stale cache if available
        if cached:
            return cached["rates"]
        # Build rough fallback from USD pivot
        rates = _build_fallback_rates(base)

    # Merge in non-Frankfurter currencies using USD pivot
    usd_rate = rates.get("USD", 1.0) if base != "USD" else 1.0
    for code, usd_val in _FALLBACK_RATES_VS_USD.items():
        if code == base:
            continue
        if base == "USD":
            rates[code] = usd_val
        elif "USD" in rates:
            # Convert: base→USD→target
            rates[code] = usd_val / (1.0 / rates["USD"]) if rates.get("USD") else usd_val
        else:
            # Approximate via USD pivot
            rates[code] = usd_val / usd_rate if usd_rate else usd_val

    _rate_cache[base] = {"rates": rates, "cached_at": datetime.now(timezone.utc)}
    return rates


def _build_fallback_rates(base: str) -> dict[str, float]:
    """Rough fallback rates (all vs USD) converted to the requested base."""
    usd_rates: dict[str, float] = {
        "USD": 1.0, "EUR": 0.92, "GBP": 0.79, "JPY": 149.5, "AUD": 1.53,
        "CAD": 1.36, "CHF": 0.90, "CNY": 7.24, "HKD": 7.82, "SGD": 1.34,
        "INR": 83.5, "KRW": 1325.0, "NZD": 1.64, "SEK": 10.5, "NOK": 10.6,
        "DKK": 6.88, "MXN": 17.2, "BRL": 4.97, "ZAR": 18.7, "THB": 35.1,
        "MYR": 4.72, "IDR": 15700.0, "PHP": 56.4, "PLN": 3.98, "CZK": 23.1,
        "HUF": 356.0, "ILS": 3.74, "TRY": 32.1, "RON": 4.57, "BGN": 1.80,
        "ISK": 138.0, "TWD": 32.5, "AED": 3.67, "SAR": 3.75, "QAR": 3.64,
    }
    base_vs_usd = usd_rates.get(base, 1.0)
    return {code: val / base_vs_usd for code, val in usd_rates.items() if code != base}


def convert(amount: float, from_currency: str, to_currency: str, rates: dict[str, float]) -> float:
    """Convert amount using a rates dict (all relative to a common base)."""
    if from_currency == to_currency:
        return amount
    rate = rates.get(to_currency)
    if rate is None:
        raise ValueError(f"No rate available for {to_currency}")
    return amount * rate
