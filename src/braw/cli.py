# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    cli.py                                         ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:13:13 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 18:06:04 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Command-line interface for BRAW."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from braw import __version__
from braw.core.network import (
    NetworkSnapshot,
    discover_network,
    save_network_snapshot,
)
from braw.core.diagnostics import (
    export_diagnostic_report,
    format_diagnostic_report,
    run_diagnostics,
)
from braw.core.installer import run_pihole_installation
from braw.core.paths import get_paths
from braw.core.pihole_client import PiholeClient
from braw.core.storage import BrawStore
from braw.core.system import (
    InspectionReport,
    collect_inspection_report,
    save_inspection_snapshots,
)
from braw.core.updater import (
    DEFAULT_BRANCH,
    check_for_braw_update,
    run_braw_update,
)
from braw.routers.base import RouterAssessment
from braw.routers.manual import assess_router, save_router_assessment

STATUS_BADGES = {
    "Working": "[WORKING]",
    "Needs attention": "[ATTENTION]",
    "Unsupported": "[UNSUPPORTED]",
}


def format_human_report(report: InspectionReport) -> str:
    """Render an inspection report in clean, beginner-friendly terminal text."""
    hw = report.hardware
    os_info = report.operating_system

    lines = [
        f"BRAW System Inspector v{__version__}",
        "=" * 54,
        f"Overall Status : {STATUS_BADGES.get(report.overall_status, report.overall_status)}",
        f"Device Model   : {hw.model}",
        f"Architecture   : {hw.architecture} ({hw.bitness}-bit, {hw.cpu_cores} cores)",
        f"Operating Sys  : {os_info.pretty_name} (kernel {os_info.kernel_release})",
        f"Python         : {os_info.python_version}",
        f"Memory         : {hw.ram_available_mb} MB available / {hw.ram_total_mb} MB total",
        f"Disk (/)       : {hw.disk_free_gb:.2f} GB free / {hw.disk_total_gb:.2f} GB total",
        f"CPU Temp       : {f'{hw.cpu_temp_c:.1f} C' if hw.cpu_temp_c is not None else 'Not exposed'}",
        "",
        "Network Interfaces:",
    ]

    if hw.interfaces:
        for iface in hw.interfaces:
            lines.append(f"  - {iface.name:<12} type={iface.kind:<8} state={iface.state}")
    else:
        lines.append("  - None detected")

    lines.extend(["", "Compatibility Checks:"])
    for check in report.checks:
        badge = STATUS_BADGES.get(check.status, check.status)
        lines.append(f"  {badge:<13} {check.name}: {check.summary}")
        lines.append(f"                {check.detail}")

    return "\n".join(lines)


def format_network_report(snapshot: NetworkSnapshot) -> str:
    """Render network discovery details in clean, beginner-friendly terminal text."""
    ip_mode = "DHCP (router-assigned)" if snapshot.ipv4_is_dhcp else "Static / Manual"
    if snapshot.ipv4_is_dhcp is None:
        ip_mode = "Unknown"

    speed = f"{snapshot.link_speed_mbps} Mbps" if snapshot.link_speed_mbps else "Not reported (normal on Wi-Fi)"
    v4_dns = ", ".join(snapshot.ipv4_dns_servers) or "None detected"
    v6_dns = ", ".join(snapshot.ipv6_dns_servers) or "None detected"

    lines = [
        f"BRAW Network Discovery v{__version__}",
        "=" * 54,
        f"Active Interface : {snapshot.active_interface or 'None'} ({snapshot.interface_kind})",
        f"MAC Address      : {snapshot.mac_address or 'Unknown'}",
        f"IPv4 Address     : {snapshot.ipv4_address or 'None'} ({ip_mode})",
        f"Subnet           : {snapshot.ipv4_subnet or 'Unknown'}",
        f"Default Gateway  : {snapshot.gateway_ip or 'None'} (reachable: {'Yes' if snapshot.gateway_reachable else 'No'})",
        f"Link Speed       : {speed}",
        f"IPv4 DNS Servers : {v4_dns}",
        f"IPv6 DNS Servers : {v6_dns}",
    ]
    if snapshot.ipv6_dns_detected:
        lines.append("")
        lines.append("[ATTENTION] IPv6 DNS server detected — devices may bypass Pi-hole if IPv6 DNS is not handled.")
    return "\n".join(lines)


