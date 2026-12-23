# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    diagnostics.py                                 ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 21:12:01 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 21:12:09 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""End-to-end health diagnostics and sanitized support report generator."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from braw import __version__
from braw.core.logger import redact_secrets
from braw.core.network import discover_network
from braw.core.pihole_client import PiholeClient
from braw.core.system import collect_inspection_report
from braw.routers.manual import assess_router


@dataclass(frozen=True)
class DiagnosticCheck:
    """One verifiable health check result."""

    name: str
    status: str  # "Working", "Needs attention", "Not configured", "Unsupported", "Failed"
    summary: str
    next_step: str = ""


@dataclass(frozen=True)
class DiagnosticReport:
    """Complete BRAW diagnostic snapshot."""

    timestamp_utc: str
    braw_version: str
    overall_status: str
    pihole_ready_on_pi: bool
    network_wide_ready: bool
    checks: list[DiagnosticCheck]
    updates_available: dict[str, dict[str, str | bool]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse_dig_output(raw_stdout: str) -> list[str]:
    """Extract non-empty answer lines from `dig +short` output."""
    return [line.strip() for line in raw_stdout.splitlines() if line.strip()]


def is_blocked_dns_answer(answers: list[str]) -> bool:
    """Return True when a DNS answer is Pi-hole's standard null-blocking address."""
    return any(ans in {"0.0.0.0", "::"} for ans in answers)


def run_dig_query(server_ip: str, domain: str) -> list[str] | None:
    """Run a quick DNS query with `dig`; return None if dig fails or is missing."""
    if not shutil.which("dig"):
        return None
    try:
        proc = subprocess.run(
            ["dig", f"@{server_ip}", domain, "+short", "+time=3", "+tries=1"],
            capture_output=True,
            text=True,
            timeout=6,
            check=False,
        )
        if proc.returncode != 0:
            return None
        return parse_dig_output(proc.stdout)
    except (OSError, subprocess.SubprocessError):
        return None


def run_diagnostics(
    client: PiholeClient | None = None,
    *,
    probe_router: bool = True,
) -> DiagnosticReport:
    """Run all system, network, Pi-hole, DNS, IPv6, and router checks."""
    pihole = client or PiholeClient(dry_run=True)
    checks: list[DiagnosticCheck] = []

    inspection = collect_inspection_report(check_network=True)
    checks.append(
        DiagnosticCheck(
            name="Hardware & OS Compatibility",
            status=inspection.overall_status,
            summary=f"{inspection.hardware.model} — {inspection.operating_system.pretty_name}",
            next_step="" if inspection.overall_status == "Working" else "Review `braw inspect` compatibility notes.",
        )
    )

    network = discover_network(check_gateway=True)
    checks.append(
        DiagnosticCheck(
            name="Gateway & Local Network",
            status="Working" if network.gateway_reachable else "Failed",
            summary=(
                f"IP {network.ipv4_address or 'none'} via {network.active_interface or 'none'}; "
                f"gateway {network.gateway_ip or 'none'} reachable={'Yes' if network.gateway_reachable else 'No'}"
            ),
            next_step="" if network.gateway_reachable else "Verify Ethernet cable or Wi-Fi connection to your router.",
        )
    )

    # IPv6 DNS bypass visibility
    if network.ipv6_dns_detected:
        checks.append(
            DiagnosticCheck(
                name="IPv6 DNS Check",
                status="Needs attention",
                summary=f"IPv6 DNS server(s) detected: {', '.join(network.ipv6_dns_servers)}",
                next_step="If ads still load on phones/laptops, check your router's IPv6 DNS settings or BRAW's FAQ.",
            )
        )
    else:
        checks.append(
            DiagnosticCheck(
                name="IPv6 DNS Check",
                status="Working",
                summary="No competing IPv6 DNS servers detected on this host.",
            )
        )

    # Pi-hole Service & Live Blocking Checks
    pihole_installed = pihole.is_installed()
    blocking = pihole.get_blocking_status() if pihole_installed else None
    pihole_ready = False

    if not pihole_installed:
        checks.append(
            DiagnosticCheck(
                name="Pi-hole Installation",
                status="Not configured",
                summary="Pi-hole is not installed yet.",
                next_step="Run Setup from BRAW's Next Steps screen (or `braw install`).",
            )
        )
    else:
        checks.append(
            DiagnosticCheck(
                name="Pi-hole Filtering Engine",
                status="Working" if blocking is True else ("Needs attention" if blocking is False else "Failed"),
                summary=(
                    "Pi-hole is installed and blocking is ENABLED."
                    if blocking is True
                    else ("Pi-hole is installed but blocking is currently PAUSED/DISABLED." if blocking is False else "Pi-hole status could not be verified.")
                ),
                next_step="" if blocking is True else "Enable blocking or restart DNS from BRAW's Control Panel.",
            )
        )

        allow_answers = run_dig_query("127.0.0.1", "example.com")
        allow_ok = bool(allow_answers)
        checks.append(
            DiagnosticCheck(
                name="DNS Resolution (example.com)",
                status="Working" if allow_ok else "Failed",
                summary=f"Resolved to {', '.join(allow_answers)}" if allow_ok else "No answer returned from 127.0.0.1.",
                next_step="" if allow_ok else "Restart DNS or verify your upstream DNS provider has internet access.",
            )
        )

        block_answers = run_dig_query("127.0.0.1", "doubleclick.net")
        block_ok = bool(block_answers and is_blocked_dns_answer(block_answers))
        checks.append(
            DiagnosticCheck(
                name="Ad-Blocking Test (doubleclick.net)",
                status="Working" if block_ok else "Needs attention",
                summary="Blocked cleanly (0.0.0.0)." if block_ok else f"Returned {block_answers or 'no answer'} (not null-blocked).",
                next_step="" if block_ok else "Update Gravity blocklists or verify blocking is enabled.",
            )
        )
        pihole_ready = bool(blocking is True and allow_ok)

    # Router Integration Status
    router_assessment = assess_router(network, probe_ports=probe_router)
    network_wide_ready = router_assessment.dns_distribution.status == "Working"
    checks.append(
        DiagnosticCheck(
            name="Router DNS Distribution",
            status=router_assessment.dns_distribution.status,
            summary=router_assessment.dns_distribution.summary,
            next_step="" if network_wide_ready else "Follow the guided steps in BRAW's Router section.",
        )
    )

    updates = pihole.check_updates() if pihole_installed else {}
    statuses = {c.status for c in checks}
    if "Failed" in statuses:
        overall = "Failed"
    elif "Needs attention" in statuses or "Not configured" in statuses:
        overall = "Needs attention"
    else:
        overall = "Working"

    return DiagnosticReport(
        timestamp_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        braw_version=__version__,
        overall_status=overall,
        pihole_ready_on_pi=pihole_ready,
        network_wide_ready=network_wide_ready,
        checks=checks,
        updates_available=updates,
    )


def format_diagnostic_report(report: DiagnosticReport) -> str:
    """Render a sanitized, human-readable diagnostic report safe to share for support."""
    lines = [
        f"BRAW Diagnostic Report (v{report.braw_version})",
        "=" * 58,
        f"Generated (UTC)         : {report.timestamp_utc}",
        f"Overall Status          : {report.overall_status}",
        f"Pi-hole Working on Pi   : {'Yes' if report.pihole_ready_on_pi else 'No'}",
        f"Whole Network Protected : {'Yes' if report.network_wide_ready else 'Not yet'}",
        "",
        "Checks:",
    ]
    for check in report.checks:
        lines.append(f"  [{check.status.upper():<15}] {check.name}: {check.summary}")
        if check.next_step:
            lines.append(f"                    Next step: {check.next_step}")

    if report.updates_available:
        lines.extend(["", "Pi-hole Versions:"])
        for comp, info in report.updates_available.items():
            flag = " (UPDATE AVAILABLE)" if info.get("update_available") else " (up to date)"
            lines.append(f"  - {comp.upper():<4}: {info.get('current')} -> latest {info.get('latest')}{flag}")

    return redact_secrets("\n".join(lines) + "\n")


def export_diagnostic_report(report: DiagnosticReport, output_path: Path) -> Path:
    """Write the sanitized diagnostic-report.txt file to disk."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(format_diagnostic_report(report), encoding="utf-8")
    return output_path
