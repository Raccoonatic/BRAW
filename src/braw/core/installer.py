# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    installer.py                                   ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 21:11:23 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 19:18:36 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Idempotent Pi-hole deployment workflow with dry-run support and verification."""

from __future__ import annotations

import logging
import shutil
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from braw.core.backup import create_backup
from braw.core.jobs import JobContext
from braw.core.logger import log_and_notify
from braw.core.network import discover_network, save_network_snapshot
from braw.core.paths import BrawPaths
from braw.core.pihole_client import PiholeClient
from braw.core.pihole_config import get_upstream_preset
from braw.core.storage import BrawStore
from braw.core.system import (
    collect_inspection_report,
    save_inspection_snapshots,
    write_json_atomic,
)
from braw.routers.manual import assess_router, save_router_assessment


@dataclass(frozen=True)
class StepOutcome:
    """Result of one discrete installation stage."""

    step: str
    status: str  # "Working", "Needs attention", "Failed", or "Skipped"
    detail: str


@dataclass(frozen=True)
class InstallReport:
    """Summary saved to /var/lib/pihole-deployer/installation-report.json."""

    timestamp_utc: str
    dry_run: bool
    upstream_preset: str
    pihole_installed: bool
    network_wide_configured: bool
    overall_status: str  # "Working", "Needs attention", or "Failed"
    steps: list[StepOutcome]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def sync_pihole_password(
    client: PiholeClient,
    password: str,
) -> tuple[bool, str]:
    """Pass the user's password privately via stdin to `pihole setpassword` (never logged)."""
    if client.dry_run:
        return True, "[DRY-RUN] Would sync Pi-hole native admin password via stdin."

    cmd = (["sudo", "-n"] if client.use_sudo else []) + [
        str(client.helper_script),
        "pihole-set-password",
    ]
    try:
        proc = subprocess.run(
            cmd,
            input=f"{password}\n",
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode == 0:
            return True, "Pi-hole native admin password synced with BRAW login."
        return False, proc.stderr.strip() or "Failed to sync Pi-hole admin password."
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)


