# Background Job Service

A small background job runner built with FastAPI and asyncio. You submit a
job through a REST endpoint, it gets put on an in-memory queue, and a pool
of async workers picks it up, runs it, and saves the result to a SQLite
database. Then you poll another endpoint to get the status and result.

I built this mostly to get more comfortable with asyncio and to practice
writing request validation with Pydantic. The task handlers are kept
separate from the web and database code so they're straightforward to unit
test.

## What it does

- `POST /jobs` to enqueue a job
- Async workers process jobs in the background
- Results (or errors) are stored in SQLite
- `GET /jobs/{id}` to check on a single job
- `GET /jobs` to list recent jobs
- Per-task input validation with Pydantic

There are three built-in task types, kept simple on purpose:

- `sum` – adds up a list of numbers
- `reverse` – reverses a string
- `sleep` – waits N seconds (stands in for slow work)

## Requirements

- Python 3.10+
- The packages in `requirements.txt`

## Setup

```bash
python -m venv venv
source venv/bin/activate        # on Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Running

```bash
python run.py
```

That starts the server on http://127.0.0.1:8000. You can also run it with
uvicorn directly:

```bash
uvicorn app.main:app --reload
```

FastAPI gives you interactive API docs at http://127.0.0.1:8000/docs.

## Example

Enqueue a job:

```bash
curl -X POST http://127.0.0.1:8000/jobs \
  -H "Content-Type: application/json" \
  -d '{"task_type": "sum", "params": {"numbers": [1, 2, 3, 4]}}'
```

You get back something like:

```json
{
  "id": "3f2c9a1e-...",
  "task_type": "sum",
  "status": "queued",
  "params": {"numbers": [1.0, 2.0, 3.0, 4.0]},
  "result": null,
  "error": null,
  "created_at": "...",
  "updated_at": "..."
}
```

Then check on it using the id:

```bash
curl http://127.0.0.1:8000/jobs/3f2c9a1e-...
```

Once a worker has run it:

```json
{
  "id": "3f2c9a1e-...",
  "status": "completed",
  "result": {"sum": 10.0},
  "...": "..."
}
```

## Running the tests

```bash
pytest
```

The tests are split up by concern:

- `tests/test_tasks.py` – the task handlers on their own (no app/db)
- `tests/test_models.py` – Pydantic validation
- `tests/test_worker.py` – job processing against an in-memory database
- `tests/test_api.py` – the endpoints, using FastAPI's TestClient

## Project layout

```
app/
  main.py       FastAPI app, routes, startup/shutdown
  models.py     Pydantic request/response models + validation
  tasks.py      the task handlers (the actual work)
  worker.py     the queue and worker loop
  database.py   SQLite helper methods
  config.py     a couple of settings
tests/
run.py
```

## Known limitations / things I'd like to improve

- The queue lives in memory. On startup the app re-queues anything that was
  left unfinished in the database, but if the process dies mid-job that job
  runs again from the start when it comes back – so tasks should really be
  idempotent. A production version would probably use Redis or a real
  message broker instead.
- There's no auth on the endpoints.
- Only a single SQLite connection is used. Fine at this scale, but it
  wouldn't hold up under heavier concurrent load.
- No retry/backoff yet – a failed job just gets marked as failed.
