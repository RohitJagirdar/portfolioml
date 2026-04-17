from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException, RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.models.schemas import ErrorBody, ErrorResponse

# Configure logging early
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup / shutdown lifecycle."""
    # Ensure data directory exists
    try:
        settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
        (settings.DATA_DIR / "ohlcv_cache").mkdir(parents=True, exist_ok=True)
        logger.info("Data directory ready: %s", settings.DATA_DIR)
    except Exception as exc:
        logger.warning("Could not create data directory: %s", exc)

    # Load listing cache from disk
    try:
        from app.services.listing_resolver import load_listing_cache
        load_listing_cache()
    except Exception as exc:
        logger.warning("Failed to load listing cache at startup: %s", exc)

    # Load disclosures (validates YAML at startup)
    try:
        from app.services.disclosures import load_disclosures
        load_disclosures()
        logger.info("Disclosures loaded successfully.")
    except Exception as exc:
        logger.warning("Failed to pre-load disclosures: %s", exc)

    logger.info(
        "PortfolioML API starting up (DEMO_MODE=%s, LLM_ENABLED=%s)",
        settings.DEMO_MODE,
        settings.LLM_ENABLED,
    )

    yield  # App is running

    logger.info("PortfolioML API shutting down.")


app = FastAPI(
    title="PortfolioML API",
    description=(
        "Educational stock portfolio analysis. "
        "Not financial advice. For research purposes only."
    ),
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request-ID middleware ────────────────────────────────────────────────────
@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


# ── Global exception handlers ────────────────────────────────────────────────
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Re-wrap HTTPException so the body is always {error: {...}} not {detail: ...}."""
    detail = exc.detail
    if isinstance(detail, dict) and "error" in detail:
        content = detail  # already in our envelope
    else:
        content = ErrorResponse(
            error=ErrorBody(code=str(exc.status_code), message=str(detail))
        ).model_dump()
    return JSONResponse(status_code=exc.status_code, content=content)


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception on %s %s", request.method, request.url)
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error=ErrorBody(
                code="INTERNAL_ERROR",
                message="An unexpected error occurred. Please try again.",
            )
        ).model_dump(),
    )


# ── Routers ──────────────────────────────────────────────────────────────────
from app.routes import health, analyze, jobs, fx  # noqa: E402 — after app creation

app.include_router(health.router, prefix="/api/v1")
app.include_router(analyze.router, prefix="/api/v1")
app.include_router(jobs.router, prefix="/api/v1")
app.include_router(fx.router, prefix="/api/v1")

# NOTE: Rate limiting is not implemented in v1.
# For public deployments add slowapi middleware or an nginx rate-limit layer.