def verify_local_dns_resolution(server_ip: str = "127.0.0.1", domain: str = "example.com") -> bool:
    """Run a quick `dig` lookup against Pi-hole to verify DNS actually resolves."""
    if not shutil.which("dig"):
        return False
    try:
        proc = subprocess.run(
            ["dig", f"@{server_ip}", domain, "+short", "+time=3", "+tries=1"],
            capture_output=True,
            text=True,
            timeout=6,
            check=False,
        )
        return proc.returncode == 0 and bool(proc.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        return False


def verify_unbound_resolution(domain: str = "pi-hole.net") -> bool:
    """Run a direct `dig` lookup against Unbound on 127.0.0.1:5335."""
    if not shutil.which("dig"):
        return False
    try:
        proc = subprocess.run(
            ["dig", "@127.0.0.1", "-p", "5335", domain, "+short", "+time=5", "+tries=1"],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        return proc.returncode == 0 and bool(proc.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        return False


def _summarize_command_error(stdout: str, stderr: str, fallback: str) -> str:
    """Return a concise, human-readable tail prioritizing stderr when a helper command fails."""
    combined = "\n".join(part for part in (stdout.strip(), stderr.strip()) if part)
    lines = [line.strip() for line in combined.splitlines() if line.strip()]
    if not lines:
        return fallback
    tail = " | ".join(lines[-4:])
    return tail[:420]


def run_pihole_installation(
    paths: BrawPaths,
    store: BrawStore,
    client: PiholeClient,
    *,
    upstream_preset: str = "unbound",
    admin_password: str | None = None,
    dry_run: bool = False,
    job_ctx: JobContext | None = None,
    logger: logging.Logger | None = None,
    mark_setup_complete: bool = True,
) -> InstallReport:
    """Execute BRAW's safe, idempotent Pi-hole deployment sequence."""
    log = logger or logging.getLogger("braw.installer")
    preset = get_upstream_preset(upstream_preset)
    effective_dry_run = dry_run or client.dry_run
    steps: list[StepOutcome] = []
    raw_outputs: list[str] = []

    def record_output(stage_name: str, stdout: str, stderr: str) -> None:
        parts = []
        if stderr.strip():
            parts.append("STDERR:\n" + stderr.strip())
        if stdout.strip():
            parts.append("STDOUT:\n" + stdout.strip())
        if parts:
            raw_outputs.append(f"--- {stage_name} ---\n" + "\n\n".join(parts))

    def report_progress(pct: int, msg: str) -> None:
        if job_ctx is not None:
            job_ctx.update(pct, msg)

    paths.ensure_dirs()

    # Stage 1: System & Hardware Compatibility Check
    report_progress(10, "Inspecting hardware and operating system compatibility")
    inspection = collect_inspection_report(check_network=True)
    save_inspection_snapshots(inspection, paths.state_dir)

    if inspection.overall_status == "Unsupported":
        steps.append(
            StepOutcome(
                step="System Compatibility",
                status="Failed",
                detail="Hardware or OS does not meet minimum requirements. Installation halted safely.",
            )
        )
        return _finalize_report(paths, store, log, effective_dry_run, preset.key, False, False, steps)

    steps.append(
        StepOutcome(
            step="System Compatibility",
            status=inspection.overall_status,
            detail=f"Detected {inspection.hardware.model} ({inspection.hardware.architecture}).",
        )
    )

    # Stage 2: Network Discovery
    report_progress(25, "Discovering active network interface, IP, and gateway")
    network = discover_network(check_gateway=True)
    save_network_snapshot(network, paths.state_dir)
    steps.append(
        StepOutcome(
            step="Network Discovery",
            status="Working" if network.ipv4_address else "Needs attention",
            detail=f"Interface {network.active_interface or 'none'} at IP {network.ipv4_address or 'unknown'}.",
        )
    )

    # Stage 3: Idempotent Pi-hole Installation
    already_installed = client.is_installed()
    if already_installed:
        report_progress(50, "Existing Pi-hole installation detected — skipping reinstall")
        steps.append(
            StepOutcome(
                step="Pi-hole Installation",
                status="Skipped",
                detail="Pi-hole is already installed; keeping existing setup intact (idempotent).",
            )
        )
        pihole_ok = True
    else:
        report_progress(45, "Installing Pi-hole using official unattended installer")
        res = client._run_helper("pihole-install", timeout=600)
        pihole_ok = res.ok
        steps.append(
            StepOutcome(
                step="Pi-hole Installation",
                status="Working" if res.ok else "Failed",
                detail=res.stdout if res.dry_run else (
                    "Pi-hole installed cleanly."
                    if res.ok
                    else _summarize_command_error(res.stdout, res.stderr, "Installer exited with an error.")
                ),
            )
        )
        if not res.ok:
            record_output("Pi-hole Installation", res.stdout, res.stderr)
            return _finalize_report(
                paths, store, log, effective_dry_run, preset.key, False, False, steps,
                raw_outputs=raw_outputs, job_ctx=job_ctx,
            )

    # Stage 4: Install & Configure Local Unbound Recursive DNS (default standalone stack)
    if preset.key == "unbound":
        report_progress(58, "Installing & configuring Unbound recursive DNS (127.0.0.1#5335)")
        ub_res = client.install_unbound()
        if not ub_res.ok:
            steps.append(
                StepOutcome(
                    step="Unbound Recursive DNS",
                    status="Failed",
                    detail=_summarize_command_error(ub_res.stdout, ub_res.stderr, "Unbound installation failed."),
                )
            )
            record_output("Unbound Recursive DNS", ub_res.stdout, ub_res.stderr)
            return _finalize_report(
                paths, store, log, effective_dry_run, preset.key, pihole_ok, False, steps,
                raw_outputs=raw_outputs, job_ctx=job_ctx,
            )

        ub_detail = ub_res.stdout if ub_res.dry_run else "Unbound configured on 127.0.0.1#5335 with DNSSEC."
        ub_status = "Working"
        if not effective_dry_run and not verify_unbound_resolution():
            ub_status = "Needs attention"
            ub_detail = "Unbound started, but direct test lookup on port 5335 did not answer yet."
        steps.append(StepOutcome(step="Unbound Recursive DNS", status=ub_status, detail=ub_detail))

    # Stage 5: Pre-change Backup & Upstream DNS Configuration
    report_progress(68, f"Configuring upstream DNS ({preset.label})")
    pihole_toml = Path("/etc/pihole/pihole.toml")
    if not effective_dry_run and pihole_toml.is_file():
        create_backup(paths.backups_dir, [pihole_toml], label="pre-upstream-dns", reason=f"Set upstream {preset.key}")

    up_res = client.set_upstream_preset(preset.key)
    steps.append(
        StepOutcome(
            step="Upstream DNS",
            status="Working" if up_res.ok else "Failed",
            detail=up_res.stdout if up_res.dry_run else (
                f"Configured {preset.label} ({', '.join(preset.servers)})."
                if up_res.ok
                else _summarize_command_error(up_res.stdout, up_res.stderr, "Failed to apply upstream DNS.")
            ),
        )
    )

    # Stage 6: Import Firebog Verified Green Blocklists & Rebuild Gravity
    report_progress(76, "Importing Firebog green blocklists and rebuilding Gravity")
    fb_res = client.import_firebog_green_lists()
    steps.append(
        StepOutcome(
            step="Firebog Green Blocklists",
            status="Working" if fb_res.ok else "Needs attention",
            detail=fb_res.stdout if fb_res.dry_run else (
                "Imported Firebog verified green blocklists and updated Gravity."
                if fb_res.ok
                else _summarize_command_error(
                    fb_res.stdout,
                    fb_res.stderr,
                    "Could not fetch Firebog lists right now; Pi-hole default blocklist remains active.",
                )
            ),
        )
    )

    # Stage 7: Optional Pi-hole Native Admin Password Sync
    if admin_password:
        report_progress(75, "Syncing Pi-hole native admin password")
        pw_ok, pw_detail = sync_pihole_password(client, admin_password)
        steps.append(
            StepOutcome(
                step="Admin Password Sync",
                status="Working" if pw_ok else "Needs attention",
                detail=pw_detail,
            )
        )

    # Stage 6: Live DNS Verification
    report_progress(85, "Verifying DNS resolution through Pi-hole")
    if effective_dry_run:
        steps.append(
            StepOutcome(
                step="DNS Verification",
                status="Skipped",
                detail="[DRY-RUN] Live `dig @127.0.0.1 example.com` verification skipped.",
            )
        )
    else:
        dns_ok = verify_local_dns_resolution()
        steps.append(
            StepOutcome(
                step="DNS Verification",
                status="Working" if dns_ok else "Needs attention",
                detail="Pi-hole resolved example.com successfully." if dns_ok else (
                    "Local DNS lookup did not return an answer yet; run Diagnostics to inspect."
                ),
            )
        )

    # Stage 7: Router Assessment (Never blocks installation)
    report_progress(95, "Assessing router integration and generating next steps")
    router_assessment = assess_router(network, probe_ports=True)
    save_router_assessment(router_assessment, paths.config_dir)
    network_wide = router_assessment.dns_distribution.status == "Working"
    steps.append(
        StepOutcome(
            step="Router Configuration",
            status="Working" if network_wide else "Needs attention",
            detail=(
                "Network DNS is already pointing to Pi-hole."
                if network_wide
                else "Pi-hole is ready on the Pi. Complete the guided Router steps to protect all devices."
            ),
        )
    )

    if not effective_dry_run and pihole_ok:
        store.set_state("pihole_installed", True)
        store.set_state("upstream_dns", preset.key)
        if mark_setup_complete:
            store.set_state("setup_complete", True)

    if not up_res.ok:
        record_output("Upstream DNS", up_res.stdout, up_res.stderr)
    if not fb_res.ok:
        record_output("Firebog Green Blocklists", fb_res.stdout, fb_res.stderr)

    return _finalize_report(
        paths, store, log, effective_dry_run, preset.key, pihole_ok, network_wide, steps,
        raw_outputs=raw_outputs, job_ctx=job_ctx,
    )


def _finalize_report(
    paths: BrawPaths,
    store: BrawStore,
    logger: logging.Logger,
    dry_run: bool,
    upstream_key: str,
    pihole_installed: bool,
    network_wide: bool,
    steps: list[StepOutcome],
    *,
    raw_outputs: list[str] | None = None,
    job_ctx: JobContext | None = None,
) -> InstallReport:
    statuses = {s.status for s in steps}
    if "Failed" in statuses:
        overall = "Failed"
    elif "Needs attention" in statuses:
        overall = "Needs attention"
    else:
        overall = "Working"

    report = InstallReport(
        timestamp_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        dry_run=dry_run,
        upstream_preset=upstream_key,
        pihole_installed=pihole_installed,
        network_wide_configured=network_wide,
        overall_status=overall,
        steps=steps,
    )
    write_json_atomic(paths.state_dir / "installation-report.json", report.to_dict(), mode=0o644)

    if not dry_run:
        failed_steps = [s for s in steps if s.status == "Failed"]
        if overall == "Failed":
            likely_cause = f"{failed_steps[0].step}: {failed_steps[0].detail}" if failed_steps else ""
            next_step = "Inspect the failure detail above or run Diagnostics before retrying installation."
        elif network_wide:
            likely_cause = ""
            next_step = ""
        else:
            likely_cause = ""
            next_step = "Follow the guided Router steps to finish pointing your home network to Pi-hole."

        summary_lines = [
            f"Upstream resolver : {upstream_key}",
            f"Pi-hole installed : {'Yes' if pihole_installed else 'No'}",
            f"Whole-network DNS : {'Yes' if network_wide else 'Pending'}",
            "",
            "Stage Breakdown:",
            *[f"  [{s.status.upper():<15}] {s.step}: {s.detail}" for s in steps],
        ]
        if raw_outputs:
            summary_lines.extend(["", "Full Command Output:", *raw_outputs])
        extended_details = "\n".join(summary_lines)
        if job_ctx is not None:
            job_ctx.set_details(extended_details)

        log_and_notify(
            store,
            logger,
            level="ERROR" if overall == "Failed" else ("WARNING" if overall == "Needs attention" else "INFO"),
            component="installer",
            operation="pihole_installation",
            message=f"Pi-hole deployment finished with status: {overall}.",
            likely_cause=likely_cause,
            next_step=next_step,
            details=extended_details,
        )

    return report
