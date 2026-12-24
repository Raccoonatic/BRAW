# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    metrics.py                                     ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 22:23:24 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/24 01:20:50 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Routes for BRAW's live Pi-hole & Raspberry Pi Metrics dashboard."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, current_app, jsonify, render_template

from braw.core.metrics import TrafficTracker, collect_host_metrics
from braw.core.pihole_client import PiholeClient
from braw.web.auth import login_required

metrics_bp = Blueprint("metrics", __name__)


def _build_metrics_payload() -> dict[str, Any]:
    pihole: PiholeClient = current_app.config["BRAW_PIHOLE"]
    tracker: TrafficTracker = current_app.config["BRAW_TRAFFIC_TRACKER"]

    summary = pihole.get_summary_metrics()
    history = pihole.get_hourly_history(hours=24)
    host = collect_host_metrics(tracker)

    return {
        "pihole": summary.to_dict(),
        "history": history,
        "traffic_history": tracker.get_history(),
        "host": host.to_dict(),
    }


@metrics_bp.get("/metrics")
@login_required
def view() -> Any:
    """Render the Metrics page with an initial live snapshot."""
    payload = _build_metrics_payload()
    return render_template("metrics.html", data=payload)


@metrics_bp.get("/api/metrics")
@login_required
def api_metrics() -> Any:
    """Return live JSON metrics polled by metrics.js every 3 seconds."""
    return jsonify(_build_metrics_payload())
