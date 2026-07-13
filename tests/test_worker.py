"""Tests for the worker's job processing.

These use a real (in-memory) database but no web server, which is kind of
the whole point -- we can check that a job moves through its states and
gets a result without having to start the app or mock anything.
"""
from app.database import Database
from app.worker import process_job, JobQueue


async def test_process_job_completes(db: Database):
    await db.create_job("job1", "sum", {"numbers": [2, 3]})

    await process_job(db, "job1")

    job = await db.get_job("job1")
    assert job["status"] == "completed"
    assert job["result"] == {"sum": 5}
    assert job["error"] is None


async def test_process_job_marks_failure(db: Database):
    # The sum handler blows up if numbers isn't actually a list of numbers.
    # (Normally validation stops this, but here we insert straight into the
    # db to exercise the failure path.)
    await db.create_job("job2", "sum", {"numbers": "oops"})

    await process_job(db, "job2")

    job = await db.get_job("job2")
    assert job["status"] == "failed"
    assert job["error"] is not None


async def test_missing_job_is_ignored(db: Database):
    # Shouldn't raise -- just logs a warning and returns.
    await process_job(db, "does-not-exist")


async def test_queue_processes_enqueued_job(db: Database):
    queue = JobQueue(db, num_workers=1)
    queue.start()

    await db.create_job("job3", "reverse", {"text": "abc"})
    await queue.enqueue("job3")

    # Wait for the worker to drain the queue, then shut it down.
    await queue.join()
    await queue.stop()

    job = await db.get_job("job3")
    assert job["status"] == "completed"
    assert job["result"] == {"reversed": "cba"}
