# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    panel.py                                       ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 22:05:54 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 18:24:38 by Mapache            ▒ ░██  ██░ ▒           #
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

from braw.core.installer import run_pihole_installation, verify_local_dns_resolution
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


def _build_tutorial_state(
    store: BrawStore,
    pihole: PiholeClient,
    inspection: Any,
    network: Any,
    router_assessment: Any,
) -> dict[str, Any]:
    """Compute ordered completed / active / upcoming cards for the guided setup tutorial."""
    setup_complete = bool(store.get_state("setup_complete", False))
    pihole_ready = bool(store.get_state("tutorial_step_2", False)) or setup_complete
    pi_ready = bool(store.get_state("tutorial_step_1", False)) or pihole_ready
    dhcp_done = bool(store.get_state("tutorial_step_3", False)) or setup_complete
    dns_done = bool(store.get_state("tutorial_step_4", False)) or setup_complete

    upstream_key = str(store.get_state("upstream_dns", "unbound"))
    upstream_label = UPSTREAM_PRESETS[upstream_key].label if upstream_key in UPSTREAM_PRESETS else upstream_key

    steps = [
        {
            "number": 1,
            "key": "pi",
            "title": "Check Your Raspberry Pi",
            "done": pi_ready,
            "summary": f"{inspection.hardware.model} • Ready",
        },
        {
            "number": 2,
            "key": "pihole",
            "title": "Install Pi-hole Ad-Blocker",
            "done": pihole_ready,
            "summary": f"Pi-hole active • Upstream: {upstream_label}",
        },
        {
            "number": 3,
            "key": "dhcp",
            "title": "Keep Your Pi's IP Permanent",
            "done": dhcp_done,
            "summary": f"Pi IP {network.ipv4_address or 'detected'} confirmed",
        },
        {
            "number": 4,
            "key": "dns",
            "title": "Point Your Network to Pi-hole",
            "done": dns_done,
            "summary": (
                f"Router DNS pointed to {network.ipv4_address}"
                if router_assessment.dns_distribution.status == "Working"
                else "Network setup completed"
            ),
        },
    ]

    active_number = next((s["number"] for s in steps if not s["done"]), 5)
    return {
        "steps": steps,
        "completed": [s for s in steps if s["number"] < active_number],
        "active_number": active_number,
        "upcoming": [s for s in steps if s["number"] > active_number],
        "all_complete": active_number == 5,
    }


def _verify_response(ok: bool, message: str, *, all_complete: bool = False) -> Any:
    """Return JSON for smooth tutorial JS transitions, or redirect for plain form posts."""
    wants_json = (
        request.headers.get("X-Requested-With") == "fetch"
        or "application/json" in request.headers.get("Accept", "")
    )
    if wants_json:
        return jsonify({"ok": ok, "message": message, "all_complete": all_complete})

    flash(message, "success" if ok else "warning")
    return redirect(url_for("panel.home") if all_complete else url_for("panel.home", view="setup"))


def _render_next_steps() -> Any:
    _, store, _, pihole = _services()
    inspection = collect_inspection_report(check_network=True)
    network = discover_network(check_gateway=True)
    router_assessment = assess_router(network, probe_ports=True)
    selected_upstream = str(store.get_state("upstream_dns", "unbound"))
    tutorial = _build_tutorial_state(store, pihole, inspection, network, router_assessment)

    return render_template(
        "next_steps.html",
        inspection=inspection,
        network=network,
        router_assessment=router_assessment,
        presets=UPSTREAM_PRESETS.values(),
        selected_upstream=selected_upstream,
        pihole_already_installed=pihole.is_installed(),
        tutorial=tutorial,
    )


def _render_control_panel() -> Any:
    _, _, _, pihole = _services()
    network = discover_network(check_gateway=False)
    router_assessment = assess_router(network, probe_ports=False)

    return render_template(
        "control_panel.html",
        summary=pihole.get_summary_metrics(),
        recent_blocked=pihole.get_recent_blocked_sites(limit=20),
        recent_allowed=pihole.get_recent_allowed_sites(limit=20),
        recent_clients=pihole.get_recent_clients(limit=12),
        lists=pihole.get_managed_lists(),
        router_assessment=router_assessment,
        network=network,
    )


@panel_bp.post("/setup/verify/pi")
@login_required
def verify_pi_step() -> Any:
    """Step 1 test: verify Raspberry Pi hardware, OS, and outbound internet."""
    _, store, _, _ = _services()
    dry_run = bool(current_app.config.get("BRAW_DRY_RUN", False))
    inspection = collect_inspection_report(check_network=True)

    if inspection.overall_status == "Unsupported":
        return _verify_response(
            False,
            "This hardware or OS is marked Unsupported. Open Notice -> Diagnostics for exact details.",
        )

    if not dry_run and not inspection.operating_system.internet_reachable:
        return _verify_response(
            False,
            "Your Raspberry Pi cannot reach the internet yet. Check its Ethernet or Wi-Fi connection and test again.",
        )

    store.set_state("tutorial_step_1", True)
    return _verify_response(True, "Raspberry Pi verified and ready for Pi-hole!")


