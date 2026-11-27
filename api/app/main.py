"""HTTP API. Three endpoints:

    GET  /api/health          -> {"status": "ok"}
    POST /api/analyze         CSV upload + settings -> {"job_id": ...}
    GET  /api/jobs/{job_id}   -> Job (status, progress, and the Result when done)

The analysis itself lives in pipeline.py.
"""

import logging

from fastapi import BackgroundTasks, FastAPI, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app import jobs, pipeline
from app.config import settings
from app.portfolio import parse_csv
from app.schemas import Job, RiskProfile

logging.basicConfig(level=settings.LOG_LEVEL, format="%(asctime)s %(levelname)s %(message)s")

app = FastAPI(title="PortfolioML", description="Educational NSE/BSE stock screener. Not advice.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "demo_mode": settings.DEMO_MODE, "llm_enabled": settings.LLM_ENABLED}


@app.post("/api/analyze")
def analyze(
    background: BackgroundTasks,
    portfolio: UploadFile,
    budget: float = Form(gt=0, description="Cash to invest in new picks, in ₹"),
    num_picks: int = Form(5, ge=1, le=20),
    risk_profile: RiskProfile = Form("balanced"),
    use_claude: bool = Form(False),
) -> dict:
    raw = portfolio.file.read(settings.MAX_UPLOAD_BYTES + 1)
    if len(raw) > settings.MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"File is larger than {settings.MAX_UPLOAD_BYTES:,} bytes.")
    try:
        holdings = parse_csv(raw)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    job = jobs.create()
    background.add_task(
        jobs.run,
        job.id,
        pipeline.analyze,
        holdings,
        budget,
        num_picks,
        risk_profile,
        use_claude and settings.LLM_ENABLED,
    )
    return {"job_id": job.id}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> Job:
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found. It may have expired.")
    return job
