"""Background worker that dequeues prediction jobs and routes them to model containers."""

import asyncio
import json
import logging

import httpx

from app.config import settings
from app.models import JobStatus
from app.services import queue, registry

logger = logging.getLogger(__name__)


async def process_job(job_id: str) -> None:
    """Forward a prediction request to the appropriate model container."""
    job_data = await queue.get_job(job_id)
    if job_data is None:
        logger.error(f"Job {job_id} not found in Redis")
        return

    model_id = job_data["model_id"]
    input_data = json.loads(job_data["input"])

    model = registry.get_model(model_id)
    if model is None or model.container_port is None:
        await queue.update_job(
            job_id, JobStatus.FAILED, error=f"Model '{model_id}' not available"
        )
        return

    await queue.update_job(job_id, JobStatus.PROCESSING)

    url = f"http://localhost:{model.container_port}/predict"

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json={"input": input_data})
            response.raise_for_status()
            result = response.json()
            await queue.update_job(
                job_id, JobStatus.COMPLETED, result=json.dumps(result)
            )
    except httpx.HTTPStatusError as e:
        await queue.update_job(
            job_id, JobStatus.FAILED, error=f"Model returned {e.response.status_code}: {e.response.text}"
        )
    except Exception as e:
        await queue.update_job(job_id, JobStatus.FAILED, error=str(e))


async def run_worker() -> None:
    """Main worker loop: continuously dequeue and process jobs."""
    logger.info("Worker started — polling for jobs...")
    while True:
        try:
            job_id = await queue.dequeue_job()
            if job_id is not None:
                logger.info(f"Processing job {job_id}")
                await process_job(job_id)
            else:
                await asyncio.sleep(settings.worker_poll_interval)
        except Exception as e:
            logger.error(f"Worker error: {e}")
            await asyncio.sleep(1.0)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_worker())
