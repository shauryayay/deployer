import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile

from app.config import settings
from app.models import Framework, ModelStatus, ModelUploadResponse
from app.services import builder, detector, registry

router = APIRouter(prefix="/models", tags=["models"])


def _build_in_background(model_id: str, model_path: Path, framework: Framework, port: int):
    """Run the container build in a background thread."""
    try:
        registry.update_model_status(model_id, ModelStatus.BUILDING)
        builder.build_model_container(model_id, model_path, framework, port)
        registry.update_model_status(model_id, ModelStatus.READY, port=port)
    except Exception as e:
        registry.update_model_status(model_id, ModelStatus.FAILED, error=str(e))


@router.post("/", response_model=ModelUploadResponse, status_code=201)
async def upload_model(file: UploadFile, background_tasks: BackgroundTasks):
    """Upload a trained model file. Supported: .pkl, .joblib, .pt, .pth, .h5, .keras"""
    if file.filename is None:
        raise HTTPException(status_code=400, detail="Filename is required")

    model_id = str(uuid.uuid4())[:8]
    model_dir = settings.models_dir / model_id
    model_dir.mkdir(parents=True, exist_ok=True)
    model_path = model_dir / file.filename

    with model_path.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    try:
        framework = detector.detect_framework(model_path)
    except ValueError as e:
        shutil.rmtree(model_dir)
        raise HTTPException(status_code=400, detail=str(e))

    port = registry.allocate_port()
    model_info = registry.register_model(model_id, file.filename, framework)

    background_tasks.add_task(_build_in_background, model_id, model_path, framework, port)

    return ModelUploadResponse(
        id=model_id,
        name=file.filename,
        framework=framework,
        status=ModelStatus.BUILDING,
        message=f"Model accepted. Building container on port {port}...",
    )


@router.get("/")
async def list_models():
    """List all registered models and their statuses."""
    return registry.list_models()


@router.get("/{model_id}")
async def get_model(model_id: str):
    """Get details of a specific model."""
    model = registry.get_model(model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Model not found")
    return model


@router.delete("/{model_id}", status_code=204)
async def delete_model(model_id: str):
    """Stop a model's container and remove it from the registry."""
    model = registry.get_model(model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Model not found")
    builder.stop_model_container(model_id)
    registry.delete_model(model_id)
    model_dir = settings.models_dir / model_id
    if model_dir.exists():
        shutil.rmtree(model_dir)
