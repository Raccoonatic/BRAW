# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    terminal.py                                    ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 23:10:43 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 23:11:22 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Routes and WebSocket bridge for BRAW's 3-layer-secured web terminal."""

from __future__ import annotations

import json
import threading
from typing import Any

from flask import (
    Blueprint,
    Flask,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_sock import Sock

from braw.core.storage import BrawStore
from braw.core.terminal import (
    TerminalAuthError,
    TerminalSessionManager,
    TerminalUnavailableError,
)
from braw.web.auth import login_required

terminal_bp = Blueprint("terminal", __name__)


def _terminal_manager() -> TerminalSessionManager:
    return current_app.config["BRAW_TERMINAL"]


def _store() -> BrawStore:
    return current_app.config["BRAW_STORE"]


@terminal_bp.get("/terminal")
@login_required
def view() -> Any:
    """Always show the Layer 2 re-authentication gate when opening the Terminal tab."""
    manager = _terminal_manager()
    return render_template(
        "terminal.html",
        unlocked=False,
        ticket=None,
        linux_user=session.get("username", ""),
        idle_timeout_seconds=manager.idle_timeout,
    )


@terminal_bp.post("/terminal/unlock")
@login_required
def unlock() -> Any:
    """Verify Layer 2 Linux credentials over localhost SSH and open an interactive shell."""
    manager = _terminal_manager()
    store = _store()
    owner_user = str(session.get("username", "admin"))
    linux_user = request.form.get("linux_username", owner_user).strip()
    password = request.form.get("linux_password", "")

    try:
        ticket = manager.open_session(linux_user, password, owner_user=owner_user)
    except TerminalAuthError as exc:
        store.add_event(
            level="WARNING",
            component="terminal",
            operation="unlock",
            message=f"Terminal authentication failed for user '{linux_user}'.",
            likely_cause="Incorrect Linux password or restricted account name.",
            next_step="Verify your Raspberry Pi password and try again.",
        )
        flash(str(exc), "danger")
        return redirect(url_for("terminal.view"))
    except TerminalUnavailableError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("terminal.view"))

    return render_template(
        "terminal.html",
        unlocked=True,
        ticket=ticket,
        linux_user=linux_user,
        idle_timeout_seconds=manager.idle_timeout,
    )


@terminal_bp.post("/terminal/disconnect")
@login_required
def disconnect() -> Any:
    """Immediately terminate any active SSH terminal session for the current user."""
    owner_user = str(session.get("username", "admin"))
    _terminal_manager().close_user_sessions(owner_user)
    flash("Terminal session locked and disconnected.", "info")
    return redirect(url_for("terminal.view"))


def register_terminal_ws(sock: Sock, app: Flask) -> None:
    """Attach the WebSocket terminal bridge to the Flask app via flask-sock."""

    @sock.route("/ws/terminal/<ticket>")
    def terminal_socket(ws: Any, ticket: str) -> None:
        if not session.get("authenticated"):
            ws.close()
            return

        owner_user = str(session.get("username", "admin"))
        manager: TerminalSessionManager = app.config["BRAW_TERMINAL"]
        managed = manager.claim_ticket(ticket, owner_user=owner_user)
        if managed is None:
            ws.send("\r\n\x1b[31m[BRAW] Terminal ticket expired or invalid. Please unlock again.\x1b[0m\r\n")
            ws.close()
            return

        stop_event = threading.Event()

        def forward_output() -> None:
            try:
                while not stop_event.is_set():
                    if manager.is_idle_expired(managed):
                        ws.send("\r\n\x1b[33m[BRAW] Disconnected after 10 minutes of inactivity.\x1b[0m\r\n")
                        stop_event.set()
                        break

                    chunk = managed.session.read(4096)
                    if chunk:
                        ws.send(chunk.decode("utf-8", errors="replace"))
                    elif managed.session.is_closed():
                        ws.send("\r\n\x1b[36m[BRAW] Shell session closed.\x1b[0m\r\n")
                        stop_event.set()
                        break
            except Exception:
                stop_event.set()

        reader = threading.Thread(target=forward_output, daemon=True, name=f"braw-ws-{ticket[:8]}")
        reader.start()

        try:
            while not stop_event.is_set():
                if manager.is_idle_expired(managed) or managed.session.is_closed():
                    break
                raw = ws.receive(timeout=1.0)
                if raw is None:
                    continue

                if isinstance(raw, str) and raw.startswith("{"):
                    try:
                        payload = json.loads(raw)
                        msg_type = payload.get("type")
                        if msg_type == "resize":
                            managed.session.resize(
                                int(payload.get("cols", 80)),
                                int(payload.get("rows", 24)),
                            )
                            continue
                        if msg_type == "input":
                            manager.touch(ticket)
                            managed.session.write(str(payload.get("data", "")))
                            continue
                    except (ValueError, TypeError):
                        pass

                manager.touch(ticket)
                managed.session.write(str(raw))
        except Exception:
            pass
        finally:
            stop_event.set()
            manager.close_ticket(ticket)
            reader.join(timeout=1.0)
