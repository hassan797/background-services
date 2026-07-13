"""FastAPI application.

Wires together the database and the worker queue and exposes a small REST
API for enqueuing jobs and checking on them.
"""
import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from pydantic import ValidationError

from app import config
from app.database import Database
from app.models import JobRequest, JobResponse, validate_params
from app.worker import JobQueue

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- startup ---
    db = Database(config.DB_PATH)
    await db.connect()

    queue = JobQueue(db, num_workers=config.NUM_WORKERS)
    queue.start()

    # If the app was stopped while jobs were still queued or running, put
    # them back on the queue so they don't get stranded.
    unfinished = await db.get_unfinished_jobs()
    for job in unfinished:
        await queue.enqueue(job["id"])
    if unfinished:
        logger.info("re-queued %d unfinished job(s) from a previous run", len(unfinished))

    app.state.db = db
    app.state.queue = queue

    yield

    # --- shutdown ---
    await queue.stop()
    await db.close()


app = FastAPI(title="Background Job Service", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/jobs", response_model=JobResponse, status_code=202)
async def create_job(job_req: JobRequest, request: Request):
    # FastAPI has already checked that task_type is valid and params is a
    # dict. Now validate the params against the schema for this task type.
    try:
        validated = validate_params(job_req.task_type, job_req.params)
    except ValidationError as exc:
        # Turn the pydantic error into a 422 so the client knows what to fix.
        raise HTTPException(status_code=422, detail=exc.errors())

    job_id = str(uuid.uuid4())
    db: Database = request.app.state.db
    queue: JobQueue = request.app.state.queue

    # Store the validated (and coerced) params so the handler gets clean data.
    await db.create_job(job_id, job_req.task_type.value, validated.model_dump())
    await queue.enqueue(job_id)
    logger.info("queued job %s (%s)", job_id, job_req.task_type.value)

    return await db.get_job(job_id)


@app.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(job_id: str, request: Request):
    db: Database = request.app.state.db
    job = await db.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return job


@app.get("/jobs", response_model=list[JobResponse])
async def list_jobs(request: Request):
    db: Database = request.app.state.db
    return await db.list_jobs()
