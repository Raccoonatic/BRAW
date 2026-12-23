# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_web_metrics.py                            ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 22:26:02 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 22:26:12 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated tests for braw.core.metrics and the /metrics dashboard endpoints."""

from __future__ import annotations

import re
from pathlib import Path

from braw.core.metrics import TrafficTracker, classify_cpu_temp, format_uptime
from braw.core.paths import BrawPaths
from braw.core.pihole_client import PiholeClient
from braw.core.system import write_json_atomic
from braw.provisioning.passwords import hash_for_braw
from braw.web.app import create_app


def _csrf(html_text: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html_text)
    assert match is not None
    return match.group(1)


def test_format_uptime_and_cpu_temp_bands() -> None:
    assert format_uptime(45) == "0m"
    assert format_uptime(3720) == "1h 2m"
    assert format_uptime(2 * 86400 + 4 * 3600 + 15 * 60) == "2d 4h 15m"

    assert classify_cpu_temp(None) == "unknown"
    assert classify_cpu_temp(52.4) == "ok"
    assert classify_cpu_temp(68.0) == "warn"
    assert classify_cpu_temp(78.2) == "hot"


def test_traffic_tracker_handles_missing_interface_safely() -> None:
    tracker = TrafficTracker()
    assert tracker.sample(None) == (0.0, 0.0)
    assert tracker.sample("nonexistent_iface0") == (0.0, 0.0)


def test_metrics_page_and_api_require_login_and_return_payload(tmp_path: Path) -> None:
    paths = BrawPaths(tmp_path / "etc", tmp_path / "lib", tmp_path / "log")
    paths.ensure_dirs()
    write_json_atomic(paths.config_file, {"username": "mapache", "email": "m@test.local"})
    write_json_atomic(paths.auth_file, {"username": "mapache", **hash_for_braw("SecretPass!9")}, mode=0o600)

    app = create_app(paths=paths, dry_run=True, pihole_client=PiholeClient(dry_run=True))
    app.config["TESTING"] = True
    client = app.test_client()

    # Unauthenticated visitor is redirected to login.
    assert client.get("/metrics").status_code == 302

    token = _csrf(client.get("/login").get_data(as_text=True))
    client.post("/login", data={"csrf_token": token, "password": "SecretPass!9"})

    page = client.get("/metrics")
    assert page.status_code == 200
    assert "Live Metrics &amp; Pi Health" in page.get_data(as_text=True)

    api = client.get("/api/metrics")
    assert api.status_code == 200
    payload = api.get_json()
    assert "pihole" in payload and "history" in payload and "host" in payload
    assert payload["host"]["ram_total_mb"] > 0
