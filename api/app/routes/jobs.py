from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.models.schemas import ErrorBody, ErrorResponse, JobRecord
from app.services import job_store

router = APIRouter(tags=["jobs"])


@router.get(
    "/jobs/{job_id}",
    summary="Poll analysis job status",
    description="Returns job status and result when completed. Poll every 2 seconds.",
)
async def get_job(job_id: str) -> JSONResponse:
    job = job_store.get_job(job_id)

    if job is None:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error=ErrorBody(
                    code="JOB_NOT_FOUND",
                    message=f"Job '{job_id}' not found. It may have expired.",
                )
            ).model_dump(),
        )

    return JSONResponse(
        status_code=200,
        content=job.model_dump(mode="json"),
    )
