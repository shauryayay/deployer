import json
from datetime import datetime

from fastapi import APIRouter, HTTPException

from app.models import JobResult, JobStatus
from app.services import queue

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}", response_model=JobResult)
async def get_job_status(job_id: str):
    """Poll a prediction job's status and result."""
    job_data = await queue.get_job(job_id)
    if job_data is None:
        raise HTTPException(status_code=404, detail="Job not found")

    result = None
    if job_data.get("result"):
        result = json.loads(job_data["result"])

    return JobResult(
        job_id=job_data["job_id"],
        model_id=job_data["model_id"],
        status=JobStatus(job_data["status"]),
        result=result,
        error=job_data.get("error") or None,
        created_at=datetime.fromisoformat(job_data["created_at"]),
        completed_at=(
            datetime.fromisoformat(job_data["completed_at"])
            if job_data.get("completed_at")
            else None
        ),
    )
