# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_runtime.py                                ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 20:15:51 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 20:19:14 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated unit tests for logger, backup, and server-side action lock (jobs)."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from braw.core.backup import create_backup, list_backups, prune_old_backups, restore_backup
from braw.core.jobs import ActionLockedError, JobContext, JobManager
from braw.core.logger import close_logger, create_rotating_logger, log_and_notify, redact_secrets
from braw.core.storage import BrawStore


def test_redact_secrets_scrubs_passwords_tokens_and_hashes() -> None:
    raw = (
        "Login failed password=MySecret123 Authorization: Bearer abcdef12345 "
        "hash=$6$rounds=5000$saltsalt$hashedvalue custom=TopSecret!"
    )
    cleaned = redact_secrets(raw, extra_secrets=["TopSecret!"])

    assert "MySecret123" not in cleaned
    assert "abcdef12345" not in cleaned
    assert "hashedvalue" not in cleaned
    assert "TopSecret!" not in cleaned
    assert "[REDACTED]" in cleaned


def test_rotating_logger_and_notify_writes_redacted_file_and_db(tmp_path: Path) -> None:
    store = BrawStore(tmp_path / "braw.db")
    log_file = tmp_path / "errors.log"
    logger = create_rotating_logger("braw.test.redact", log_file)

    try:
        log_and_notify(
            store,
            logger,
            level="ERROR",
            component="router",
            operation="auth",
            message="Auth failed with token=super_secret_token",
            likely_cause="Invalid router credentials",
            next_step="Re-enter credentials in Router tab",
        )
    finally:
        close_logger(logger)

    disk_text = log_file.read_text(encoding="utf-8")
    assert "super_secret_token" not in disk_text
    assert "[REDACTED]" in disk_text

    events = store.list_events(level="ERROR")
    assert len(events) == 1
    assert "super_secret_token" not in events[0]["message"]


def test_backup_create_list_dry_run_restore_and_prune(tmp_path: Path) -> None:
    backups_dir = tmp_path / "backups"
    target_file = tmp_path / "pihole.toml"
    target_file.write_text("dns = '1.1.1.1'\n", encoding="utf-8")

    snap = create_backup(
        backups_dir,
        [target_file, tmp_path / "nonexistent.conf"],
        label="Pre DNS Change",
        reason="Switching upstream resolver",
    )

    listed = list_backups(backups_dir)
    assert len(listed) == 1
    assert listed[0]["label"] == "Pre DNS Change"

    # Modify the original file, test dry-run (leaves file modified), then restore.
    target_file.write_text("dns = '8.8.8.8'\n", encoding="utf-8")
    restore_backup(snap, dry_run=True)
    assert "8.8.8.8" in target_file.read_text(encoding="utf-8")

    restore_backup(snap, dry_run=False)
    assert "1.1.1.1" in target_file.read_text(encoding="utf-8")

    # Create 3 more backups and prune down to keeping only 2.
    for idx in range(3):
        create_backup(backups_dir, [target_file], label=f"snap-{idx}")
    removed = prune_old_backups(backups_dir, keep=2)
    assert len(removed) == 2
    assert len(list_backups(backups_dir)) == 2


def test_job_manager_runs_job_and_blocks_concurrent_actions(tmp_path: Path) -> None:
    store = BrawStore(tmp_path / "braw.db")
    logger = create_rotating_logger("braw.test.jobs.ok", tmp_path / "jobs.log")
    manager = JobManager(store, logger)
    gate = threading.Event()

    def slow_worker(ctx: JobContext) -> None:
        ctx.update(45, "Updating Gravity database")
        gate.wait(timeout=3.0)

    try:
        started = manager.start_job("Update Gravity", slow_worker, component="pihole")
        assert manager.get_active_job()["id"] == started["id"]

        # A second simultaneous action must be rejected by the server-side lock.
        with pytest.raises(ActionLockedError):
            manager.start_job("Restart DNS", lambda ctx: None)

        gate.set()
        done = manager.wait_for_job(started["id"])
        assert done["status"] == "completed"
        assert done["progress"] == 100
        assert manager.get_active_job() is None
    finally:
        close_logger(logger)


def test_job_manager_releases_lock_on_error_and_recovers_stale_jobs(tmp_path: Path) -> None:
    store = BrawStore(tmp_path / "braw.db")
    logger = create_rotating_logger("braw.test.jobs.fail", tmp_path / "jobs_err.log")
    manager = JobManager(store, logger)

    def broken_worker(_ctx: JobContext) -> None:
        raise RuntimeError("Command failed with password=LeakMeNot")

    try:
        started = manager.start_job("Install Pi-hole", broken_worker, component="installer")
        failed = manager.wait_for_job(started["id"])
        assert failed["status"] == "failed"
        assert "LeakMeNot" not in failed["error"]
        assert manager.get_active_job() is None

        # Simulate a sudden power loss leaving a 'running' job behind in SQLite.
        store.create_job("job-stale-01", "Reboot Pi", step="Restarting")
        recovered = manager.recover_stale_jobs()
        assert recovered == 1
        assert store.get_job("job-stale-01")["status"] == "failed"
    finally:
        close_logger(logger)
