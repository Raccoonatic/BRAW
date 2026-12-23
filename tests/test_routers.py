# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_routers.py                                ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 20:50:19 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 20:50:44 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated unit tests for braw.routers discovery and manual adapter."""

from __future__ import annotations

import json
from pathlib import Path

from braw.core.network import NetworkSnapshot
from braw.routers.base import RouterInfo
from braw.routers.discovery import identify_manufacturer, parse_neighbor_mac
from braw.routers.manual import ManualRouterAdapter, save_router_assessment


def _sample_network(*, ipv6_dns: bool = False, dns_points_to_pi: bool = False) -> NetworkSnapshot:
    return NetworkSnapshot(
        timestamp_utc="2026-12-23T20:30:00+00:00",
        active_interface="eth0",
        interface_kind="ethernet",
        mac_address="dc:a6:32:aa:bb:cc",
        ipv4_address="192.168.1.120",
        ipv4_subnet="192.168.1.0/24",
        ipv4_is_dhcp=True,
        gateway_ip="192.168.1.1",
        gateway_reachable=True,
        link_speed_mbps=1000,
        ipv6_addresses=[],
        ipv4_dns_servers=["192.168.1.120"] if dns_points_to_pi else ["192.168.1.1"],
        ipv6_dns_servers=["2606:4700:4700::1111"] if ipv6_dns else [],
        ipv6_dns_detected=ipv6_dns,
    )


def test_parse_neighbor_mac_and_identify_manufacturer() -> None:
    sample = json.dumps(
        [
            {"dst": "192.168.1.50", "lladdr": "11:22:33:44:55:66", "state": ["REACHABLE"]},
            {"dst": "192.168.1.1", "lladdr": "CC:CE:1E:AA:BB:CC", "state": ["REACHABLE"]},
        ]
    )
    mac = parse_neighbor_mac(sample, "192.168.1.1")
    assert mac == "cc:ce:1e:aa:bb:cc"
    assert identify_manufacturer(mac) == "AVM FRITZ!Box"
    assert identify_manufacturer("00:11:22:33:44:55") == "Unknown"


def test_manual_adapter_tracks_dhcp_and_dns_separately_with_exact_pi_details() -> None:
    router = RouterInfo(
        gateway_ip="192.168.1.1",
        mac_address="50:c7:bf:01:02:03",
        manufacturer="TP-Link",
        model="Unknown",
        admin_url="http://192.168.1.1",
        open_ports=[80],
        detected_protocols=["HTTP Web UI"],
    )
    assessment = ManualRouterAdapter().assess(router, _sample_network(ipv6_dns=True))

    assert assessment.support_level == "Level 3: Manual"
    assert assessment.dhcp_reservation.status == "Needs attention"
    assert assessment.dns_distribution.status == "Not configured"
    assert any("192.168.1.120" in step.instruction for step in assessment.manual_steps)
    assert any("dc:a6:32:aa:bb:cc" in step.instruction for step in assessment.manual_steps)
    assert any("IPv6" in warning for warning in assessment.warnings)


def test_manual_adapter_detects_when_dns_already_points_to_pi(tmp_path: Path) -> None:
    router = RouterInfo(
        gateway_ip="192.168.1.1",
        mac_address=None,
        manufacturer="Unknown",
        model="Unknown",
        admin_url="http://192.168.1.1",
        open_ports=[],
        detected_protocols=[],
    )
    assessment = ManualRouterAdapter().assess(router, _sample_network(dns_points_to_pi=True))
    assert assessment.dns_distribution.status == "Working"

    saved = save_router_assessment(assessment, tmp_path)
    assert saved.name == "router.json"
    loaded = json.loads(saved.read_text(encoding="utf-8"))
    assert loaded["support_level"] == "Level 3: Manual"
    assert loaded["dns_distribution"]["status"] == "Working"
