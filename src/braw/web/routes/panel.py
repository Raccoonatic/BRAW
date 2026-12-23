# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    panel.py                                       ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 22:05:54 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 22:06:44 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Routes for the dynamic Next Steps onboarding wizard and Main Control Panel."""

from __future__ import annotations

from typing import Any

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from braw.core.installer import run_pihole_installation
from braw.core.jobs import ActionLockedError, JobContext, JobManager
from braw.core.network import discover_network
from braw.core.paths import BrawPaths
from braw.core.pihole_client import PiholeClient
from braw.core.pihole_config import UPSTREAM_PRESETS
from braw.core.storage import BrawStore
from braw.core.system import collect_inspection_report
from braw.routers.manual import assess_router
from braw.web.auth import login_required

panel_bp = Blueprint("panel", __name__)


def _services() -> tuple[BrawPaths, BrawStore, JobManager, PiholeClient]:
    """Pull shared core engine instances attached to the Flask app."""
    cfg = current_app.config
    return cfg["BRAW_PATHS"], cfg["BRAW_STORE"], cfg["BRAW_JOBS"], cfg["BRAW_PIHOLE"]


def _reject_if_locked(jobs: JobManager) -> bool:
    """Flash a friendly notice and return True if another mutating task is active."""
    active = jobs.get_active_job()
    if active is not None:
        flash(f"Please wait — '{active['name']}' is currently running.", "warning")
        return True
    return False


@panel_bp.get("/")
@login_required
def home() -> Any:
    """Show Next Steps during setup, or Main Control Panel once setup is complete."""
    _, store, _, _ = _services()
    setup_complete = bool(store.get_state("setup_complete", False))
    view_override = request.args.get("view", "").strip().lower()

    if view_override == "setup" or (not setup_complete and view_override != "panel"):
        return _render_next_steps()
    return _render_control_panel()


def _render_next_steps() -> Any:
    _, store, _, pihole = _services()
    inspection = collect_inspection_report(check_network=True)
    network = discover_network(check_gateway=True)
    router_assessment = assess_router(network, probe_ports=False)
    selected_upstream = str(store.get_state("upstream_dns", "cloudflare"))

    return render_template(
        "next_steps.html",
        inspection=inspection,
        network=network,
        router_assessment=router_assessment,
        presets=UPSTREAM_PRESETS.values(),
        selected_upstream=selected_upstream,
        pihole_already_installed=pihole.is_installed(),
    )


def _render_control_panel() -> Any:
    _, _, _, pihole = _services()
    network = discover_network(check_gateway=False)
    router_assessment = assess_router(network, probe_ports=False)

    return render_template(
        "control_panel.html",
        summary=pihole.get_summary_metrics(),
        recent_blocked=pihole.get_recent_blocked_sites(limit=10),
        lists=pihole.get_managed_lists(),
        router_assessment=router_assessment,
        network=network,
    )


@panel_bp.post("/setup/install")
@login_required
def start_install() -> Any:
    """Launch idempotent Pi-hole setup in the background under the server-side lock."""
    paths, store, jobs, pihole = _services()
    upstream = request.form.get("upstream", "cloudflare").strip().lower()
    if upstream not in UPSTREAM_PRESETS:
        flash("Please choose a valid upstream DNS provider.", "danger")
        return redirect(url_for("panel.home", view="setup"))

    dry_run = bool(current_app.config.get("BRAW_DRY_RUN", False))

    def worker(ctx: JobContext) -> None:
        report = run_pihole_installation(
            paths,
            store,
            pihole,
            upstream_preset=upstream,
            dry_run=dry_run,
            job_ctx=ctx,
        )
        if report.overall_status == "Failed":
            raise RuntimeError("Pi-hole installation halted. Inspect Notifications for details.")

    try:
        jobs.start_job(
            "Installing & Configuring Pi-hole",
            worker,
            component="installer",
            initial_step="Checking system compatibility...",
        )
        flash("Pi-hole installation started.", "info")
    except ActionLockedError as exc:
        flash(str(exc), "warning")

    return redirect(url_for("panel.home", view="setup"))


@panel_bp.post("/panel/blocking")
@login_required
def toggle_blocking() -> Any:
    """Enable blocking, disable blocking indefinitely, or start a timed pause."""
    _, _, jobs, pihole = _services()
    if _reject_if_locked(jobs):
        return redirect(url_for("panel.home", view="panel"))

    action = request.form.get("action", "").strip().lower()
    duration = request.form.get("duration", "").strip().lower() or None

    try:
        if action == "enable":
            res = pihole.enable_blocking()
            msg = "Ad-blocking enabled."
        elif action == "disable":
            res = pihole.disable_blocking(duration=duration)
            msg = f"Ad-blocking paused for {duration}." if duration else "Ad-blocking disabled."
        else:
            flash("Unknown blocking action.", "danger")
            return redirect(url_for("panel.home", view="panel"))
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("panel.home", view="panel"))

    if res.ok:
        flash(f"[DRY-RUN] {msg}" if res.dry_run else msg, "success")
    else:
        flash(res.stderr or "Could not update Pi-hole blocking state.", "danger")
    return redirect(url_for("panel.home", view="panel"))


