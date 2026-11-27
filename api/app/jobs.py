"""Run each analysis in the background and keep its status in memory.

    job = create()             -> Job(status="running", progress=0)
    run(job.id, fn, *args)     -> calls fn(*args, progress=...) and stores the result or error
    get(job_id)                -> the Job, or None

Downloading ~100 price histories can take 10-30 seconds, so the API returns a job id
straight away and the browser polls GET /api/jobs/{id}. Jobs live in a dict: they
are lost on restart and not shared between processes, which is fine for one server.
"""

import logging
import threading
import uuid
from datetime import UTC, datetime, timedelta

from app.schemas import Job

log = logging.getLogger(__name__)

KEEP_JOBS_FOR = timedelta(hours=1)

_jobs: dict[str, Job] = {}
_lock = threading.Lock()  # jobs are updated from background threads


def create() -> Job:
    now = datetime.now(UTC)
    job = Job(id=str(uuid.uuid4()), status="running", progress=0, step="Queued", created_at=now)
    with _lock:
        for old_id in [i for i, j in _jobs.items() if now - j.created_at > KEEP_JOBS_FOR]:
            del _jobs[old_id]
        _jobs[job.id] = job
    return job


def get(job_id: str) -> Job | None:
    with _lock:
        return _jobs.get(job_id)


def run(job_id: str, fn, *args) -> None:
    """Meant to be called from a background thread (FastAPI BackgroundTasks does this)."""

    def progress(pct: int, step: str) -> None:
        _update(job_id, progress=pct, step=step)

    try:
        result = fn(*args, progress=progress)
        _update(job_id, status="done", progress=100, step="Done", result=result)
    except Exception as exc:
        log.exception("Job %s failed", job_id)
        _update(job_id, status="failed", step="Failed", error=str(exc))


def _update(job_id: str, **fields) -> None:
    with _lock:
        job = _jobs.get(job_id)
        if job is not None:
            _jobs[job_id] = job.model_copy(update=fields)
