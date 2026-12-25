# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_web_panel.py                              ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 22:08:25 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 15:14:12 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated tests for BRAW's Next Steps wizard and Main Control Panel."""

from __future__ import annotations

import re
from pathlib import Path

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


def test_home_switches_from_next_steps_to_control_panel(tmp_path: Path) -> None:
    app, client, token = _signed_in_client(tmp_path)

    before = client.get("/").get_data(as_text=True)
    assert "Next Steps — Set Up Pi-hole" in before
    assert "Preview Control Panel" not in before
    assert "Goal 1 of 4" in before

    headers = {"Accept": "application/json", "X-Requested-With": "fetch"}
    for endpoint, expect_done in (
        ("/setup/verify/pi", False),
        ("/setup/verify/pihole", False),
        ("/setup/verify/dhcp", False),
        ("/setup/verify/dns", True),
    ):
        res = client.post(endpoint, data={"csrf_token": token}, headers=headers)
        assert res.status_code == 200
        payload = res.get_json()
        assert payload["ok"] is True
        assert payload["all_complete"] is expect_done

    assert app.config["BRAW_STORE"].get_state("setup_complete") is True
    after = client.get("/").get_data(as_text=True)
    assert "24-Hour Snapshot" in after
    assert "Control Panel" in after
    assert "Recently Blocked Sites" in after
    assert "Recently Allowed Sites" in after
    assert "Setup & Router Guide" not in after
    assert "Indefinitely" in after


def test_control_panel_actions_and_input_validation(tmp_path: Path) -> None:
    app, client, token = _signed_in_client(tmp_path)
    app.config["BRAW_STORE"].set_state("setup_complete", True)

    res_pause = client.post(
        "/panel/blocking",
        data={"csrf_token": token, "action": "disable", "duration": "5m"},
        follow_redirects=True,
    )
    assert "paused for 5m" in res_pause.get_data(as_text=True)

    res_allow = client.post(
        "/panel/domain",
        data={"csrf_token": token, "list_type": "allow", "operation": "add", "domain": "good.example.com"},
        follow_redirects=True,
    )
    assert "Added &#39;good.example.com&#39; to Allowlist" in res_allow.get_data(as_text=True)

    # Injection attempt must be caught cleanly with an error flash (HTTP 200 after redirect).
    res_bad = client.post(
        "/panel/domain",
        data={"csrf_token": token, "list_type": "deny", "operation": "add", "domain": "bad.com; rm -rf /"},
        follow_redirects=True,
    )
    assert "Invalid domain" in res_bad.get_data(as_text=True)

    res_dns = client.post("/panel/restart-dns", data={"csrf_token": token}, follow_redirects=True)
    assert "DNS reload simulated" in res_dns.get_data(as_text=True)

    res_reboot = client.post("/panel/reboot", data={"csrf_token": token})
    assert res_reboot.status_code == 200
    assert res_reboot.get_json() == {"ok": True, "dry_run": True}


def test_gravity_and_blocklist_routes_run_as_background_jobs(tmp_path: Path) -> None:
    app, client, token = _signed_in_client(tmp_path)
    jobs = app.config["BRAW_JOBS"]

    res = client.post("/panel/gravity", data={"csrf_token": token}, follow_redirects=True)
    assert "Gravity update started" in res.get_data(as_text=True)

    # Wait briefly for the dry-run background thread to finish cleanly.
    recent = app.config["BRAW_STORE"].list_jobs(limit=1)
    assert len(recent) == 1
    finished = jobs.wait_for_job(recent[0]["id"], timeout=3.0)
    assert finished["status"] == "completed"
