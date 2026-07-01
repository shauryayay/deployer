# Deployer — ML Model Serving Platform

A lightweight platform where you upload a trained ML model (scikit-learn, PyTorch, or TensorFlow) and it auto-generates a containerized FastAPI inference endpoint with health checks, input validation, and basic monitoring.

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                   Control Plane                       │
│                                                       │
│  ┌──────────┐    ┌───────┐    ┌──────────────────┐  │
│  │ FastAPI  │───▶│ Redis │◀───│ Background Worker│  │
│  │   API    │    │ Queue │    │  (job processor) │  │
│  └──────────┘    └───────┘    └──────────────────┘  │
└───────────────────────┬──────────────────────────────┘
                        │ routes predictions to
        ┌───────────────┼───────────────┐
        ▼               ▼               ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│  Model A     │ │  Model B     │ │  Model C     │
│  Container   │ │  Container   │ │  Container   │
│  (sklearn)   │ │  (pytorch)   │ │  (tensorflow)│
│  :9000       │ │  :9001       │ │  :9002       │
└──────────────┘ └──────────────┘ └──────────────┘
```

## Features

- **Auto-framework detection** — Upload `.pkl`, `.joblib`, `.pt`, `.pth`, `.h5`, or `.keras` files and the platform detects sklearn/PyTorch/TensorFlow automatically
- **Per-model containerization** — Each model runs in its own isolated Docker container with a dedicated FastAPI server
- **Async inference queue** — Predictions are queued via Redis and processed asynchronously; poll for results by job ID
- **Health checks & metrics** — Every model container exposes `/health`, `/ready`, and `/metrics` endpoints
- **Input validation** — Pydantic-enforced request schemas at both the control plane and model container level

## Tech Stack

- Python 3.11, FastAPI, Uvicorn
- Redis (async job queue + result store)
- Docker SDK for Python (programmatic container builds)
- Jinja2 (templated Dockerfiles and serving code)
- Pydantic v2 (request/response validation)

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.11+

### Run with Docker Compose

```bash
docker compose up --build
```

The control plane is available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

### Run locally (development)

```bash
# Start Redis
docker run -d -p 6379:6379 redis:7-alpine

# Install dependencies
pip install -r requirements.txt

# Start the control plane
uvicorn app.main:app --reload
```

## API Usage

### 1. Upload a model

```bash
# Train and save a model first (example with sklearn)
python -c "
from sklearn.ensemble import RandomForestClassifier
import joblib
model = RandomForestClassifier().fit([[1,2],[3,4],[5,6]], [0,1,0])
joblib.dump(model, 'my_model.pkl')
"

# Upload it
curl -X POST http://localhost:8000/models/ \
  -F "file=@my_model.pkl"
```

Response:
```json
{
  "id": "a1b2c3d4",
  "name": "my_model.pkl",
  "framework": "sklearn",
  "status": "building",
  "message": "Model accepted. Building container on port 9000..."
}
```

### 2. Check model status

```bash
curl http://localhost:8000/models/a1b2c3d4
```

Wait until `"status": "ready"`.

### 3. Submit a prediction

```bash
curl -X POST http://localhost:8000/models/a1b2c3d4/predict \
  -H "Content-Type: application/json" \
  -d '{"input": [[1.0, 2.0], [3.0, 4.0]]}'
```

Response:
```json
{
  "job_id": "uuid-here",
  "status": "queued",
  "message": "Prediction queued. Poll GET /jobs/{job_id} for results."
}
```

### 4. Poll for results

```bash
curl http://localhost:8000/jobs/{job_id}
```

Response (when complete):
```json
{
  "job_id": "uuid-here",
  "model_id": "a1b2c3d4",
  "status": "completed",
  "result": {"predictions": [0, 1]},
  "created_at": "2024-01-01T00:00:00",
  "completed_at": "2024-01-01T00:00:01"
}
```

### 5. List all models

```bash
curl http://localhost:8000/models/
```

### 6. Delete a model

```bash
curl -X DELETE http://localhost:8000/models/a1b2c3d4
```

## Project Structure

```
deployer/
├── app/
│   ├── main.py              # Control plane FastAPI app + worker startup
│   ├── config.py            # Settings (Redis URL, storage path, ports)
│   ├── models.py            # Pydantic schemas
│   ├── worker.py            # Background job processor
│   ├── routers/
│   │   ├── upload.py        # POST /models — upload + build
│   │   ├── predict.py       # POST /models/{id}/predict — enqueue
│   │   └── jobs.py          # GET /jobs/{id} — poll results
│   └── services/
│       ├── registry.py      # Model metadata store
│       ├── detector.py      # Framework auto-detection
│       ├── builder.py       # Dockerfile generation + build
│       └── queue.py         # Redis queue operations
├── templates/
│   ├── Dockerfile.jinja     # Per-model Dockerfile template
│   └── serve.py.jinja       # Per-model FastAPI server template
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

## How It Works

1. **Upload** — You POST a model file. The detector inspects the file extension and magic bytes to identify the framework.
2. **Build** — A background task renders Jinja2 templates into a custom Dockerfile and serving script for that specific framework, then builds and starts a Docker container.
3. **Predict** — Prediction requests are validated and pushed onto a Redis queue. A background worker picks them up, forwards to the model container's `/predict` endpoint, and stores results back in Redis.
4. **Poll** — Clients poll `/jobs/{id}` until the status flips to `completed` (or `failed`).
