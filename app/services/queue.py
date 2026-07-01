import json
import uuid
from datetime import datetime

import redis.asyncio as aioredis

from app.config import settings
from app.models import JobStatus

JOBS_QUEUE = "deployer:jobs:pending"
JOB_PREFIX = "deployer:job:"

_redis: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    """Lazy-init a shared async Redis connection."""
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _redis


async def enqueue_prediction(model_id: str, input_data: list[list[float]]) -> str:
    """Create a job, store its metadata, and push it onto the queue."""
    r = await get_redis()
    job_id = str(uuid.uuid4())

    job_data = {
        "job_id": job_id,
        "model_id": model_id,
        "input": json.dumps(input_data),
        "status": JobStatus.QUEUED.value,
        "created_at": datetime.utcnow().isoformat(),
        "completed_at": "",
        "result": "",
        "error": "",
    }

    await r.hset(f"{JOB_PREFIX}{job_id}", mapping=job_data)
    await r.lpush(JOBS_QUEUE, job_id)
    return job_id


async def get_job(job_id: str) -> dict | None:
    """Retrieve a job's full data from Redis."""
    r = await get_redis()
    data = await r.hgetall(f"{JOB_PREFIX}{job_id}")
    return data if data else None


async def update_job(
    job_id: str,
    status: JobStatus,
    result: str | None = None,
    error: str | None = None,
) -> None:
    """Update a job's status and optionally its result/error."""
    r = await get_redis()
    updates: dict = {"status": status.value}
    if result is not None:
        updates["result"] = result
    if error is not None:
        updates["error"] = error
    if status in (JobStatus.COMPLETED, JobStatus.FAILED):
        updates["completed_at"] = datetime.utcnow().isoformat()
    await r.hset(f"{JOB_PREFIX}{job_id}", mapping=updates)


async def dequeue_job() -> str | None:
    """Pop the next job ID from the queue (blocking pop with 1s timeout)."""
    r = await get_redis()
    result = await r.brpop(JOBS_QUEUE, timeout=1)
    if result is None:
        return None
    return result[1]


async def ping_redis() -> bool:
    """Check Redis connectivity."""
    try:
        r = await get_redis()
        return await r.ping()
    except Exception:
        return False
