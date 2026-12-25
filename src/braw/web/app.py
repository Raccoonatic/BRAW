# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    app.py                                         ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 21:31:36 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 19:18:44 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Flask application factory for the BRAW local management dashboard."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, send_from_directory, session, url_for
from flask_sock import Sock

from braw import __version__
from braw.core.jobs import JobManager
from braw.core.logger import create_rotating_logger
from braw.core.metrics import TrafficTracker
from braw.core.terminal import TerminalSessionManager
from braw.core.paths import BrawPaths, get_paths
from braw.core.pihole_client import PiholeClient
from braw.core.storage import BrawStore
from braw.provisioning.payload import copy_brand_assets
from braw.web.auth import (
    ensure_dev_credentials,
    get_csrf_token,
    get_or_create_secret_key,
    load_user_profile,
    login_required,
    validate_csrf,
    verify_login,
)
from braw.web.routes.faq import faq_bp
from braw.web.routes.metrics import metrics_bp
from braw.web.routes.notifications import notifications_bp
from braw.web.routes.panel import panel_bp
from braw.web.routes.terminal import register_terminal_ws, terminal_bp


def create_app(
    *,
    paths: BrawPaths | None = None,
    dry_run: bool | None = None,
    pihole_client: PiholeClient | None = None,
) -> Flask:
    """Build and configure a BRAW Flask application instance."""
    resolved_paths = paths or get_paths()
    resolved_paths.ensure_dirs()

    env_mode = os.environ.get("BRAW_ENV", "production").strip().lower()
    is_dev = env_mode == "development"
    effective_dry_run = (
        dry_run
        if dry_run is not None
        else (os.environ.get("BRAW_DRY_RUN", "1" if is_dev else "0") == "1")
    )

    if is_dev:
        created = ensure_dev_credentials(resolved_paths)
        if created:
            print(f"[BRAW DEV] Created sandbox login -> user: {created[0]} / pass: {created[1]}")

    # Safely mirror only the 3 approved PNG logos into static/img if not yet present.
    repo_root = Path(__file__).resolve().parents[3]
    static_img_dir = Path(__file__).resolve().parent / "static" / "img"
    if not all((static_img_dir / name).is_file() for name in ("main.png", "silhouette.png", "bw.png", "favicon.png")):
        copy_brand_assets(repo_root, static_img_dir)

    store = BrawStore(resolved_paths.db_path)
    app_logger = create_rotating_logger("braw.web", resolved_paths.log_dir / "webapp.log")
    job_manager = JobManager(store, app_logger)
    job_manager.recover_stale_jobs()

    pihole = pihole_client or PiholeClient(dry_run=effective_dry_run)
    traffic_tracker = TrafficTracker()
    traffic_tracker.start_background()
    terminal_manager = TerminalSessionManager(
        dry_run=effective_dry_run,
        dry_run_verifier=lambda pw: verify_login(resolved_paths, pw),
    )

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.secret_key = get_or_create_secret_key(resolved_paths)
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        BRAW_PATHS=resolved_paths,
        BRAW_STORE=store,
        BRAW_JOBS=job_manager,
        BRAW_PIHOLE=pihole,
        BRAW_TRAFFIC_TRACKER=traffic_tracker,
        BRAW_TERMINAL=terminal_manager,
        BRAW_DRY_RUN=effective_dry_run,
    )
    sock = Sock(app)

    @app.before_request
    def protect_post_requests() -> None:
        if request.method in {"POST", "PUT", "DELETE"} and not validate_csrf():
            abort(400, description="Invalid or missing CSRF token. Refresh the page and try again.")

    @app.context_processor
    def inject_shared_ui_context() -> dict[str, Any]:
        profile = load_user_profile(resolved_paths)
        setup_complete = bool(store.get_state("setup_complete", False))
        pihole_blocking = pihole.get_blocking_status() if pihole.is_installed() else None
        host_only = request.host.split(":", 1)[0] if request.host else "braw.local"

        return {
            "braw_version": __version__,
            "csrf_token": get_csrf_token(),
            "username": profile.get("username", "admin"),
            "setup_complete": setup_complete,
            "unread_count": store.count_unread_events(),
            "active_job": job_manager.get_active_job(),
            "pihole_blocking": pihole_blocking,
            "pihole_admin_url": f"http://{host_only}/admin",
            "dry_run_mode": effective_dry_run,
            "ambient_fx_enabled": bool(store.get_state("ambient_fx_enabled", True)),
        }

    app.register_blueprint(panel_bp)
    app.register_blueprint(metrics_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(faq_bp)
    app.register_blueprint(terminal_bp)
    register_terminal_ws(sock, app)

    @app.route("/login", methods=["GET", "POST"])
    def login() -> Any:
        if session.get("authenticated"):
            return redirect(url_for("panel.home"))

        error_message: str | None = None
        if request.method == "POST":
            password = request.form.get("password", "")
            if verify_login(resolved_paths, password):
                session["authenticated"] = True
                session["username"] = load_user_profile(resolved_paths).get("username", "admin")
                next_url = request.args.get("next", "")
                if next_url.startswith("/") and not next_url.startswith("//"):
                    return redirect(next_url)
                return redirect(url_for("panel.home"))
            error_message = "Incorrect password. Please try again."

        return render_template("login.html", error_message=error_message)

    @app.post("/logout")
    def logout() -> Any:
        current_user = session.get("username")
        if current_user:
            terminal_manager.close_user_sessions(str(current_user))
        session.clear()
        flash("You have been signed out.", "info")
        return redirect(url_for("login"))

    @app.get("/favicon.ico")
    def favicon() -> Any:
        icon_name = "favicon.png" if (static_img_dir / "favicon.png").is_file() else "silhouette.png"
        return send_from_directory(static_img_dir, icon_name, mimetype="image/png")

    @app.get("/api/health")
    def api_health() -> Any:
        return jsonify({"ok": True, "version": __version__})

    @app.get("/api/job-status")
    @login_required
    def api_job_status() -> Any:
        active = job_manager.get_active_job()
        return jsonify({"locked": active is not None, "job": active})

    return app


if __name__ == "__main__":
    dev_app = create_app()
    bind_host = os.environ.get("BRAW_HOST", "127.0.0.1")
    bind_port = int(os.environ.get("BRAW_PORT", "8085"))
    dev_app.run(host=bind_host, port=bind_port, debug=(os.environ.get("BRAW_ENV") == "development"))
