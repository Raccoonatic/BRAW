# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_storage.py                                ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 20:12:12 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 20:12:30 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated unit tests for braw.core.paths and braw.core.storage."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from braw.core.paths import get_paths
from braw.core.storage import BrawStore


def test_get_paths_production_vs_development_and_overrides(tmp_path: Path) -> None:
    prod = get_paths({})
    assert prod.config_dir == Path("/etc/pihole-deployer")
    assert prod.state_dir == Path("/var/lib/pihole-deployer")
    assert prod.log_dir == Path("/var/log/pihole-deployer")

    dev = get_paths({"BRAW_ENV": "development"})
    assert dev.config_dir == Path(".dev-data/etc")
    assert dev.db_path == Path(".dev-data/lib/braw.db")

    custom = get_paths(
        {
            "BRAW_CONFIG_DIR": str(tmp_path / "cfg"),
            "BRAW_STATE_DIR": str(tmp_path / "state"),
            "BRAW_LOG_DIR": str(tmp_path / "logs"),
        }
    )
    custom.ensure_dirs()
    assert custom.backups_dir.is_dir()
    assert custom.log_dir.is_dir()


def test_store_uses_wal_mode_and_persists_state_across_reopens(tmp_path: Path) -> None:
    db_file = tmp_path / "braw.db"
    store = BrawStore(db_file)
    store.set_state("setup_complete", False)
    store.set_state("upstream_dns", "1.1.1.1")
    store.set_state("setup_complete", True)

    # Confirm WAL mode is active on the database file.
    conn = sqlite3.connect(db_file)
    try:
        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
    finally:
        conn.close()
    assert journal_mode.lower() == "wal"

    # Simulate a reboot by opening a brand-new BrawStore instance on the same file.
    reopened = BrawStore(db_file)
    assert reopened.get_state("setup_complete") is True
    assert reopened.get_state("upstream_dns") == "1.1.1.1"
    assert reopened.get_state("missing_key", "fallback") == "fallback"
    assert reopened.get_all_state() == {"setup_complete": True, "upstream_dns": "1.1.1.1"}


def test_store_events_notifications_and_read_tracking(tmp_path: Path) -> None:
    store = BrawStore(tmp_path / "braw.db")

    first_id = store.add_event(
        level="info",
        component="installer",
        operation="pihole_install",
        message="Pi-hole installed cleanly.",
    )
    store.add_event(
        level="error",
        component="router",
        operation="dhcp_reservation",
        message="Router did not expose a supported API.",
        likely_cause="ISP router has no management API.",
        next_step="Follow the manual guide in the Router tab.",
    )

    assert store.count_unread_events() == 2
    errors = store.list_events(level="ERROR")
    assert len(errors) == 1
    assert errors[0]["next_step"] == "Follow the manual guide in the Router tab."

    store.mark_events_read(first_id)
    assert store.count_unread_events() == 1

    store.mark_events_read()
    assert store.count_unread_events() == 0


def test_store_job_lifecycle_and_active_lookup(tmp_path: Path) -> None:
    store = BrawStore(tmp_path / "braw.db")

    job = store.create_job("job-001", "Update Gravity", step="Downloading blocklists")
    assert job["status"] == "running"
    assert store.get_active_job()["id"] == "job-001"

    store.update_job("job-001", progress=60, step="Rebuilding gravity.db")
    updated = store.get_job("job-001")
    assert updated["progress"] == 60
    assert updated["current_step"] == "Rebuilding gravity.db"

    store.update_job("job-001", status="completed", progress=100, step="Done", finished=True)
    done = store.get_job("job-001")
    assert done["status"] == "completed"
    assert done["finished_at"] != ""
    assert store.get_active_job() is None
