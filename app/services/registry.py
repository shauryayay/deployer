import json
from datetime import datetime
from pathlib import Path
from threading import Lock

from app.config import settings
from app.models import Framework, ModelInfo, ModelStatus

_REGISTRY_FILE = settings.models_dir / "registry.json"
_lock = Lock()


def _load_registry() -> dict[str, dict]:
    if not _REGISTRY_FILE.exists():
        return {}
    return json.loads(_REGISTRY_FILE.read_text())


def _save_registry(data: dict[str, dict]) -> None:
    _REGISTRY_FILE.write_text(json.dumps(data, indent=2, default=str))


def register_model(
    model_id: str, name: str, framework: Framework
) -> ModelInfo:
    """Register a new model with status UPLOADING."""
    info = ModelInfo(
        id=model_id,
        name=name,
        framework=framework,
        status=ModelStatus.UPLOADING,
    )
    with _lock:
        registry = _load_registry()
        registry[model_id] = info.model_dump(mode="json")
        _save_registry(registry)
    return info


def update_model_status(
    model_id: str,
    status: ModelStatus,
    port: int | None = None,
    error: str | None = None,
) -> ModelInfo:
    """Update a model's status and optionally its port or error."""
    with _lock:
        registry = _load_registry()
        if model_id not in registry:
            raise KeyError(f"Model '{model_id}' not found in registry")
        entry = registry[model_id]
        entry["status"] = status.value
        if port is not None:
            entry["container_port"] = port
        if error is not None:
            entry["error"] = error
        _save_registry(registry)
    return ModelInfo(**entry)


def get_model(model_id: str) -> ModelInfo | None:
    """Get a model's info by ID."""
    registry = _load_registry()
    entry = registry.get(model_id)
    if entry is None:
        return None
    return ModelInfo(**entry)


def list_models() -> list[ModelInfo]:
    """List all registered models."""
    registry = _load_registry()
    return [ModelInfo(**entry) for entry in registry.values()]


def allocate_port() -> int:
    """Find the next available port for a model container."""
    registry = _load_registry()
    used_ports = {
        entry["container_port"]
        for entry in registry.values()
        if entry.get("container_port") is not None
    }
    port = settings.base_port
    while port in used_ports:
        port += 1
    return port


def delete_model(model_id: str) -> None:
    """Remove a model from the registry."""
    with _lock:
        registry = _load_registry()
        registry.pop(model_id, None)
        _save_registry(registry)
