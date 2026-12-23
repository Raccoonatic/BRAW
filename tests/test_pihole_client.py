# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_pihole_client.py                          ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 21:07:14 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 21:07:35 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated unit tests for braw.core.pihole_config and braw.core.pihole_client."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

import pytest

from braw.core.pihole_client import PiholeClient
from braw.core.pihole_config import (
    get_upstream_preset,
    parse_pihole_versions,
    validate_blocklist_url,
    validate_domain,
    validate_pause_duration,
)


def _create_fake_pihole_dbs(tmp_path: Path) -> tuple[Path, Path]:
    ftl_db = tmp_path / "pihole-FTL.db"
    grav_db = tmp_path / "gravity.db"
    now = int(time.time())

    conn = sqlite3.connect(ftl_db)
    conn.execute(
        "CREATE TABLE queries (id INTEGER PRIMARY KEY, timestamp INTEGER, domain TEXT, client TEXT, status INTEGER)"
    )
    conn.executemany(
        "INSERT INTO queries (timestamp, domain, client, status) VALUES (?, ?, ?, ?)",
        [
            (now - 300, "example.com", "192.168.1.20", 2),         # Allowed (forwarded)
            (now - 240, "ads.tracker.net", "192.168.1.20", 1),     # Blocked (gravity)
            (now - 120, "telemetry.bad.io", "192.168.1.25", 5),    # Blocked (exact deny)
            (now - 60, "doubleclick.net", "192.168.1.20", 1),      # Blocked (gravity)
        ],
    )
    conn.commit()
    conn.close()

    gconn = sqlite3.connect(grav_db)
    gconn.execute("CREATE TABLE gravity (domain TEXT)")
    gconn.executemany("INSERT INTO gravity (domain) VALUES (?)", [("a.com",), ("b.com",), ("a.com",)])
    gconn.execute("CREATE TABLE adlist (id INTEGER PRIMARY KEY, address TEXT, enabled INTEGER, comment TEXT)")
    gconn.execute("INSERT INTO adlist (address, enabled, comment) VALUES (?, 1, ?)", ("https://list.test/hosts.txt", "Default"))
    gconn.execute("CREATE TABLE domainlist (id INTEGER PRIMARY KEY, type INTEGER, domain TEXT, enabled INTEGER, comment TEXT)")
    gconn.execute("INSERT INTO domainlist (type, domain, enabled, comment) VALUES (0, 'good.example.com', 1, 'Allow')")
    gconn.execute("INSERT INTO domainlist (type, domain, enabled, comment) VALUES (1, 'bad.example.com', 1, 'Deny')")
    gconn.commit()
    gconn.close()

    return ftl_db, grav_db


def test_validators_accept_good_inputs_and_block_injection() -> None:
    assert validate_domain("  Ads.Example.COM. ") == "ads.example.com"
    assert validate_blocklist_url("https://big.oisd.nl/domainswild") == "https://big.oisd.nl/domainswild"
    assert validate_pause_duration("15m") == "15m"
    assert get_upstream_preset("cloudflare").servers == ("1.1.1.1", "1.0.0.1")

    with pytest.raises(ValueError):
        validate_domain("example.com; rm -rf /")
    with pytest.raises(ValueError):
        validate_blocklist_url("file:///etc/passwd")
    with pytest.raises(ValueError):
        validate_pause_duration("5m && id")


def test_parse_pihole_versions_detects_available_updates() -> None:
    sample = (
        "Core version is v6.6 (Latest: v6.7)\n"
        "Web version is v6.6.1 (Latest: v6.6.1)\n"
        "FTL version is v6.9 (Latest: v6.9.1)\n"
    )
    parsed = parse_pihole_versions(sample)
    assert parsed["core"]["update_available"] is True
    assert parsed["web"]["update_available"] is False
    assert parsed["ftl"]["latest"] == "v6.9.1"


def test_dry_run_controls_build_expected_whitelisted_commands(tmp_path: Path) -> None:
    client = PiholeClient(dry_run=True, use_sudo=True)

    res_pause = client.disable_blocking("5m")
    assert res_pause.ok and res_pause.dry_run
    assert res_pause.command[-2:] == ["pihole-disable", "5m"]

    res_up = client.set_upstream_preset("quad9")
    assert res_up.ok
    assert res_up.command[-2] == "pihole-set-upstreams"
    assert "9.9.9.9" in res_up.command[-1]

    res_allow = client.allow_domain("Safe.Site.Org")
    assert res_allow.command[-2:] == ["pihole-allow", "safe.site.org"]


def test_metrics_recent_blocked_history_and_lists_read_from_pihole_dbs(tmp_path: Path) -> None:
    ftl_db, grav_db = _create_fake_pihole_dbs(tmp_path)
    client = PiholeClient(dry_run=True, ftl_db_path=ftl_db, gravity_db_path=grav_db)

    summary = client.get_summary_metrics()
    assert summary.total_queries_24h == 4
    assert summary.blocked_queries_24h == 3
    assert summary.percent_blocked_24h == 75.0
    assert summary.active_clients_24h == 2
    assert summary.domains_on_blocklists == 2  # Distinct domains in gravity table

    recent = client.get_recent_blocked_sites(limit=10)
    assert [item["domain"] for item in recent] == [
        "doubleclick.net",
        "telemetry.bad.io",
        "ads.tracker.net",
    ]

    history = client.get_hourly_history(hours=24)
    assert len(history) >= 1
    assert sum(bucket["blocked"] for bucket in history) == 3

    lists = client.get_managed_lists()
    assert len(lists["blocklists"]) == 1
    assert lists["allowlist"][0]["domain"] == "good.example.com"
    assert lists["denylist"][0]["domain"] == "bad.example.com"
