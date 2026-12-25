# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    faq.py                                         ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 22:51:12 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 16:35:31 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Routes for BRAW's searchable local Markdown FAQ library."""

from __future__ import annotations

import json
from typing import Any

from flask import Blueprint, abort, current_app, render_template, request, url_for

from braw.core.faq import get_faq_article, search_faq_articles
from braw.core.network import discover_network
from braw.web.auth import load_user_profile, login_required

faq_bp = Blueprint("faq", __name__)


def _build_faq_context() -> dict[str, str]:
    """Collect live Raspberry Pi values injected into dynamic FAQ placeholders."""
    paths = current_app.config["BRAW_PATHS"]
    profile = load_user_profile(paths)
    username = str(profile.get("username", "admin"))
    host_only = request.host.split(":", 1)[0] if request.host else "braw.local"

    static_data: dict[str, Any] = {}
    static_file = paths.state_dir / "static-ip.json"
    if static_file.is_file():
        try:
            static_data = json.loads(static_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            static_data = {}

    network = discover_network(check_gateway=False)
    pi_ip = str(static_data.get("ip") or network.ipv4_address or "192.168.1.5")
    pi_cidr = str(static_data.get("cidr") or f"{pi_ip}/24")
    pi_gw = str(static_data.get("gateway") or network.gateway_ip or "192.168.1.1")
    pi_iface = str(static_data.get("interface") or network.active_interface or "eth0")

    if static_data.get("configured"):
        method = str(static_data.get("method", "static"))
        static_status = f"Configured automatically at **{pi_cidr}** via `{method}` on `{pi_iface}`"
    elif network.ipv4_address:
        if network.ipv4_is_dhcp is False:
            mode = "Static / Manual"
        elif network.ipv4_is_dhcp is True:
            mode = "DHCP (automatic)"
        else:
            mode = "Unknown"
        static_status = f"Currently **{network.ipv4_address}** ({mode}) on `{pi_iface}`"
    else:
        static_status = "No active LAN IPv4 address detected right now"

    return {
        "PI_IP": pi_ip,
        "PI_CIDR": pi_cidr,
        "PI_GATEWAY": pi_gw,
        "PI_INTERFACE": pi_iface,
        "PI_STATIC_STATUS": static_status,
        "PIHOLE_ADMIN_URL": f"http://{host_only}/admin",
        "SETUP_URL": url_for("panel.home", view="setup"),
        "USERNAME": username,
    }


@faq_bp.get("/faq")
@login_required
def index() -> Any:
    """List and filter FAQ articles by search keyword."""
    query = request.args.get("q", "").strip()
    articles = search_faq_articles(query, context=_build_faq_context())
    return render_template("faq.html", articles=articles, query=query)


@faq_bp.get("/faq/<slug>")
@login_required
def detail(slug: str) -> Any:
    """Display one full rendered Markdown FAQ article."""
    article = get_faq_article(slug, context=_build_faq_context())
    if article is None:
        abort(404)
    return render_template("faq_article.html", article=article)
