"""Tiny persistence layer over SQLite (via aiosqlite).

Jobs and their results live in one table. Nothing fancy -- no ORM, just a
few helper methods with hand-written SQL. Making it a class means the tests
can spin up a throwaway in-memory database instead of touching the real
file on disk.
"""
import json
from datetime import datetime, timezone
from typing import Optional

import aiosqlite


def _now() -> str:
    # Store timestamps as ISO strings in UTC. Keeps them sortable as text.
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, path: str):
        self.path = path
        self._conn: Optional[aiosqlite.Connection] = None

    async def connect(self):
        """Open the connection and make sure the table exists."""
        # One connection kept for the lifetime of the app. aiosqlite runs
        # queries on a single background thread, so this also lets tests use
        # ":memory:" (a new connection would get its own empty database).
        self._conn = await aiosqlite.connect(self.path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id          TEXT PRIMARY KEY,
                task_type   TEXT NOT NULL,
                params      TEXT NOT NULL,
                status      TEXT NOT NULL,
                result      TEXT,
                error       TEXT,
                created_at  TEXT NOT NULL,
                updated_at  TEXT NOT NULL
            )
            """
        )
        await self._conn.commit()

    async def close(self):
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    async def create_job(self, job_id: str, task_type: str, params: dict) -> None:
        now = _now()
        await self._conn.execute(
            "INSERT INTO jobs (id, task_type, params, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (job_id, task_type, json.dumps(params), "queued", now, now),
        )
        await self._conn.commit()

    async def set_running(self, job_id: str) -> None:
        await self._conn.execute(
            "UPDATE jobs SET status = ?, updated_at = ? WHERE id = ?",
            ("running", _now(), job_id),
        )
        await self._conn.commit()

    async def set_completed(self, job_id: str, result) -> None:
        await self._conn.execute(
            "UPDATE jobs SET status = ?, result = ?, updated_at = ? WHERE id = ?",
            ("completed", json.dumps(result), _now(), job_id),
        )
        await self._conn.commit()

    async def set_failed(self, job_id: str, error: str) -> None:
        await self._conn.execute(
            "UPDATE jobs SET status = ?, error = ?, updated_at = ? WHERE id = ?",
            ("failed", error, _now(), job_id),
        )
        await self._conn.commit()

    async def get_job(self, job_id: str) -> Optional[dict]:
        cursor = await self._conn.execute(
            "SELECT * FROM jobs WHERE id = ?", (job_id,)
        )
        row = await cursor.fetchone()
        await cursor.close()
        if row is None:
            return None
        return self._row_to_dict(row)

    async def list_jobs(self, limit: int = 50) -> list[dict]:
        cursor = await self._conn.execute(
            "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
        )
        rows = await cursor.fetchall()
        await cursor.close()
        return [self._row_to_dict(r) for r in rows]

    async def get_unfinished_jobs(self) -> list[dict]:
        """Jobs still queued or running (e.g. if the app was restarted).

        Used on startup to put them back on the queue so they don't get
        stranded, since the in-memory queue itself doesn't survive a
        restart.
        """
        cursor = await self._conn.execute(
            "SELECT * FROM jobs WHERE status IN ('queued', 'running')"
        )
        rows = await cursor.fetchall()
        await cursor.close()
        return [self._row_to_dict(r) for r in rows]

    @staticmethod
    def _row_to_dict(row: aiosqlite.Row) -> dict:
        data = dict(row)
        # params and result are stored as JSON text, decode them back.
        data["params"] = json.loads(data["params"]) if data["params"] else {}
        data["result"] = json.loads(data["result"]) if data["result"] else None
        return data
