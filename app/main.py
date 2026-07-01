"""Deployer — ML Model Serving Platform control plane."""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.models import HealthResponse
from app.routers import jobs, predict, upload
from app.services import queue, registry
from app.worker import run_worker

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start the background inference worker on startup."""
    logging.basicConfig(level=logging.INFO)
    worker_task = asyncio.create_task(run_worker())
    logger.info("Deployer control plane started")
    yield
    worker_task.cancel()
    try:
        await worker_task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="Deployer",
    description="Upload trained ML models and get containerized inference endpoints automatically.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(upload.router)
app.include_router(predict.router)
app.include_router(jobs.router)


@app.get("/", tags=["health"])
async def root():
    return {"service": "deployer", "docs": "/docs"}


@app.get("/health", response_model=HealthResponse, tags=["health"])
async def health():
    models = registry.list_models()
    redis_ok = await queue.ping_redis()
    return HealthResponse(
        status="healthy" if redis_ok else "degraded",
        models_deployed=len([m for m in models if m.status.value == "ready"]),
        redis_connected=redis_ok,
    )
