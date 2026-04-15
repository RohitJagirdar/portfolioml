from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from pathlib import Path

import yaml

from app.models.schemas import DisclosureSnippet

logger = logging.getLogger(__name__)

_YAML_PATH = Path(__file__).parent.parent / "disclosures" / "by_country.yaml"

_global_snippet: DisclosureSnippet | None = None
_by_country: dict[str, dict] = {}


def load_disclosures() -> None:
    """Load disclosure YAML and validate reviewed dates. Called at startup."""
    global _global_snippet, _by_country

    with _YAML_PATH.open("r", encoding="utf-8") as fh:
        raw: dict = yaml.safe_load(fh)

    today = date.today()
    warn_threshold_days = 365

    global_data = raw.get("global", {})
    _global_snippet = DisclosureSnippet(
        id="global",
        text=global_data.get("text", "").strip(),
    )
    _check_reviewed(global_data, "global", today, warn_threshold_days)

    _by_country.clear()
    for key, val in raw.items():
        if key == "global":
            continue
        _by_country[key] = val
        _check_reviewed(val, key, today, warn_threshold_days)

    logger.info("Loaded disclosures for regions: global + %s", list(_by_country.keys()))


def _check_reviewed(entry: dict, key: str, today: date, threshold_days: int) -> None:
    reviewed_str = entry.get("reviewed_date")
    if not reviewed_str:
        logger.warning("Disclosure '%s' has no reviewed_date — please review.", key)
        return
    try:
        reviewed = date.fromisoformat(str(reviewed_str))
        age_days = (today - reviewed).days
        if age_days > threshold_days:
            logger.warning(
                "Disclosure '%s' was last reviewed %d days ago (reviewed_date=%s). "
                "Please update before next deployment.",
                key,
                age_days,
                reviewed_str,
            )
    except ValueError:
        logger.warning("Disclosure '%s' has unparseable reviewed_date: %s", key, reviewed_str)


def resolve_disclosures(viewer_country_code: str | None) -> list[DisclosureSnippet]:
    """Return applicable disclosure snippets for the given viewer country."""
    if _global_snippet is None:
        # Lazy load if not done at startup
        load_disclosures()

    snippets: list[DisclosureSnippet] = [_global_snippet]  # type: ignore[list-item]

    if viewer_country_code:
        code = viewer_country_code.upper()
        if code in _by_country:
            entry = _by_country[code]
            snippets.append(
                DisclosureSnippet(id=code, text=entry.get("text", "").strip())
            )
        else:
            # Try EU fallback for European country codes not individually listed
            eu_codes = {
                "AT", "BE", "BG", "CY", "CZ", "DK", "EE", "FI", "FR", "GR",
                "HR", "HU", "IE", "IT", "LT", "LU", "LV", "MT", "NL", "PL",
                "PT", "RO", "SE", "SI", "SK", "DE", "ES",
            }
            if code in eu_codes and "EU" in _by_country:
                entry = _by_country["EU"]
                snippets.append(
                    DisclosureSnippet(id="EU", text=entry.get("text", "").strip())
                )

    return snippets
