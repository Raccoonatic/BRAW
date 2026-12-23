# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_web_terminal.py                           ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 23:18:57 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 23:19:17 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated tests for BRAW's 3-layer-secured web terminal."""

from __future__ import annotations

import re
import time
from pathlib import Path

import pytest

from braw.core.paths import BrawPaths
from braw.core.pihole_client import PiholeClient
from braw.core.system import write_json_atomic
from braw.core.terminal import TerminalAuthError, TerminalSessionManager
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


def test_terminal_manager_blocks_root_and_braw_and_enforces_single_use_tickets() -> None:
    mgr = TerminalSessionManager(dry_run=True, idle_timeout=600)

    with pytest.raises(TerminalAuthError):
        mgr.open_session("root", "SecretPass!9", owner_user="mapache")
    with pytest.raises(TerminalAuthError):
        mgr.open_session("braw", "SecretPass!9", owner_user="mapache")

    ticket = mgr.open_session("mapache", "SecretPass!9", owner_user="mapache")

    # Wrong owner cannot claim the ticket.
    assert mgr.claim_ticket(ticket, owner_user="intruder") is None

    # Legitimate owner claims ticket once; second claim must fail (single-use).
    managed = mgr.claim_ticket(ticket, owner_user="mapache")
    assert managed is not None
    assert mgr.claim_ticket(ticket, owner_user="mapache") is None

    # Sandbox shell responds to commands and closes cleanly on 'exit'.
    managed.session.write("whoami\r")
    output = b""
    for _ in range(5):
        output += managed.session.read()
    assert b"mapache" in output

    # Simulate 10+ minutes of inactivity -> prune_expired closes the session.
    future = time.monotonic() + 605
    assert mgr.is_idle_expired(managed, now=future) is True
    assert mgr.prune_expired(now=future) == 1
    assert managed.session.is_closed() is True


def test_terminal_routes_require_layer1_and_layer2_auth(tmp_path: Path) -> None:
    app, client, token = _signed_in_client(tmp_path)

    # Fresh unauthenticated client is bounced to /login (Layer 1).
    anon = app.test_client()
    assert anon.get("/terminal").status_code == 302

    # Signed-in user always lands on the locked Layer 2 gate first.
    gate = client.get("/terminal")
    assert gate.status_code == 200
    assert "Unlock Raspberry Pi Terminal" in gate.get_data(as_text=True)

    # Wrong Layer 2 password is rejected and logged as a warning notification.
    bad = client.post(
        "/terminal/unlock",
        data={"csrf_token": token, "linux_username": "mapache", "linux_password": "wrong"},
        follow_redirects=True,
    )
    assert "Invalid password" in bad.get_data(as_text=True)

    # Direct root login via web form is rejected.
    root_try = client.post(
        "/terminal/unlock",
        data={"csrf_token": token, "linux_username": "root", "linux_password": "SecretPass!9"},
        follow_redirects=True,
    )
    assert "disabled" in root_try.get_data(as_text=True)

    # Valid Layer 2 unlock renders the obsidian xterm.js viewport with a single-use ticket.
    ok = client.post(
        "/terminal/unlock",
        data={"csrf_token": token, "linux_username": "mapache", "linux_password": "SecretPass!9"},
    )
    body = ok.get_data(as_text=True)
    assert ok.status_code == 200
    assert "braw-terminal-viewport" in body
    assert "Idle lock: 10:00" in body

    # Disconnect locks and closes the active session immediately.
    disc = client.post("/terminal/disconnect", data={"csrf_token": token}, follow_redirects=True)
    assert "Terminal session locked and disconnected." in disc.get_data(as_text=True)
