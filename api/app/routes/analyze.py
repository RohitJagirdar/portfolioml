from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from app.config import settings
from app.models.schemas import ErrorBody, ErrorResponse, SubmitJobResponse
from app.services import job_store
from app.services.portfolio_parser import parse_portfolio_csv

logger = logging.getLogger(__name__)

router = APIRouter(tags=["analysis"])


@router.post(
    "/analyze",
    response_model=SubmitJobResponse,
    summary="Submit portfolio for analysis",
    description=(
        "Upload a CSV portfolio and analysis parameters. Returns a job_id immediately. "
        "Poll GET /jobs/{job_id} for results. "
        "Educational use only — not financial advice."
    ),
)
async def analyze(
    portfolio: UploadFile = File(..., description="Portfolio CSV (max 1MB, 500 rows)"),
    budget: float = Form(..., gt=0, description="Investment budget in native currency"),
    num_stocks: int = Form(..., ge=1, le=500, description="Target portfolio size"),
    num_recommendations: int = Form(..., ge=1, le=100, description="Number of recommendations"),
    horizons: str = Form(default="1m,6m,1y,5y", description="Comma-separated forecast horizons"),
    use_llm_reasons: bool = Form(default=False),
    viewer_country_code: str | None = Form(default=None),
    viewer_country_source: str = Form(default="unspecified"),
    risk_profile: str = Form(default="balanced"),
    new_names_only: bool = Form(default=True),
) -> SubmitJobResponse:

    # ── Validate file ────────────────────────────────────────────────────────
    content_type = portfolio.content_type or ""
    filename = portfolio.filename or ""
    if not (
        content_type in ("text/csv", "application/csv", "application/octet-stream")
        or filename.lower().endswith(".csv")
    ):
        raise HTTPException(
            status_code=400,
            detail=ErrorResponse(
                error=ErrorBody(
                    code="INVALID_CSV",
                    message=f"File must be a CSV. Got content-type: {content_type!r}",
                )
            ).model_dump(),
        )

    raw_bytes = await portfolio.read()

    if len(raw_bytes) > settings.MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=ErrorResponse(
                error=ErrorBody(
                    code="FILE_TOO_LARGE",
                    message=(
                        f"File size {len(raw_bytes):,} bytes exceeds the "
                        f"{settings.MAX_UPLOAD_BYTES:,} byte limit."
                    ),
                )
            ).model_dump(),
        )

    # ── Validate CSV is parseable ────────────────────────────────────────────
    try:
        parse_portfolio_csv(raw_bytes)  # dry-run validation; re-run in pipeline
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=ErrorResponse(
                error=ErrorBody(code="INVALID_CSV", message=str(exc))
            ).model_dump(),
        )

    # ── Validate parameters ──────────────────────────────────────────────────
    if num_recommendations > num_stocks:
        raise HTTPException(
            status_code=422,
            detail=ErrorResponse(
                error=ErrorBody(
                    code="INVALID_REQUEST",
                    message=(
                        f"num_recommendations ({num_recommendations}) cannot exceed "
                        f"num_stocks ({num_stocks})."
                    ),
                )
            ).model_dump(),
        )

    valid_risk = {"conservative", "balanced", "aggressive"}
    if risk_profile not in valid_risk:
        raise HTTPException(
            status_code=422,
            detail=ErrorResponse(
                error=ErrorBody(
                    code="INVALID_REQUEST",
                    message=f"risk_profile must be one of {sorted(valid_risk)}.",
                )
            ).model_dump(),
        )

    # Parse horizons
    horizon_list = [h.strip() for h in horizons.split(",") if h.strip()]
    valid_horizons = {"1m", "6m", "1y", "5y"}
    unknown = set(horizon_list) - valid_horizons
    if unknown:
        raise HTTPException(
            status_code=422,
            detail=ErrorResponse(
                error=ErrorBody(
                    code="INVALID_REQUEST",
                    message=f"Unknown horizon(s): {sorted(unknown)}. Valid: {sorted(valid_horizons)}",
                )
            ).model_dump(),
        )
    if not horizon_list:
        horizon_list = ["1m", "6m", "1y", "5y"]

    # ── Create job + kick off background task ─────────────────────────────────
    job_id = job_store.create_job()

    params = {
        "csv_bytes": raw_bytes,
        "budget": budget,
        "num_stocks": num_stocks,
        "num_recommendations": num_recommendations,
        "horizons": horizon_list,
        "use_llm_reasons": use_llm_reasons and settings.LLM_ENABLED,
        "viewer_country_code": viewer_country_code or None,
        "viewer_country_source": viewer_country_source,
        "risk_profile": risk_profile,
        "new_names_only": new_names_only,
    }

    # Fire-and-forget background task
    asyncio.create_task(job_store.run_pipeline(job_id, params))

    logger.info(
        "Job %s created: budget=%.0f, num_recs=%d, risk=%s, horizons=%s",
        job_id,
        budget,
        num_recommendations,
        risk_profile,
        horizon_list,
    )

    return SubmitJobResponse(job_id=job_id, status="pending")
