"""API tests using FastAPI's TestClient.

The TestClient context manager runs the app's startup/shutdown, so the
worker pool is actually running during these tests.
"""
import time

import pytest
from fastapi.testclient import TestClient

from app import config


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Point the app at a temporary database file instead of the real one.
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "test_jobs.db"))
    from app.main import app

    with TestClient(app) as c:
        yield c


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_create_job_returns_queued(client):
    resp = client.post(
        "/jobs", json={"task_type": "reverse", "params": {"text": "hello"}}
    )
    assert resp.status_code == 202
    body = resp.json()
    # It may already be picked up by a worker by the time we read it back.
    assert body["status"] in ("queued", "running", "completed")
    assert "id" in body


def test_invalid_params_returns_422(client):
    # Missing the required "text" field.
    resp = client.post("/jobs", json={"task_type": "reverse", "params": {}})
    assert resp.status_code == 422


def test_unknown_task_type_returns_422(client):
    resp = client.post("/jobs", json={"task_type": "banana", "params": {}})
    assert resp.status_code == 422


def test_get_missing_job_returns_404(client):
    resp = client.get("/jobs/nope")
    assert resp.status_code == 404


def test_job_runs_to_completion(client):
    # Enqueue a job and poll until the worker finishes it.
    resp = client.post(
        "/jobs", json={"task_type": "sum", "params": {"numbers": [10, 20, 30]}}
    )
    job_id = resp.json()["id"]

    finished = None
    for _ in range(50):  # up to ~5 seconds
        job = client.get(f"/jobs/{job_id}").json()
        if job["status"] in ("completed", "failed"):
            finished = job
            break
        time.sleep(0.1)

    assert finished is not None, "job did not finish in time"
    assert finished["status"] == "completed"
    assert finished["result"] == {"sum": 60}