@panel_bp.post("/panel/domain")
@login_required
def manage_domain() -> Any:
    """Add or remove a domain from Pi-hole's Allowlist or Denylist."""
    _, _, jobs, pihole = _services()
    if _reject_if_locked(jobs):
        return redirect(url_for("panel.home", view="panel"))

    list_type = request.form.get("list_type", "").strip().lower()
    operation = request.form.get("operation", "add").strip().lower()
    domain = request.form.get("domain", "").strip()

    try:
        if list_type == "allow" and operation == "add":
            res = pihole.allow_domain(domain)
            msg = f"Added '{domain}' to Allowlist."
        elif list_type == "allow" and operation == "remove":
            res = pihole.remove_allowed_domain(domain)
            msg = f"Removed '{domain}' from Allowlist."
        elif list_type == "deny" and operation == "add":
            res = pihole.deny_domain(domain)
            msg = f"Added '{domain}' to Denylist."
        elif list_type == "deny" and operation == "remove":
            res = pihole.remove_denied_domain(domain)
            msg = f"Removed '{domain}' from Denylist."
        else:
            flash("Invalid list action requested.", "danger")
            return redirect(url_for("panel.home", view="panel"))
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("panel.home", view="panel"))

    flash((f"[DRY-RUN] {msg}" if res.dry_run else msg) if res.ok else (res.stderr or "Domain update failed."), "success" if res.ok else "danger")
    return redirect(url_for("panel.home", view="panel"))


@panel_bp.post("/panel/blocklist")
@login_required
def manage_blocklist() -> Any:
    """Add or remove a blocklist URL and run Gravity in the background under lock."""
    _, _, jobs, pihole = _services()
    operation = request.form.get("operation", "add").strip().lower()
    url = request.form.get("url", "").strip()

    def worker(ctx: JobContext) -> None:
        ctx.update(30, "Updating blocklist subscription and rebuilding Gravity...")
        res = pihole.add_blocklist(url) if operation == "add" else pihole.remove_blocklist(url)
        if not res.ok:
            raise RuntimeError(res.stderr or "Blocklist update failed.")

    try:
        # Validate URL format immediately before acquiring the job lock.
        from braw.core.pihole_config import validate_blocklist_url
        validate_blocklist_url(url)
        label = "Adding Blocklist & Updating Gravity" if operation == "add" else "Removing Blocklist & Updating Gravity"
        jobs.start_job(label, worker, component="pihole", initial_step="Preparing Gravity update...")
        flash(f"{label} started.", "info")
    except ValueError as exc:
        flash(str(exc), "danger")
    except ActionLockedError as exc:
        flash(str(exc), "warning")

    return redirect(url_for("panel.home", view="panel"))


@panel_bp.post("/panel/gravity")
@login_required
def run_gravity() -> Any:
    """Rebuild Pi-hole's Gravity blocklist database under the blocking overlay."""
    _, _, jobs, pihole = _services()

    def worker(ctx: JobContext) -> None:
        ctx.update(40, "Downloading latest adlists and rebuilding gravity.db...")
        res = pihole.update_gravity()
        if not res.ok:
            raise RuntimeError(res.stderr or "Gravity update failed.")

    try:
        jobs.start_job("Updating Gravity Blocklists", worker, component="pihole", initial_step="Starting Gravity...")
        flash("Gravity update started.", "info")
    except ActionLockedError as exc:
        flash(str(exc), "warning")

    return redirect(url_for("panel.home", view="panel"))


@panel_bp.post("/panel/restart-dns")
@login_required
def restart_dns() -> Any:
    """Reload Pi-hole's DNS engine safely."""
    _, _, jobs, pihole = _services()
    if _reject_if_locked(jobs):
        return redirect(url_for("panel.home", view="panel"))

    res = pihole.restart_dns()
    if res.ok:
        flash("[DRY-RUN] DNS reload simulated." if res.dry_run else "Pi-hole DNS engine restarted.", "success")
    else:
        flash(res.stderr or "Failed to restart DNS engine.", "danger")
    return redirect(url_for("panel.home", view="panel"))


@panel_bp.post("/panel/reboot")
@login_required
def reboot_pi() -> Any:
    """Schedule a safe Raspberry Pi reboot (called by braw-ui.js reconnect overlay)."""
    _, _, jobs, pihole = _services()
    if jobs.get_active_job() is not None:
        return jsonify({"ok": False, "error": "Another task is currently running."}), 409

    res = pihole.reboot_pi()
    if not res.ok:
        return jsonify({"ok": False, "error": res.stderr or "Could not schedule reboot."}), 500
    return jsonify({"ok": True, "dry_run": res.dry_run})
