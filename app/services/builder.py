import shutil
import tempfile
from pathlib import Path

import docker
from jinja2 import Environment, FileSystemLoader

from app.config import settings
from app.models import Framework

TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates"
_jinja_env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)))


def build_model_container(
    model_id: str,
    model_path: Path,
    framework: Framework,
    port: int,
) -> str:
    """Generate Dockerfile + serve.py from templates, build the image, and run it."""
    build_dir = Path(tempfile.mkdtemp(prefix=f"deployer-{model_id}-"))

    try:
        _render_templates(build_dir, model_id, framework)
        shutil.copy2(model_path, build_dir / "model_file")

        image_tag = f"deployer-model-{model_id}:latest"
        container_name = f"deployer-{model_id}"

        client = docker.from_env()

        client.images.build(path=str(build_dir), tag=image_tag, rm=True)

        _remove_existing_container(client, container_name)

        container = client.containers.run(
            image_tag,
            name=container_name,
            ports={"8000/tcp": port},
            detach=True,
            network=settings.docker_network,
        )
        return container.id

    finally:
        shutil.rmtree(build_dir, ignore_errors=True)


def stop_model_container(model_id: str) -> None:
    """Stop and remove a model's container."""
    client = docker.from_env()
    _remove_existing_container(client, f"deployer-{model_id}")


def _render_templates(build_dir: Path, model_name: str, framework: Framework) -> None:
    """Render Jinja templates into the build directory."""
    dockerfile_tmpl = _jinja_env.get_template("Dockerfile.jinja")
    serve_tmpl = _jinja_env.get_template("serve.py.jinja")

    dockerfile_content = dockerfile_tmpl.render(framework=framework.value)
    serve_content = serve_tmpl.render(
        model_name=model_name, framework=framework.value
    )

    (build_dir / "Dockerfile").write_text(dockerfile_content)
    (build_dir / "serve.py").write_text(serve_content)


def _remove_existing_container(client: docker.DockerClient, name: str) -> None:
    """Remove a container if it already exists."""
    try:
        existing = client.containers.get(name)
        existing.stop(timeout=5)
        existing.remove()
    except docker.errors.NotFound:
        pass
