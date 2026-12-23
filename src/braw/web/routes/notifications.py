# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    notifications.py                               ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 22:38:23 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 22:38:26 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Routes for BRAW's persistent Notifications log and One-Click Diagnostics."""

from __future__ import annotations

from typing import Any

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from braw.core.diagnostics import (
    export_diagnostic_report,
    format_diagnostic_report,
    run_diagnostics,
)
from braw.core.paths import BrawPaths
from braw.core.pihole_client import PiholeClient
from braw.core.storage import BrawStore
from braw.web.auth import login_required

notifications_bp = Blueprint("notifications", __name__)

ALLOWED_LEVELS = {"INFO", "WARNING", "ERROR"}


def _services() -> tuple[BrawPaths, BrawStore, PiholeClient]:
    cfg = current_app.config
    return cfg["BRAW_PATHS"], cfg["BRAW_STORE"], cfg["BRAW_PIHOLE"]


@notifications_bp.get("/notifications")
@login_required
def view() -> Any:
    """Render the Diagnostics card and persistent Notifications history."""
    _, store, _ = _services()

    raw_level = request.args.get("level", "").strip().upper()
    selected_level = raw_level if raw_level in ALLOWED_LEVELS else None
    unread_only = request.args.get("unread") == "1"

    events = store.list_events(limit=100, level=selected_level, unread_only=unread_only)
    last_diag = store.get_state("last_diagnostics")

    return render_template(
        "notifications.html",
        events=events,
        selected_level=selected_level,
        unread_only=unread_only,
        last_diag=last_diag,
    )


@notifications_bp.post("/notifications/read")
@login_required
def mark_read() -> Any:
    """Mark a single notification (or all notifications) as read."""
    _, store, _ = _services()
    raw_id = request.form.get("event_id", "").strip()

    if raw_id.isdigit():
        store.mark_events_read(int(raw_id))
        flash("Notification marked as read.", "info")
    else:
        store.mark_events_read()
        flash("All notifications marked as read.", "success")

    return redirect(url_for("notifications.view"))


@notifications_bp.post("/notifications/diagnose")
@login_required
def run_check() -> Any:
    """Run full read-only diagnostics, persist results, and refresh diagnostic-report.txt."""
    paths, store, pihole = _services()
    report = run_diagnostics(client=pihole, probe_router=True)

    store.set_state("last_diagnostics", report.to_dict())
    export_diagnostic_report(report, paths.state_dir / "diagnostic-report.txt")

    if report.overall_status == "Working":
        flash("Diagnostics passed — everything looks healthy!", "success")
    elif report.overall_status == "Failed":
        store.add_event(
            level="ERROR",
            component="diagnostics",
            operation="health_check",
            message="Diagnostic check found one or more failed items.",
            likely_cause="A required service or network link is not responding.",
            next_step="Review the red checks above or download diagnostic-report.txt.",
        )
        flash("Diagnostics found issues that failed. Check details below.", "danger")
    else:
        flash("Diagnostics completed — a few items need attention.", "warning")

    return redirect(url_for("notifications.view"))


@notifications_bp.get("/notifications/diagnostic-report.txt")
@login_required
def download_report() -> Any:
    """Download a sanitized, password-free diagnostic-report.txt for troubleshooting."""
    paths, store, pihole = _services()
    report_file = paths.state_dir / "diagnostic-report.txt"

    if report_file.is_file():
        content = report_file.read_text(encoding="utf-8")
    else:
        report = run_diagnostics(client=pihole, probe_router=True)
        store.set_state("last_diagnostics", report.to_dict())
        export_diagnostic_report(report, report_file)
        content = format_diagnostic_report(report)

    return Response(
        content,
        mimetype="text/plain; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="diagnostic-report.txt"'},
    )
