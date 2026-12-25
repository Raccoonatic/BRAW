# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    storage.py                                     ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 20:11:38 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 19:18:39 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Persistent SQLite storage (WAL mode) for BRAW state, notifications, and jobs."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS kv_state (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    level TEXT NOT NULL,
    component TEXT NOT NULL,
    operation TEXT NOT NULL DEFAULT '',
    message TEXT NOT NULL,
    likely_cause TEXT NOT NULL DEFAULT '',
    next_step TEXT NOT NULL DEFAULT '',
    details TEXT NOT NULL DEFAULT '',
    is_read INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    status TEXT NOT NULL,
    progress INTEGER NOT NULL DEFAULT 0,
    current_step TEXT NOT NULL DEFAULT '',
    error TEXT NOT NULL DEFAULT '',
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL DEFAULT ''
);
"""


def utc_now() -> str:
    """Return a clean ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class BrawStore:
    """Thin, safe wrapper around BRAW's persistent SQLite database."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.init_db()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """Open a WAL-enabled connection, commit on success, and always close it."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            # Python's sqlite3 context manager commits but does not close handles;
            # closing explicitly prevents file-descriptor leaks on a 24/7 Pi.
            conn.close()

    def init_db(self) -> None:
        """Create required tables and safely apply backward-compatible column migrations."""
        with self._connection() as conn:
            conn.executescript(SCHEMA_SQL)
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(events)").fetchall()}
            if "details" not in cols:
                conn.execute("ALTER TABLE events ADD COLUMN details TEXT NOT NULL DEFAULT ''")

    # --- Setup & Idempotency State Machine ---

    def set_state(self, key: str, value: Any) -> None:
        """Save or update a persistent key/value state entry."""
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO kv_state (key, value_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value_json = excluded.value_json,
                    updated_at = excluded.updated_at
                """,
                (key, json.dumps(value), utc_now()),
            )

    def get_state(self, key: str, default: Any = None) -> Any:
        """Read a state value, returning `default` if the key has not been set."""
        with self._connection() as conn:
            row = conn.execute(
                "SELECT value_json FROM kv_state WHERE key = ?",
                (key,),
            ).fetchone()
        return json.loads(row["value_json"]) if row else default

    def get_all_state(self) -> dict[str, Any]:
        """Return every saved state key/value pair as a dictionary."""
        with self._connection() as conn:
            rows = conn.execute("SELECT key, value_json FROM kv_state ORDER BY key").fetchall()
        return {row["key"]: json.loads(row["value_json"]) for row in rows}

    # --- Persistent Notifications & Structured Errors ---

    def add_event(
        self,
        level: str,
        component: str,
        message: str,
        operation: str = "",
        likely_cause: str = "",
        next_step: str = "",
        details: str = "",
    ) -> int:
        """Record a persistent notification or error entry and return its row ID."""
        normalized_level = level.strip().upper()
        with self._connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO events (
                    timestamp, level, component, operation, message, likely_cause, next_step, details
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (utc_now(), normalized_level, component, operation, message, likely_cause, next_step, details),
            )
            return int(cursor.lastrowid)

    def list_events(
        self,
        limit: int = 50,
        level: str | None = None,
        unread_only: bool = False,
    ) -> list[dict[str, Any]]:
        """Return newest notifications first, with optional level or unread filtering."""
        clauses: list[str] = []
        params: list[Any] = []

        if level:
            clauses.append("level = ?")
            params.append(level.strip().upper())
        if unread_only:
            clauses.append("is_read = 0")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)

        with self._connection() as conn:
            rows = conn.execute(
                f"SELECT * FROM events {where_sql} ORDER BY id DESC LIMIT ?",
                params,
            ).fetchall()
        return [dict(row) for row in rows]

    def count_unread_events(self) -> int:
        """Count unread notifications (powers the navbar badge)."""
        with self._connection() as conn:
            row = conn.execute("SELECT COUNT(*) AS total FROM events WHERE is_read = 0").fetchone()
        return int(row["total"]) if row else 0

    def mark_events_read(self, event_id: int | None = None) -> None:
        """Mark one notification (or all notifications if event_id is None) as read."""
        with self._connection() as conn:
            if event_id is None:
                conn.execute("UPDATE events SET is_read = 1 WHERE is_read = 0")
            else:
                conn.execute("UPDATE events SET is_read = 1 WHERE id = ?", (event_id,))

    # --- Background Job History ---

    def create_job(self, job_id: str, name: str, step: str = "Starting...") -> dict[str, Any]:
        """Insert a new running background job record."""
        started = utc_now()
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO jobs (id, name, status, progress, current_step, error, started_at, finished_at)
                VALUES (?, ?, 'running', 0, ?, '', ?, '')
                """,
                (job_id, name, step, started),
            )
        return self.get_job(job_id) or {}

    def update_job(
        self,
        job_id: str,
        *,
        status: str | None = None,
        progress: int | None = None,
        step: str | None = None,
        error: str | None = None,
        finished: bool = False,
    ) -> None:
        """Update progress, current step, or completion status of a job."""
        updates: list[str] = []
        params: list[Any] = []

        if status is not None:
            updates.append("status = ?")
            params.append(status)
        if progress is not None:
            updates.append("progress = ?")
            params.append(max(0, min(100, int(progress))))
        if step is not None:
            updates.append("current_step = ?")
            params.append(step)
        if error is not None:
            updates.append("error = ?")
            params.append(error)
        if finished:
            updates.append("finished_at = ?")
            params.append(utc_now())

        if not updates:
            return

        params.append(job_id)
        with self._connection() as conn:
            conn.execute(f"UPDATE jobs SET {', '.join(updates)} WHERE id = ?", params)

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        """Look up a single job by ID."""
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return dict(row) if row else None

    def get_active_job(self) -> dict[str, Any] | None:
        """Return the currently running job, if any."""
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM jobs WHERE status = 'running' ORDER BY started_at DESC LIMIT 1"
            ).fetchone()
        return dict(row) if row else None

    def list_jobs(self, limit: int = 20) -> list[dict[str, Any]]:
        """Return recent background jobs, newest first."""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM jobs ORDER BY started_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]
