# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    jobs.py                                        ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 20:15:09 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 19:15:27 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Background job runner with a strict server-side action lock."""

from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import Callable
from typing import Any

from braw.core.logger import log_and_notify, redact_secrets
from braw.core.storage import BrawStore


class ActionLockedError(RuntimeError):
    """Raised when a user tries to start a mutating task while another is active."""

    def __init__(self, active_job: dict[str, Any]) -> None:
        self.active_job = active_job
        super().__init__(
            f"Another operation is already running: {active_job.get('name', 'Unknown task')}"
        )


class JobContext:
    """Helper passed into background workers so they can report live progress."""

    def __init__(self, store: BrawStore, job_id: str) -> None:
        self._store = store
        self.job_id = job_id
        self._steps: list[str] = []
        self._details: str = ""

    def update(self, progress: int, step: str) -> None:
        """Persist the latest percentage and plain-language step description."""
        self._steps.append(f"[{max(0, min(100, int(progress))):>3}%] {step}")
        self._store.update_job(self.job_id, progress=progress, step=step)

    def set_details(self, text: str) -> None:
        """Attach an extended summary or full command output for the Notice drawer."""
        self._details = text.strip()

    def build_details(self, extra: str = "") -> str:
        """Combine custom output, progress log, and optional error detail."""
        sections: list[str] = []
        if self._details:
            sections.append(self._details)
        elif self._steps:
            sections.append("Progress log:\n" + "\n".join(self._steps))
        if extra.strip():
            sections.append(extra.strip())
        return "\n\n".join(sections)


class JobManager:
    """Coordinates background tasks so only one mutating operation runs at a time."""

    def __init__(self, store: BrawStore, logger: logging.Logger | None = None) -> None:
        self.store = store
        self.logger = logger or logging.getLogger("braw.jobs")
        self._lock = threading.Lock()
        self._active_job_id: str | None = None
        self._threads: dict[str, threading.Thread] = {}

    def recover_stale_jobs(self) -> int:
        """Mark leftover 'running' jobs as failed after an unexpected reboot/power cut."""
        recovered = 0
        for job in self.store.list_jobs(limit=50):
            if job["status"] == "running":
                self.store.update_job(
                    job["id"],
                    status="failed",
                    step="Interrupted by unexpected restart or power loss.",
                    error="Process terminated before job completed.",
                    finished=True,
                )
                self.store.add_event(
                    level="WARNING",
                    component="jobs",
                    operation=job["name"],
                    message=f"Previous task '{job['name']}' was interrupted by a restart.",
                    likely_cause="The Raspberry Pi rebooted or lost power mid-operation.",
                    next_step="Run Diagnostics or safely retry the operation from the dashboard.",
                    details=(
                        f"Job ID: {job['id']}\n"
                        f"Started (UTC): {job['started_at']}\n"
                        f"Last recorded step ({job['progress']}%): {job['current_step']}"
                    ),
                )
                recovered += 1
        return recovered

    def get_active_job(self) -> dict[str, Any] | None:
        """Return the currently locked running job, or None if the system is idle."""
        with self._lock:
            if self._active_job_id is None:
                return None
            return self.store.get_job(self._active_job_id)

    def start_job(
        self,
        name: str,
        worker: Callable[[JobContext], None],
        *,
        component: str = "system",
        initial_step: str = "Starting...",
    ) -> dict[str, Any]:
        """Acquire the server-side lock, create a job record, and launch it in a thread."""
        with self._lock:
            if self._active_job_id is not None:
                current = self.store.get_job(self._active_job_id) or {"name": "Active task"}
                raise ActionLockedError(current)

            job_id = f"job-{uuid.uuid4().hex[:12]}"
            job_record = self.store.create_job(job_id, name, step=initial_step)
            self._active_job_id = job_id

            thread = threading.Thread(
                target=self._run_worker,
                args=(job_id, name, component, worker),
                daemon=True,
                name=f"braw-{job_id}",
            )
            self._threads[job_id] = thread
            thread.start()

        return job_record

    def _run_worker(
        self,
        job_id: str,
        name: str,
        component: str,
        worker: Callable[[JobContext], None],
    ) -> None:
        context = JobContext(self.store, job_id)
        try:
            worker(context)
            self.store.update_job(
                job_id,
                status="completed",
                progress=100,
                step="Completed successfully.",
                finished=True,
            )
            log_and_notify(
                self.store,
                self.logger,
                level="INFO",
                component=component,
                operation=name,
                message=f"{name} completed successfully.",
                details=context.build_details(),
            )
        except Exception as exc:
            raw_error = redact_secrets(str(exc) or exc.__class__.__name__)
            short_error = raw_error.splitlines()[0][:200]
            self.store.update_job(
                job_id,
                status="failed",
                step="Failed — see Notifications for details.",
                error=short_error,
                finished=True,
            )
            log_and_notify(
                self.store,
                self.logger,
                level="ERROR",
                component=component,
                operation=name,
                message=f"{name} failed: {short_error}",
                likely_cause="An underlying command or system check returned an error.",
                next_step="Expand 'See more' below for the full output, or run Diagnostics before retrying.",
                details=context.build_details(
                    extra=f"Job ID: {job_id}\nError ({exc.__class__.__name__}):\n{raw_error}"
                ),
            )
        finally:
            # Always release the action lock so a failure can never freeze the UI.
            with self._lock:
                if self._active_job_id == job_id:
                    self._active_job_id = None

    def wait_for_job(self, job_id: str, timeout: float = 5.0) -> dict[str, Any] | None:
        """Wait for a background job thread to finish (useful in CLI and automated tests)."""
        thread = self._threads.get(job_id)
        if thread is not None:
            thread.join(timeout=timeout)
        return self.store.get_job(job_id)
