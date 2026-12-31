import asyncio

from fastapi import BackgroundTasks, FastAPI
from fastapi.testclient import TestClient
from prometheus_client import CollectorRegistry

from prometheus_fastapi_instrumentator import Instrumentator


def test_latency_excludes_background_task_duration():
    """Tests that background tasks do not count towards the request latency."""

    app = FastAPI()
    registry = CollectorRegistry()
    task_executed = False

    async def background_task() -> None:
        nonlocal task_executed
        await asyncio.sleep(1)
        task_executed = True

    @app.get("/")
    async def root(background_tasks: BackgroundTasks):
        background_tasks.add_task(background_task)
        return "ok"

    Instrumentator(registry=registry).instrument(app)

    response = TestClient(app).get("/")
    assert response.status_code == 200
    assert task_executed

    labels = {"handler": "/", "method": "GET"}
    assert (
        registry.get_sample_value("http_request_duration_seconds_count", labels) == 1
    )
    duration = registry.get_sample_value("http_request_duration_seconds_sum", labels)
    assert duration < 0.8
