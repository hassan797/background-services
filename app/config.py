"""Small config module.

Reads a couple of values from environment variables so paths aren't
hardcoded, but falls back to sensible defaults for local development.
"""
import os

# Where the SQLite database file lives.
DB_PATH = os.environ.get("JOBS_DB_PATH", "jobs.db")

# How many worker coroutines pull from the queue at the same time.
NUM_WORKERS = int(os.environ.get("JOBS_NUM_WORKERS", "2"))
