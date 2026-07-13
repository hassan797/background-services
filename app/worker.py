"""Background worker.

Pulls job ids off an in-memory queue, runs the matching task handler, and
writes the outcome back to the database.

The core piece -- process_job -- is a plain function that takes a database
and a job id. It doesn't know anything about FastAPI or the queue, so it
can be tested directly (see tests/test_worker.py) without spinning up the
whole app.
"""
import asyncio
import logging

from app.database import Database
from app.models import TaskType
from app.tasks import get_handler

logger = logging.getLogger(__name__)


async def process_job(db: Database, job_id: str) -> None:
    """Run a single job and persist the result.

    Any exception raised by a handler is caught and stored as a failed job
    rather than bubbling up -- one bad job shouldn't take a worker down.
    """
    job = await db.get_job(job_id)
    if job is None:
        logger.warning("job %s not found, skipping", job_id)
        return

    await db.set_running(job_id)
    logger.info("running job %s (%s)", job_id, job["task_type"])

    try:
        task_type = TaskType(job["task_type"])
        handler = get_handler(task_type)
        result = await handler(job["params"])
        await db.set_completed(job_id, result)
        logger.info("job %s completed", job_id)
    except Exception as exc:  # catch everything on purpose, see docstring
        logger.exception("job %s failed", job_id)
        await db.set_failed(job_id, str(exc))


class JobQueue:
    """Wraps an asyncio.Queue plus a small pool of worker tasks."""

    def __init__(self, db: Database, num_workers: int = 2):
        self.db = db
        self.num_workers = num_workers
        self._queue: asyncio.Queue = asyncio.Queue()
        self._workers: list[asyncio.Task] = []

    async def enqueue(self, job_id: str) -> None:
        await self._queue.put(job_id)

    async def _worker(self, name: str) -> None:
        logger.info("%s started", name)
        while True:
            job_id = await self._queue.get()
            try:
                await process_job(self.db, job_id)
            finally:
                # Always mark the item done, otherwise queue.join() hangs.
                self._queue.task_done()

    def start(self) -> None:
        for i in range(self.num_workers):
            task = asyncio.create_task(self._worker(f"worker-{i}"))
            self._workers.append(task)

    async def stop(self) -> None:
        for task in self._workers:
            task.cancel()
        # Wait for them to actually finish cancelling.
        await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers = []

    async def join(self) -> None:
        """Block until the queue is drained. Handy in tests."""
        await self._queue.join()