def format_router_report(assessment: RouterAssessment) -> str:
    """Render router discovery status and guided manual steps cleanly."""
    r = assessment.router
    protocols = ", ".join(r.detected_protocols) or "None detected"

    lines = [
        f"BRAW Router Assistant v{__version__}",
        "=" * 54,
        f"Support Level    : {assessment.support_level} ({assessment.adapter_name})",
        f"Gateway IP       : {r.gateway_ip or 'Unknown'}",
        f"Router MAC       : {r.mac_address or 'Unknown'}",
        f"Manufacturer     : {r.manufacturer}",
        f"Admin URL        : {r.admin_url or 'Unknown'}",
        f"Open Protocols   : {protocols}",
        "",
        f"Task 1 — DHCP Reservation : [{assessment.dhcp_reservation.status.upper()}]",
        f"  {assessment.dhcp_reservation.summary}",
        f"Task 2 — DNS Distribution : [{assessment.dns_distribution.status.upper()}]",
        f"  {assessment.dns_distribution.summary}",
    ]

    if assessment.warnings:
        lines.extend(["", "Warnings:"])
        for warning in assessment.warnings:
            lines.append(f"  ! {warning}")

    if assessment.manual_steps:
        lines.extend(["", "Next Manual Steps:"])
        for step in assessment.manual_steps:
            lines.append(f"  {step.step_number}. {step.title}")
            lines.append(f"     {step.instruction}")

    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="braw",
        description="BRAW — Beginner-friendly Raspberry Pi Ad-blocking Workbench",
    )
    parser.add_argument("--version", action="version", version=f"braw {__version__}")

    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser(
        "inspect",
        help="Run a read-only hardware, OS, and compatibility check.",
    )
    inspect_parser.add_argument(
        "--json",
        action="store_true",
        help="Output the complete inspection report as JSON.",
    )
    inspect_parser.add_argument(
        "--no-network",
        action="store_true",
        help="Skip the outbound internet connectivity probe.",
    )
    inspect_parser.add_argument(
        "--save-dir",
        type=Path,
        default=None,
        help="Optional directory to save hardware.json and operating-system.json snapshots.",
    )

    network_parser = subparsers.add_parser(
        "network",
        help="Discover active interface, IP, subnet, gateway, MAC, link speed, and DNS.",
    )
    network_parser.add_argument(
        "--json",
        action="store_true",
        help="Output network discovery details as JSON.",
    )
    network_parser.add_argument(
        "--no-ping",
        action="store_true",
        help="Skip the gateway ping reachability check.",
    )
    network_parser.add_argument(
        "--save-dir",
        type=Path,
        default=None,
        help="Optional directory to save network.json snapshot.",
    )

    router_parser = subparsers.add_parser(
        "router",
        help="Identify your gateway router and show DHCP/DNS configuration guidance.",
    )
    router_parser.add_argument(
        "--json",
        action="store_true",
        help="Output router assessment as JSON.",
    )
    router_parser.add_argument(
        "--no-probe",
        action="store_true",
        help="Skip read-only management port probing on the router.",
    )
    router_parser.add_argument(
        "--save-dir",
        type=Path,
        default=None,
        help="Optional directory to save router.json.",
    )

    install_parser = subparsers.add_parser(
        "install",
        help="Run the idempotent Pi-hole installation workflow (supports --dry-run).",
    )
    install_parser.add_argument(
        "--upstream",
        choices=("unbound", "cloudflare", "google", "quad9"),
        default="unbound",
        help="Upstream DNS resolver to configure (default: unbound).",
    )
    install_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview every installation step without modifying the system.",
    )
    install_parser.add_argument(
        "--json",
        action="store_true",
        help="Output the installation report as JSON.",
    )

    diag_parser = subparsers.add_parser(
        "diagnose",
        help="Run end-to-end diagnostics and optionally export a sanitized support report.",
    )
    diag_parser.add_argument(
        "--export",
        type=Path,
        default=None,
        help="Optional file path to save diagnostic-report.txt.",
    )
    diag_parser.add_argument(
        "--json",
        action="store_true",
        help="Output diagnostics as JSON.",
    )

    fx_parser = subparsers.add_parser(
        "fx",
        help="Enable, disable, or inspect the web dashboard's ambient liquid FX.",
    )
    fx_parser.add_argument(
        "action",
        choices=("on", "off", "status"),
        nargs="?",
        default="status",
        help="Turn ambient FX on, off, or check current state.",
    )

    update_parser = subparsers.add_parser(
        "update",
        help="Check for or install the latest BRAW updates from GitHub.",
    )
    update_parser.add_argument(
        "--check",
        action="store_true",
        help="Check GitHub for a newer BRAW commit without modifying any files.",
    )
    update_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview what the updater would do without changing anything.",
    )
    update_parser.add_argument(
        "--branch",
        default=DEFAULT_BRANCH,
        help=f"GitHub branch to track (default: {DEFAULT_BRANCH}).",
    )
    update_parser.add_argument(
        "--json",
        action="store_true",
        help="Output --check results as JSON.",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "inspect":
        report = collect_inspection_report(check_network=not args.no_network)

        if args.save_dir is not None:
            hw_path, os_path = save_inspection_snapshots(report, args.save_dir)
            if not args.json:
                print(f"Saved snapshots: {hw_path} and {os_path}\n")

        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            print(format_human_report(report))

        return 0 if report.overall_status != "Unsupported" else 2

    if args.command == "network":
        snapshot = discover_network(check_gateway=not args.no_ping)

        if args.save_dir is not None:
            net_path = save_network_snapshot(snapshot, args.save_dir)
            if not args.json:
                print(f"Saved snapshot: {net_path}\n")

        if args.json:
            print(json.dumps(snapshot.to_dict(), indent=2))
        else:
            print(format_network_report(snapshot))

        return 0 if snapshot.active_interface else 1

    if args.command == "router":
        network_snap = discover_network(check_gateway=True)
        assessment = assess_router(network_snap, probe_ports=not args.no_probe)

        if args.save_dir is not None:
            router_path = save_router_assessment(assessment, args.save_dir)
            if not args.json:
                print(f"Saved router assessment: {router_path}\n")

        if args.json:
            print(json.dumps(assessment.to_dict(), indent=2))
        else:
            print(format_router_report(assessment))

        return 0

    if args.command == "install":
        paths = get_paths()
        paths.ensure_dirs()
        store = BrawStore(paths.db_path)
        client = PiholeClient(dry_run=args.dry_run)
        report = run_pihole_installation(
            paths,
            store,
            client,
            upstream_preset=args.upstream,
            dry_run=args.dry_run,
        )
        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            mode_label = " (DRY-RUN)" if report.dry_run else ""
            print(f"BRAW Pi-hole Installation{mode_label} — {report.overall_status}")
            print("=" * 54)
            for item in report.steps:
                print(f"  [{item.status.upper():<15}] {item.step}: {item.detail}")
        return 0 if report.overall_status != "Failed" else 1

    if args.command == "diagnose":
        diag = run_diagnostics()
        if args.export is not None:
            saved = export_diagnostic_report(diag, args.export)
            if not args.json:
                print(f"Exported sanitized report to: {saved}\n")
        if args.json:
            print(json.dumps(diag.to_dict(), indent=2))
        else:
            print(format_diagnostic_report(diag))
        return 0 if diag.overall_status != "Failed" else 1

    if args.command == "fx":
        paths = get_paths()
        paths.ensure_dirs()
        store = BrawStore(paths.db_path)
        if args.action == "on":
            store.set_state("ambient_fx_enabled", True)
            print("Ambient FX enabled. Refresh your browser to apply.")
        elif args.action == "off":
            store.set_state("ambient_fx_enabled", False)
            print("Ambient FX disabled. Refresh your browser to apply.")
        else:
            current = bool(store.get_state("ambient_fx_enabled", True))
            print(f"Ambient FX is currently: {'ON' if current else 'OFF'}")
        return 0

    if args.command == "update":
        paths = get_paths()
        try:
            if args.check:
                result = check_for_braw_update(paths.state_dir, branch=args.branch)
                if args.json:
                    print(json.dumps(result.to_dict(), indent=2))
                elif not result.reachable or result.remote is None:
                    print(f"Could not reach GitHub right now: {result.error or 'unknown error'}")
                    return 1
                else:
                    r = result.remote
                    installed_short = result.installed_sha[:7] if result.installed_sha else "unknown (initial install)"
                    print(f"BRAW Update Check ({r.repo} @ {r.branch})")
                    print("=" * 54)
                    print(f"Installed commit : {installed_short}")
                    print(f"Latest on GitHub : {r.short_sha} — {r.message}")
                    if r.date_utc:
                        print(f"Published (UTC)  : {r.date_utc}")
                    if result.update_available is False:
                        print("\nStatus: Up to date! No update needed.")
                    elif result.update_available is True:
                        print("\nStatus: Update available! Run `braw update` to install.")
                    else:
                        print("\nStatus: Run `braw update` anytime to sync with the latest GitHub snapshot.")
                return 0 if result.reachable else 1

            return run_braw_update(branch=args.branch, dry_run=args.dry_run)
        except ValueError as exc:
            print(f"Error: {exc}")
            return 2

    return 1


if __name__ == "__main__":
    sys.exit(main())
