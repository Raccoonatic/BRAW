# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_installer_diagnostics.py                  ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 21:12:48 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 21:12:59 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated unit tests for braw.core.installer and braw.core.diagnostics."""

from __future__ import annotations

import json
from pathlib import Path

from braw.core.diagnostics import (
    DiagnosticCheck,
    DiagnosticReport,
    export_diagnostic_report,
    format_diagnostic_report,
    is_blocked_dns_answer,
    parse_dig_output,
)
from braw.core.installer import run_pihole_installation
from braw.core.network import NetworkSnapshot
from braw.core.paths import BrawPaths
from braw.core.pihole_client import PiholeClient
from braw.core.storage import BrawStore
from braw.core.system import HardwareInfo, InspectionReport, OperatingSystemInfo


def _make_report(overall: str = "Working") -> InspectionReport:
    return InspectionReport(
        timestamp_utc="2026-12-23T21:00:00+00:00",
        overall_status=overall,
        hardware=HardwareInfo(
            model="Raspberry Pi 4 Model B",
            is_raspberry_pi=True,
            architecture="aarch64",
            bitness=64,
            cpu_cores=4,
            ram_total_mb=4096,
            ram_available_mb=3500,
            disk_total_gb=64.0,
            disk_free_gb=55.0,
            cpu_temp_c=45.0,
            interfaces=[],
        ),
        operating_system=OperatingSystemInfo(
            pretty_name="Debian GNU/Linux 13 (trixie)",
            os_id="debian",
            version_id="13",
            version_codename="trixie",
            kernel_release="6.12",
            python_version="3.13",
            package_manager="apt-get",
            internet_reachable=True,
            pihole_installed=False,
            port_53_in_use=False,
            port_8085_in_use=False,
        ),
        checks=[],
    )


def _make_network() -> NetworkSnapshot:
    return NetworkSnapshot(
        timestamp_utc="2026-12-23T21:00:00+00:00",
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
        ipv4_dns_servers=["192.168.1.1"],
        ipv6_dns_servers=[],
        ipv6_dns_detected=False,
    )


def test_installer_dry_run_saves_report_and_does_not_mark_setup_complete(
    tmp_path: Path, monkeypatch
) -> None:
    paths = BrawPaths(tmp_path / "etc", tmp_path / "lib", tmp_path / "log")
    store = BrawStore(paths.db_path)
    client = PiholeClient(dry_run=True)

    monkeypatch.setattr("braw.core.installer.collect_inspection_report", lambda **_: _make_report())
    monkeypatch.setattr("braw.core.installer.discover_network", lambda **_: _make_network())
    monkeypatch.setattr(client, "is_installed", lambda: False)

    report = run_pihole_installation(
        paths,
        store,
        client,
        upstream_preset="cloudflare",
        dry_run=True,
    )

    assert report.dry_run is True
    assert report.pihole_installed is True
    assert report.network_wide_configured is False
    assert store.get_state("setup_complete") is None
    saved = json.loads((paths.state_dir / "installation-report.json").read_text(encoding="utf-8"))
    assert saved["upstream_preset"] == "cloudflare"


def test_installer_halts_safely_on_unsupported_hardware(tmp_path: Path, monkeypatch) -> None:
    paths = BrawPaths(tmp_path / "etc", tmp_path / "lib", tmp_path / "log")
    store = BrawStore(paths.db_path)
    client = PiholeClient(dry_run=True)

    monkeypatch.setattr(
        "braw.core.installer.collect_inspection_report",
        lambda **_: _make_report(overall="Unsupported"),
    )

    report = run_pihole_installation(paths, store, client, dry_run=True)
    assert report.overall_status == "Failed"
    assert report.pihole_installed is False
    assert len(report.steps) == 1


def test_installer_is_idempotent_when_pihole_already_installed(tmp_path: Path, monkeypatch) -> None:
    paths = BrawPaths(tmp_path / "etc", tmp_path / "lib", tmp_path / "log")
    store = BrawStore(paths.db_path)
    client = PiholeClient(dry_run=True)

    monkeypatch.setattr("braw.core.installer.collect_inspection_report", lambda **_: _make_report())
    monkeypatch.setattr("braw.core.installer.discover_network", lambda **_: _make_network())
    monkeypatch.setattr(client, "is_installed", lambda: True)

    report = run_pihole_installation(paths, store, client, upstream_preset="quad9", dry_run=True)
    install_step = next(s for s in report.steps if s.step == "Pi-hole Installation")
    assert install_step.status == "Skipped"


def test_dig_parsers_and_sanitized_diagnostic_export(tmp_path: Path) -> None:
    assert parse_dig_output("93.184.216.34\n\n") == ["93.184.216.34"]
    assert is_blocked_dns_answer(["0.0.0.0"]) is True
    assert is_blocked_dns_answer(["93.184.216.34"]) is False

    report = DiagnosticReport(
        timestamp_utc="2026-12-23T21:10:00+00:00",
        braw_version="0.1.0",
        overall_status="Needs attention",
        pihole_ready_on_pi=True,
        network_wide_ready=False,
        checks=[
            DiagnosticCheck(
                name="Sample Check",
                status="Working",
                summary="Connected cleanly password=DoNotLeakMe",
            )
        ],
        updates_available={"core": {"current": "v6.6", "latest": "v6.7", "update_available": True}},
    )

    rendered = format_diagnostic_report(report)
    assert "DoNotLeakMe" not in rendered
    assert "[REDACTED]" in rendered
    assert "UPDATE AVAILABLE" in rendered

    out_file = export_diagnostic_report(report, tmp_path / "diagnostic-report.txt")
    assert out_file.is_file()
