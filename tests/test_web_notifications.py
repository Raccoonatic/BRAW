# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_web_notifications.py                      ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 22:39:35 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 22:39:54 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated tests for BRAW's Notifications & Diagnostics web routes."""

from __future__ import annotations

import re
from pathlib import Path

from braw.core.diagnostics import DiagnosticCheck, DiagnosticReport
from braw.core.paths import BrawPaths
from braw.core.pihole_client import PiholeClient
from braw.core.system import write_json_atomic
from braw.provisioning.passwords import hash_for_braw
from braw.web.app import create_app


def _csrf(html_text: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html_text)
    assert match is not None
    return match.group(1)


def _signed_in_client(tmp_path: Path):
    paths = BrawPaths(tmp_path / "etc", tmp_path / "lib", tmp_path / "log")
    paths.ensure_dirs()
    write_json_atomic(paths.config_file, {"username": "mapache", "email": "m@test.local"})
    write_json_atomic(paths.auth_file, {"username": "mapache", **hash_for_braw("SecretPass!9")}, mode=0o600)

    app = create_app(paths=paths, dry_run=True, pihole_client=PiholeClient(dry_run=True))
    app.config["TESTING"] = True
    client = app.test_client()

    token = _csrf(client.get("/login").get_data(as_text=True))
    client.post("/login", data={"csrf_token": token, "password": "SecretPass!9"})
    return app, client, token


def test_notifications_require_login_filter_and_mark_read(tmp_path: Path) -> None:
    app, client, token = _signed_in_client(tmp_path)
    store = app.config["BRAW_STORE"]

    ev_info = store.add_event("INFO", "installer", "Pi-hole ready.")
    store.add_event(
        "ERROR",
        "router",
        "Gateway unreachable.",
        likely_cause="Cable unplugged",
        next_step="Check Ethernet cable",
    )

    page = client.get("/notifications").get_data(as_text=True)
    assert "Pi-hole ready." in page
    assert "Gateway unreachable." in page

    err_only = client.get("/notifications?level=ERROR").get_data(as_text=True)
    assert "Gateway unreachable." in err_only
    assert "Pi-hole ready." not in err_only

    # Mark one notification read, then mark all read.
    client.post("/notifications/read", data={"csrf_token": token, "event_id": str(ev_info)})
    assert store.count_unread_events() == 1

    client.post("/notifications/read", data={"csrf_token": token})
    assert store.count_unread_events() == 0


def test_run_diagnostics_and_download_sanitized_report(tmp_path: Path, monkeypatch) -> None:
    app, client, token = _signed_in_client(tmp_path)

    fake_report = DiagnosticReport(
        timestamp_utc="2026-12-23T22:40:00+00:00",
        braw_version="0.1.0",
        overall_status="Needs attention",
        pihole_ready_on_pi=True,
        network_wide_ready=False,
        checks=[
            DiagnosticCheck(
                name="IPv6 DNS Check",
                status="Needs attention",
                summary="IPv6 DNS detected (password=NeverLeakMe)",
                next_step="Check your router IPv6 settings.",
            )
        ],
        updates_available={},
    )
    monkeypatch.setattr("braw.web.routes.notifications.run_diagnostics", lambda **_: fake_report)

    res = client.post("/notifications/diagnose", data={"csrf_token": token}, follow_redirects=True)
    body = res.get_data(as_text=True)
    assert res.status_code == 200
    assert "IPv6 DNS Check" in body

    dl = client.get("/notifications/diagnostic-report.txt")
    assert dl.status_code == 200
    assert "diagnostic-report.txt" in dl.headers.get("Content-Disposition", "")
    text = dl.get_data(as_text=True)
    assert "NeverLeakMe" not in text
    assert "[REDACTED]" in text
