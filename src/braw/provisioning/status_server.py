# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    status_server.py                               ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:53:35 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 19:18:41 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Minimal zero-dependency status server shown on port 8085 during first boot."""

from __future__ import annotations

import html
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

DEFAULT_STATUS_FILE = Path("/var/lib/pihole-deployer/bootstrap-status.json")


def load_status(status_file: Path) -> dict[str, Any]:
    """Read current bootstrap progress JSON, returning a safe default if missing."""
    try:
        return json.loads(status_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {
            "stage": "Starting up...",
            "percent": 5,
            "state": "running",
            "steps": ["Booting Raspberry Pi and starting BRAW provisioning"],
        }


def render_status_html(data: dict[str, Any], *, has_logo: bool = False) -> str:
    """Render the Abyssal Bioluminescence 'Setting Things Up' status page."""
    stage = html.escape(str(data.get("stage", "Setting things up...")))
    percent = max(0, min(100, int(data.get("percent", 0))))
    state = str(data.get("state", "running"))
    steps = data.get("steps", [])

    step_items = "\n".join(
        f"<li><span class='dot'></span>{html.escape(str(item))}</li>"
        for item in steps
    )
    accent = "#ff1a8c" if state == "failed" else "#09e0a3"
    subtitle = (
        "Something ran into an error. Check /var/log/pihole-deployer/bootstrap.log."
        if state == "failed"
        else "This page refreshes automatically. You will be redirected to login when ready."
    )
    favicon_tag = '<link rel="icon" type="image/png" sizes="64x64" href="/favicon.ico">' if has_logo else ""
    logo_img = '<img src="/silhouette.png" alt="BRAW Logo">' if has_logo else ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="refresh" content="3">
  <title>BRAW</title>
  {favicon_tag}
  <style>
    body {{
      margin: 0; min-height: 100vh; display: grid; place-items: center;
      padding: 1rem;
      background: linear-gradient(180deg, #050814 0%, #081124 100%);
      color: #eaf2ff; font-family: system-ui, -apple-system, sans-serif;
    }}
    .card {{
      width: min(520px, 100%); padding: 2rem; border-radius: 16px;
      background: rgba(11, 19, 38, 0.72); border: 1px solid rgba(56, 182, 255, 0.25);
      box-shadow: 0 20px 60px rgba(0, 0, 0, 0.55);
      box-sizing: border-box;
    }}
    .orbital-spinner {{
      position: relative; width: 72px; height: 72px;
      margin: 0 auto 1.15rem; display: grid; place-items: center;
    }}
    .orbital-spinner::before {{
      content: ""; position: absolute; inset: 0; border-radius: 50%;
      border: 3px solid rgba(56, 182, 255, 0.18);
      border-top-color: {accent}; border-right-color: #1d6bff;
      animation: spin 1.1s linear infinite;
    }}
    .orbital-spinner img {{
      width: 36px; height: 36px; object-fit: contain;
    }}
    @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
    h1 {{ margin: 0 0 0.4rem; font-size: 1.45rem; letter-spacing: 0.03em; text-align: center; }}
    p {{ margin: 0 0 1.25rem; color: #8ea2c6; font-size: 0.95rem; text-align: center; }}
    .bar {{ height: 8px; border-radius: 999px; background: rgba(142, 162, 198, 0.16); overflow: hidden; }}
    .fill {{ height: 100%; width: {percent}%; background: linear-gradient(90deg, #1d6bff, {accent}); }}
    .stage {{ margin: 0.9rem 0 1rem; font-family: ui-monospace, monospace; color: {accent}; font-size: 0.9rem; }}
    ul {{ list-style: none; padding: 0; margin: 0; display: grid; gap: 0.45rem; font-size: 0.9rem; }}
    li {{ display: flex; align-items: center; gap: 0.6rem; color: #cbd9f0; }}
    .dot {{ width: 7px; height: 7px; border-radius: 50%; background: #38b6ff; flex: none; }}
  </style>
</head>
<body>
  <main class="card">
    <div class="orbital-spinner">{logo_img}</div>
    <h1>BRAW — Setting Things Up</h1>
    <p>{subtitle}</p>
    <div class="bar"><div class="fill"></div></div>
    <div class="stage">{stage} ({percent}%)</div>
    <ul>{step_items}</ul>
  </main>
</body>
</html>
"""


def make_handler(status_file: Path, logo_file: Path | None = None) -> type[BaseHTTPRequestHandler]:
    """Create an HTTP handler bound to a specific bootstrap-status.json file."""
    base_dir = Path(__file__).resolve().parent
    resolved_logo = logo_file or (base_dir / "silhouette.png")
    logo_bytes = resolved_logo.read_bytes() if resolved_logo.is_file() else None
    resolved_favicon = base_dir / "favicon.png"
    favicon_bytes = resolved_favicon.read_bytes() if resolved_favicon.is_file() else logo_bytes

    class StatusHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            route = self.path.split("?", 1)[0]
            if route in {"/silhouette.png", "/favicon.ico"}:
                asset = favicon_bytes if route == "/favicon.ico" else logo_bytes
                if asset is None:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Cache-Control", "public, max-age=3600")
                self.send_header("Content-Length", str(len(asset)))
                self.end_headers()
                self.wfile.write(asset)
                return

            body = render_status_html(
                load_status(status_file),
                has_logo=logo_bytes is not None,
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            # Keep first-boot console logs clean.
            return

    return StatusHandler


def run_server(host: str = "0.0.0.0", port: int = 8085, status_file: Path = DEFAULT_STATUS_FILE) -> None:
    """Start the temporary first-boot HTTP status server."""
    server = HTTPServer((host, port), make_handler(status_file))
    server.serve_forever()


if __name__ == "__main__":
    target = Path(os.environ.get("BRAW_BOOTSTRAP_STATUS", str(DEFAULT_STATUS_FILE)))
    bind_host = os.environ.get("BRAW_HOST", "0.0.0.0")
    bind_port = int(os.environ.get("BRAW_PORT", "8085"))
    run_server(host=bind_host, port=bind_port, status_file=target)
