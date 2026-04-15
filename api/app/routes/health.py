from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.config import settings

router = APIRouter(tags=["health"])


@router.get("/health", summary="Liveness check")
async def health() -> dict:
    return {"status": "ok", "version": "0.1.0"}


@router.get("/ready", summary="Readiness check")
async def ready() -> JSONResponse:
    """
    Check whether the service is ready to handle requests.

    Returns:
        - data_dir: whether the data directory is writable
        - listing_cache: whether the listing cache file exists and is readable
    """
    checks: dict[str, bool] = {}

    # Check data dir is writable
    try:
        test_file = settings.DATA_DIR / ".write_check"
        test_file.parent.mkdir(parents=True, exist_ok=True)
        test_file.write_text("ok")
        test_file.unlink()
        checks["data_dir"] = True
    except Exception:
        checks["data_dir"] = False

    # Check listing cache file exists (fixture or live)
    from app.services.listing_resolver import _cache_path
    checks["listing_cache"] = _cache_path().exists()

    ready = all(checks.values())
    return JSONResponse(
        status_code=200 if ready else 503,
        content={"ready": ready, "checks": checks},
    )
