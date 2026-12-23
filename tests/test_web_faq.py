# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_web_faq.py                                ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 22:54:07 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 22:54:30 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated tests for braw.core.faq and the /faq web routes."""

from __future__ import annotations

import re
from pathlib import Path

from braw.core.faq import get_faq_article, load_faq_articles, search_faq_articles
from braw.core.paths import BrawPaths
from braw.core.pihole_client import PiholeClient
from braw.core.system import write_json_atomic
from braw.provisioning.passwords import hash_for_braw
from braw.web.app import create_app


def _csrf(html_text: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html_text)
    assert match is not None
    return match.group(1)


def test_faq_loader_search_and_slug_safety() -> None:
    articles = load_faq_articles()
    assert len(articles) >= 5

    ipv6_hits = search_faq_articles("ipv6")
    assert any(a.slug == "03-ipv6-ads-still-showing" for a in ipv6_hits)

    article = get_faq_article("02-router-dhcp-and-dns")
    assert article is not None
    assert "DHCP Reservation" in article.html_body

    # Path traversal or unknown slugs must return None safely.
    assert get_faq_article("../../etc/passwd") is None
    assert get_faq_article("does-not-exist") is None


def test_faq_web_routes_require_login_and_render_articles(tmp_path: Path) -> None:
    paths = BrawPaths(tmp_path / "etc", tmp_path / "lib", tmp_path / "log")
    paths.ensure_dirs()
    write_json_atomic(paths.config_file, {"username": "mapache", "email": "m@test.local"})
    write_json_atomic(paths.auth_file, {"username": "mapache", **hash_for_braw("SecretPass!9")}, mode=0o600)

    app = create_app(paths=paths, dry_run=True, pihole_client=PiholeClient(dry_run=True))
    app.config["TESTING"] = True
    client = app.test_client()

    assert client.get("/faq").status_code == 302

    token = _csrf(client.get("/login").get_data(as_text=True))
    client.post("/login", data={"csrf_token": token, "password": "SecretPass!9"})

    index_res = client.get("/faq?q=router")
    assert index_res.status_code == 200
    assert "How to Point Your Home Router to Pi-hole" in index_res.get_data(as_text=True)

    detail_res = client.get("/faq/03-ipv6-ads-still-showing")
    assert detail_res.status_code == 200
    assert "IPv6 DNS" in detail_res.get_data(as_text=True)

    missing = client.get("/faq/nonexistent-guide")
    assert missing.status_code == 404