@panel_bp.post("/setup/verify/pihole")
@login_required
def verify_pihole_step() -> Any:
    """Step 2 test: verify Pi-hole is installed and actively answering local DNS lookups."""
    _, store, _, pihole = _services()
    dry_run = bool(current_app.config.get("BRAW_DRY_RUN", False))

    if dry_run:
        store.set_state("tutorial_step_1", True)
        store.set_state("tutorial_step_2", True)
        return _verify_response(True, "[DRY-RUN] Pi-hole DNS check passed!")

    if not pihole.is_installed():
        return _verify_response(False, "Pi-hole is not installed yet. Click 'Install Pi-hole' first.")

    if not verify_local_dns_resolution():
        return _verify_response(
            False,
            "Pi-hole is installed, but local DNS resolution did not reply yet. Wait 10 seconds and test again.",
        )

    store.set_state("tutorial_step_1", True)
    store.set_state("tutorial_step_2", True)
    return _verify_response(True, "Pi-hole is installed and resolving DNS cleanly!")


@panel_bp.post("/setup/verify/dhcp")
@login_required
def verify_dhcp_step() -> Any:
    """Step 3 test: confirm the Pi has a live LAN IP and gateway reachability after DHCP reservation."""
    _, store, _, _ = _services()
    dry_run = bool(current_app.config.get("BRAW_DRY_RUN", False))
    network = discover_network(check_gateway=True)

    if not dry_run and not network.ipv4_address:
        return _verify_response(
            False,
            "No local IPv4 address detected on the Pi. Reconnect Ethernet or Wi-Fi and try again.",
        )

    store.set_state("tutorial_step_3", True)
    return _verify_response(True, f"Connection confirmed at {network.ipv4_address or 'sandbox IP'}!")


@panel_bp.post("/setup/verify/dns")
@login_required
def verify_dns_step() -> Any:
    """Step 4 test: verify network traffic is reaching Pi-hole (or allow completing on locked ISP routers)."""
    _, store, _, pihole = _services()
    dry_run = bool(current_app.config.get("BRAW_DRY_RUN", False))
    allow_skip = request.form.get("skip_dns", "").strip() == "1"

    if not dry_run and not allow_skip:
        network = discover_network(check_gateway=True)
        summary = pihole.get_summary_metrics()
        pi_ip = network.ipv4_address or ""
        dns_points_to_pi = bool(pi_ip and pi_ip in network.ipv4_dns_servers)
        has_live_queries = summary.active_clients_24h > 0 or summary.total_queries_24h > 0

        if not (dns_points_to_pi or has_live_queries):
            return _verify_response(
                False,
                (
                    f"Pi-hole hasn't seen queries from your devices yet. After setting Primary DNS to "
                    f"{pi_ip or 'your Pi IP'}, toggle Wi-Fi off and back on on your phone, visit any webpage, "
                    "and test again — or finish setup below if your ISP router locks DNS."
                ),
            )

    store.set_state("tutorial_step_1", True)
    store.set_state("tutorial_step_2", True)
    store.set_state("tutorial_step_3", True)
    store.set_state("tutorial_step_4", True)
    store.set_state("setup_complete", True)
    return _verify_response(True, "Setup complete! Welcome to BRAW.", all_complete=True)


@panel_bp.post("/setup/reset")
@login_required
def reset_tutorial() -> Any:
    """Allow revisiting and re-running the 4 guided setup goals without erasing Pi-hole or BRAW."""
    _, store, _, _ = _services()
    for key in ("tutorial_step_1", "tutorial_step_2", "tutorial_step_3", "tutorial_step_4", "setup_complete"):
        store.set_state(key, False)
    flash("Guided setup unlocked — you can re-verify any step now.", "info")
    return redirect(url_for("panel.home", view="setup"))


@panel_bp.post("/setup/install")
@login_required
def start_install() -> Any:
    """Launch idempotent Pi-hole + Unbound + Firebog setup under the server-side lock."""
    paths, store, jobs, pihole = _services()
    upstream = request.form.get("upstream", "unbound").strip().lower()
    if upstream not in UPSTREAM_PRESETS:
        upstream = "unbound"

    dry_run = bool(current_app.config.get("BRAW_DRY_RUN", False))

    def worker(ctx: JobContext) -> None:
        report = run_pihole_installation(
            paths,
            store,
            pihole,
            upstream_preset=upstream,
            dry_run=dry_run,
            job_ctx=ctx,
            mark_setup_complete=False,
        )
        if report.overall_status == "Failed":
            failed = next((s for s in report.steps if s.status == "Failed"), None)
            detail = f"{failed.step}: {failed.detail}" if failed else "Inspect Notice for details."
            raise RuntimeError(f"Pi-hole installation halted — {detail}")
        store.set_state("tutorial_step_1", True)
        store.set_state("tutorial_step_2", True)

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
