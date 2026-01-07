"""Jobs API routes for async operations."""

import uuid
from typing import Dict

from fastapi import APIRouter, HTTPException

from semitree.ui.backend.schemas import SearchJobRequest, JobStatus

router = APIRouter()

# In-memory job storage (would use Redis or similar in production)
_jobs: Dict[str, JobStatus] = {}


@router.post("/search", response_model=JobStatus)
def start_search_job(request: SearchJobRequest):
    """Start an async search job, returns job_id."""
    job_id = str(uuid.uuid4())

    # Create pending job
    job = JobStatus(
        job_id=job_id,
        status="pending",
        result=None,
        error=None,
    )
    _jobs[job_id] = job

    # TODO: Actually start background task
    # For now, just mark as pending

    return job


@router.get("/{job_id}", response_model=JobStatus)
def get_job_status(job_id: str):
    """Poll job status (pending/running/done/error)."""
    if job_id not in _jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    return _jobs[job_id]
