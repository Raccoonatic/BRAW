# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_web_auth.py                               ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 21:36:13 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 21:36:30 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated tests for BRAW web authentication, CSRF protection, and shell UI."""

from __future__ import annotations

import re
from pathlib import Path

from braw.core.paths import BrawPaths
from braw.core.pihole_client import PiholeClient
from braw.core.system import write_json_atomic
from braw.provisioning.passwords import hash_for_braw
from braw.web.app import create_app


def _extract_csrf(html_text: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html_text)
    assert match is not None, "CSRF token input not found in HTML"
    return match.group(1)


def _make_test_app(tmp_path: Path):
    paths = BrawPaths(tmp_path / "etc", tmp_path / "lib", tmp_path / "log")
    paths.ensure_dirs()
    write_json_atomic(
        paths.config_file,
        {"username": "brother", "email": "bro@example.com", "hostname": "braw"},
    )
    write_json_atomic(
        paths.auth_file,
        {"username": "brother", **hash_for_braw("HolidayPass!2026")},
        mode=0o600,
    )
    app = create_app(paths=paths, dry_run=True, pihole_client=PiholeClient(dry_run=True))
    app.config["TESTING"] = True
    return app


def test_unauthenticated_root_redirects_to_personalized_login(tmp_path: Path) -> None:
    app = _make_test_app(tmp_path)
    client = app.test_client()

    res = client.get("/", follow_redirects=True)
    body = res.get_data(as_text=True)
    assert res.status_code == 200
    assert "Hi, brother" in body


def test_login_rejects_missing_csrf_and_wrong_password(tmp_path: Path) -> None:
    app = _make_test_app(tmp_path)
    client = app.test_client()

    # Missing CSRF token must be rejected with HTTP 400.
    bad_csrf = client.post("/login", data={"password": "HolidayPass!2026"})
    assert bad_csrf.status_code == 400

    # Valid CSRF + wrong password must stay on login page.
    page = client.get("/login").get_data(as_text=True)
    token = _extract_csrf(page)
    wrong = client.post("/login", data={"csrf_token": token, "password": "wrong"})
    assert wrong.status_code == 200
    assert "Incorrect password" in wrong.get_data(as_text=True)


def test_login_unlocks_dashboard_job_status_and_logout(tmp_path: Path) -> None:
    app = _make_test_app(tmp_path)
    client = app.test_client()

    token = _extract_csrf(client.get("/login").get_data(as_text=True))
    ok = client.post(
        "/login",
        data={"csrf_token": token, "password": "HolidayPass!2026"},
        follow_redirects=True,
    )
    assert ok.status_code == 200
    assert "Next Steps" in ok.get_data(as_text=True)
    assert "Open Pi-hole Admin" in ok.get_data(as_text=True)

    status_res = client.get("/api/job-status")
    assert status_res.status_code == 200
    assert status_res.get_json() == {"locked": False, "job": None}

    out = client.post("/logout", data={"csrf_token": token}, follow_redirects=True)
    assert "Hi, brother" in out.get_data(as_text=True)
