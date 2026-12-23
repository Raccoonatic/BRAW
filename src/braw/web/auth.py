# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    auth.py                                        ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 21:31:02 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 21:31:13 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Authentication, profile loading, and route protection for BRAW's web dashboard."""

from __future__ import annotations

import json
import secrets
from collections.abc import Callable
from functools import wraps
from pathlib import Path
from typing import Any

from flask import current_app, redirect, request, session, url_for

from braw.core.paths import BrawPaths
from braw.core.system import write_json_atomic
from braw.provisioning.passwords import hash_for_braw, verify_braw_password


def load_user_profile(paths: BrawPaths) -> dict[str, Any]:
    """Read username and email from config.json (safe fallback if missing)."""
    try:
        return json.loads(paths.config_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"username": "admin", "email": "", "hostname": "braw"}


def load_auth_record(paths: BrawPaths) -> dict[str, Any] | None:
    """Read the salted password hash record from auth.json."""
    try:
        return json.loads(paths.auth_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def verify_login(paths: BrawPaths, password: str) -> bool:
    """Verify a submitted password against auth.json."""
    record = load_auth_record(paths)
    if not record:
        return False
    return verify_braw_password(password, record)


def get_or_create_secret_key(paths: BrawPaths) -> str:
    """Load a persistent Flask session signing key so logins survive service restarts."""
    key_file = paths.config_dir / "session.key"
    try:
        existing = key_file.read_text(encoding="utf-8").strip()
        if len(existing) >= 32:
            return existing
    except OSError:
        pass

    new_key = secrets.token_hex(32)
    paths.config_dir.mkdir(parents=True, exist_ok=True)
    key_file.write_text(new_key + "\n", encoding="utf-8")
    key_file.chmod(0o600)
    return new_key


def ensure_dev_credentials(paths: BrawPaths) -> tuple[str, str] | None:
    """In development mode only, create a local sandbox login if auth.json is missing."""
    if paths.auth_file.is_file():
        return None

    paths.ensure_dirs()
    dev_user = "mapache"
    dev_pass = "braw-dev-pass"
    write_json_atomic(
        paths.config_file,
        {"username": dev_user, "email": "dev@braw.local", "hostname": "braw"},
        mode=0o644,
    )
    write_json_atomic(
        paths.auth_file,
        {"username": dev_user, **hash_for_braw(dev_pass)},
        mode=0o600,
    )
    return dev_user, dev_pass


def get_csrf_token() -> str:
    """Return (or generate) the current browser session's CSRF protection token."""
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_hex(24)
        session["csrf_token"] = token
    return str(token)


def validate_csrf() -> bool:
    """Check submitted CSRF token from either a form field or HTMX request header."""
    expected = session.get("csrf_token")
    submitted = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
    return bool(expected and submitted and secrets.compare_digest(str(expected), str(submitted)))


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """Redirect unauthenticated visitors to the 'Hi, <USERNAME>' login screen."""

    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if not session.get("authenticated"):
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped
