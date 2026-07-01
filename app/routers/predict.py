from fastapi import APIRouter, HTTPException

from app.models import JobStatus, ModelStatus, PredictRequest, PredictResponse
from app.services import queue, registry

router = APIRouter(tags=["inference"])


@router.post("/models/{model_id}/predict", response_model=PredictResponse)
async def predict(model_id: str, request: PredictRequest):
    """Submit a prediction request. Returns a job ID to poll for results."""
    model = registry.get_model(model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Model not found")
    if model.status != ModelStatus.READY:
        raise HTTPException(
            status_code=409,
            detail=f"Model is not ready (current status: {model.status.value})",
        )

    job_id = await queue.enqueue_prediction(model_id, request.input)

    return PredictResponse(
        job_id=job_id,
        status=JobStatus.QUEUED,
        message="Prediction queued. Poll GET /jobs/{job_id} for results.",
    )
