from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.services.fx_service import CURRENCIES, get_rates

router = APIRouter(tags=["fx"])


@router.get("/fx/currencies")
async def list_currencies() -> dict:
    """Return metadata for all supported currencies."""
    return {"currencies": CURRENCIES}


@router.get("/fx/rates")
async def fx_rates(base: str = Query(default="USD", description="Base currency code")) -> dict:
    """
    Return live exchange rates for all supported currencies relative to `base`.
    Rates are cached for 1 hour; sourced from ECB via frankfurter.app.
    """
    base = base.upper()
    if base not in CURRENCIES:
        raise HTTPException(
            status_code=400,
            detail={"error": {"code": "INVALID_CURRENCY", "message": f"Unsupported currency: {base}. See /fx/currencies for valid codes.", "details": []}},
        )
    try:
        rates = await get_rates(base)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": {"code": "FX_FETCH_ERROR", "message": f"Could not fetch exchange rates: {exc}", "details": []}},
        )
    return {"base": base, "rates": rates}
