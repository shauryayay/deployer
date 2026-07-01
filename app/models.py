from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Framework(str, Enum):
    SKLEARN = "sklearn"
    PYTORCH = "pytorch"
    TENSORFLOW = "tensorflow"


class ModelStatus(str, Enum):
    UPLOADING = "uploading"
    BUILDING = "building"
    READY = "ready"
    FAILED = "failed"


class JobStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ModelInfo(BaseModel):
    id: str
    name: str
    framework: Framework
    status: ModelStatus
    container_port: int | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    error: str | None = None


class ModelUploadResponse(BaseModel):
    id: str
    name: str
    framework: Framework
    status: ModelStatus
    message: str


class PredictRequest(BaseModel):
    input: list[list[float]] = Field(
        ..., description="2D array of input features — each inner list is one sample"
    )


class PredictResponse(BaseModel):
    job_id: str
    status: JobStatus
    message: str


class JobResult(BaseModel):
    job_id: str
    model_id: str
    status: JobStatus
    result: Any | None = None
    error: str | None = None
    created_at: datetime
    completed_at: datetime | None = None


class HealthResponse(BaseModel):
    status: str
    models_deployed: int
    redis_connected: bool
