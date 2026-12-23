# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    cli.py                                         ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:13:13 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 19:51:12 by Mapache            ▒ ░██  ██░ ▒           #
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
from braw.core.system import (
    InspectionReport,
    collect_inspection_report,
    save_inspection_snapshots,
)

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

    return 1


if __name__ == "__main__":
    sys.exit(main())
