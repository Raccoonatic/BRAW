# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_faq_dynamic.py                            ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/25 16:38:37 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 16:39:08 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated tests for dynamic FAQ placeholders and the expanded FAQ library."""

from __future__ import annotations

import re
from pathlib import Path

from braw.core.faq import load_faq_articles
from braw.core.paths import BrawPaths
from braw.core.pihole_client import PiholeClient
from braw.core.system import write_json_atomic
from braw.provisioning.passwords import hash_for_braw
from braw.web.app import create_app

EXPECTED_NEW_SLUGS = {
    "08-initial-setup-and-defaults",
    "09-accessing-pihole-admin",
    "10-raspberry-pi-static-ip",
    "11-control-panel-overview",
    "12-control-enable-blocking",
    "13-control-disable-blocking",
    "14-control-update-gravity",
    "15-control-restart-dns",
    "16-control-reboot-pi",
    "17-what-is-unbound",
    "18-what-is-firebog",
    "19-what-is-ssh",
    "20-connecting-with-ssh",
    "21-updating-pihole",
    "22-updating-raspberry-pi",
}


def _csrf(html_text: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html_text)
    assert match is not None
    return match.group(1)


def test_all_new_faq_guides_exist_and_have_no_unrendered_tokens() -> None:
    articles = load_faq_articles()
    slugs = {a.slug for a in articles}
    assert EXPECTED_NEW_SLUGS <= slugs

    for article in articles:
        assert "{{" not in article.html_body, f"Unrendered placeholder in {article.slug}"
        assert "}}" not in article.html_body, f"Unrendered placeholder in {article.slug}"


def test_dynamic_faq_routes_inject_live_static_ip_and_links(tmp_path: Path) -> None:
    paths = BrawPaths(tmp_path / "etc", tmp_path / "lib", tmp_path / "log")
    paths.ensure_dirs()
    write_json_atomic(paths.config_file, {"username": "mapache", "email": "m@test.local"})
    write_json_atomic(paths.auth_file, {"username": "mapache", **hash_for_braw("SecretPass!9")}, mode=0o600)
    write_json_atomic(
        paths.state_dir / "static-ip.json",
        {
            "configured": True,
            "ip": "192.168.1.42",
            "cidr": "192.168.1.42/24",
            "gateway": "192.168.1.1",
            "interface": "eth0",
            "profile": "Wired connection 1",
            "method": "nmcli",
        },
    )

    app = create_app(paths=paths, dry_run=True, pihole_client=PiholeClient(dry_run=True))
    app.config["TESTING"] = True
    client = app.test_client()

    token = _csrf(client.get("/login").get_data(as_text=True))
    client.post("/login", data={"csrf_token": token, "password": "SecretPass!9"})

    static_html = client.get("/faq/10-raspberry-pi-static-ip").get_data(as_text=True)
    assert "192.168.1.42" in static_html
    assert "192.168.1.42/24" in static_html
    assert "{{" not in static_html

    setup_html = client.get("/faq/08-initial-setup-and-defaults").get_data(as_text=True)
    assert "/?view=setup" in setup_html

    admin_html = client.get("/faq/09-accessing-pihole-admin").get_data(as_text=True)
    assert "/admin" in admin_html

    ssh_html = client.get("/faq/20-connecting-with-ssh").get_data(as_text=True)
    assert "ssh mapache@braw.local" in ssh_html
    assert "ssh mapache@192.168.1.42" in ssh_html
