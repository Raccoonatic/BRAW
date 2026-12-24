# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_ui_polish.py                              ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/24 01:36:08 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/24 01:36:16 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated tests for BRAW's UI polish: ring charts, circular nav, FX CLI, and new FAQs."""

from __future__ import annotations

import re
from pathlib import Path

from braw.cli import main as cli_main
from braw.core.faq import get_faq_article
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
    return app, client, paths


def test_circular_nav_disc_menu_order_and_corner_logo(tmp_path: Path) -> None:
    app, client, _ = _signed_in_client(tmp_path)
    app.config["BRAW_STORE"].set_state("setup_complete", True)

    html = client.get("/").get_data(as_text=True)
    assert 'id="braw-disc-mount"' in html
    assert "braw-corner-logo" in html
    assert ">Panel<" in html or "Panel" in html
    assert "Notice" in html

    # Verify exact item order inside the centered hamburger drawer:
    # Status -> Open Pi-hole Admin -> Terminal -> FAQ -> Log out
    drawer = html.split('id="braw-menu-overlay"', 1)[1]
    positions = [
        drawer.index("Pi-hole Status"),
        drawer.index("Open Pi-hole Admin"),
        drawer.index("Terminal"),
        drawer.index("FAQ"),
        drawer.index("Log out"),
    ]
    assert positions == sorted(positions)


def test_metrics_ring_charts_and_persistent_traffic_history(tmp_path: Path) -> None:
    _, client, _ = _signed_in_client(tmp_path)

    page = client.get("/metrics").get_data(as_text=True)
    assert "ring-blocked" in page
    assert "ring-cpu" in page
    assert "Last 3 Minutes" in page

    api = client.get("/api/metrics").get_json()
    assert "traffic_history" in api
    assert isinstance(api["traffic_history"], list)


def test_diagnostics_download_icon_tooltip_and_new_faqs(tmp_path: Path) -> None:
    _, client, _ = _signed_in_client(tmp_path)

    notice_html = client.get("/notifications").get_data(as_text=True)
    assert 'data-tooltip="Download Diagnostics report"' in notice_html

    fx_faq = get_faq_article("06-toggling-ambient-fx")
    status_faq = get_faq_article("07-status-guide")
    assert fx_faq is not None and "braw fx off" in fx_faq.html_body
    assert status_faq is not None and "Needs Attention" in status_faq.html_body


def test_cli_fx_toggle_persists_to_web_body_attribute(tmp_path: Path, monkeypatch) -> None:
    app, client, paths = _signed_in_client(tmp_path)
    monkeypatch.setenv("BRAW_CONFIG_DIR", str(paths.config_dir))
    monkeypatch.setenv("BRAW_STATE_DIR", str(paths.state_dir))
    monkeypatch.setenv("BRAW_LOG_DIR", str(paths.log_dir))

    assert cli_main(["fx", "off"]) == 0
    html_off = client.get("/").get_data(as_text=True)
    assert 'data-fx-enabled="false"' in html_off

    assert cli_main(["fx", "on"]) == 0
    html_on = client.get("/").get_data(as_text=True)
    assert 'data-fx-enabled="true"' in html_on
