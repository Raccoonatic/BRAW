# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    pihole_config.py                               ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 21:05:18 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 10:58:15 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Upstream DNS presets, input validation, and parsers for Pi-hole v6."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass(frozen=True)
class UpstreamPreset:
    """One beginner-friendly public upstream DNS resolver option."""

    key: str
    label: str
    description: str
    servers: tuple[str, ...]


UPSTREAM_PRESETS: dict[str, UpstreamPreset] = {
    "unbound": UpstreamPreset(
        key="unbound",
        label="Unbound Local Recursive DNS (127.0.0.1#5335)",
        description="Private on-device recursive resolver with DNSSEC validation — no third-party DNS provider.",
        servers=("127.0.0.1#5335",),
    ),
    "cloudflare": UpstreamPreset(
        key="cloudflare",
        label="Cloudflare (1.1.1.1)",
        description="Fast, privacy-focused public DNS resolver.",
        servers=("1.1.1.1", "1.0.0.1"),
    ),
    "google": UpstreamPreset(
        key="google",
        label="Google Public DNS (8.8.8.8)",
        description="Highly reliable global public DNS resolver operated by Google.",
        servers=("8.8.8.8", "8.8.4.4"),
    ),
    "quad9": UpstreamPreset(
        key="quad9",
        label="Quad9 (9.9.9.9)",
        description="Security-focused DNS resolver that blocks known malicious domains and supports DNSSEC.",
        servers=("9.9.9.9", "149.112.112.112"),
    ),
}

# Standard DNS domain characters only (rejects spaces, quotes, semicolons, etc.).
DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$"
)
# Allowed timed-pause formats supported by `pihole disable` (e.g., 30s, 5m, 1h).
DURATION_RE = re.compile(r"^[1-9][0-9]{0,3}[smh]$")
VERSION_LINE_RE = re.compile(
    r"(Core|Web|FTL)\s+version\s+is\s+(v[^\s(]+)(?:.*Latest:\s*(v[^\s)]+))?",
    re.IGNORECASE,
)


def validate_domain(domain: str) -> str:
    """Return a clean lowercase domain name or raise ValueError if unsafe/invalid."""
    cleaned = domain.strip().lower().rstrip(".")
    if not DOMAIN_RE.match(cleaned):
        raise ValueError(
            f"Invalid domain '{domain}'. Use a plain domain like 'example.com' (no http:// or spaces)."
        )
    return cleaned


def validate_blocklist_url(url: str) -> str:
    """Validate an http/https blocklist URL safely before adding it to Gravity."""
    cleaned = url.strip()
    if any(ch.isspace() for ch in cleaned):
        raise ValueError("Blocklist URL cannot contain spaces.")
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Blocklist URL must start with http:// or https:// and include a hostname.")
    return cleaned


def validate_pause_duration(duration: str) -> str:
    """Validate a timed pause string like '5m', '15m', '30s', or '1h'."""
    cleaned = duration.strip().lower()
    if not DURATION_RE.match(cleaned):
        raise ValueError("Duration must look like '30s', '5m', '15m', or '1h'.")
    return cleaned


def get_upstream_preset(preset_key: str) -> UpstreamPreset:
    """Look up a supported upstream DNS preset by key."""
    key = preset_key.strip().lower()
    if key not in UPSTREAM_PRESETS:
        supported = ", ".join(sorted(UPSTREAM_PRESETS))
        raise ValueError(f"Unknown upstream preset '{preset_key}'. Choose one of: {supported}.")
    return UPSTREAM_PRESETS[key]


def parse_pihole_versions(raw_output: str) -> dict[str, dict[str, str | bool]]:
    """Parse `pihole -v` output into installed vs. latest version details."""
    versions: dict[str, dict[str, str | bool]] = {}
    for line in raw_output.splitlines():
        match = VERSION_LINE_RE.search(line)
        if not match:
            continue
        component = match.group(1).lower()
        current = match.group(2)
        latest = match.group(3) or current
        versions[component] = {
            "current": current,
            "latest": latest,
            "update_available": current != latest,
        }
    return versions
