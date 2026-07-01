from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    app_name: str = "Deployer"
    redis_url: str = "redis://localhost:6379"
    models_dir: Path = Path("models_store")
    docker_network: str = "deployer-net"
    base_port: int = 9000
    worker_poll_interval: float = 0.5

    model_config = {"env_prefix": "DEPLOYER_"}


settings = Settings()
settings.models_dir.mkdir(parents=True, exist_ok=True)
