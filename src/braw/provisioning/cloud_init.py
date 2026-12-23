# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    cloud_init.py                                  ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:49:37 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 19:51:03 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Generate Raspberry Pi OS cloud-init files for automated first-boot setup."""

from __future__ import annotations

import json
import re

USERNAME_PATTERN = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")


def validate_linux_username(username: str) -> list[str]:
    """Ensure the chosen username is valid on Debian / Raspberry Pi OS."""
    if not USERNAME_PATTERN.match(username):
        return [
            "Username must be 1-32 characters, lowercase letters/numbers/underscores/hyphens, "
            "and start with a letter or underscore (e.g., mapache)."
        ]
    if username in {"root", "braw"}:
        return [f"Username '{username}' is reserved by the system. Please choose a different name."]
    return []


def _yaml_quote(value: str) -> str:
    """Safely double-quote any string so special characters never break YAML."""
    return json.dumps(value)


def render_meta_data(hostname: str = "braw") -> str:
    """Build the cloud-init meta-data file (sets braw.local hostname)."""
    return (
        f"instance-id: {hostname}-01\n"
        f"local-hostname: {hostname}\n"
    )


def render_user_data(
    username: str,
    linux_password_hash: str,
    hostname: str = "braw",
    bootstrap_path: str = "/boot/firmware/braw-setup/braw-bootstrap.sh",
) -> str:
    """Build the cloud-init user-data file (must start with #cloud-config)."""
    if not linux_password_hash.startswith("$"):
        raise ValueError("linux_password_hash must be a hashed password, never plain text.")

    quoted_user = _yaml_quote(username)
    quoted_hash = _yaml_quote(linux_password_hash)
    quoted_host = _yaml_quote(hostname)

    # Note: sudo uses ALL=(ALL) ALL (never NOPASSWD) to enforce Security Layer 3.
    return (
        "#cloud-config\n"
        f"hostname: {quoted_host}\n"
        "manage_etc_hosts: true\n"
        "ssh_pwauth: true\n"
        "enable_ssh: true\n"
        "users:\n"
        f"  - name: {quoted_user}\n"
        "    groups: [adm, dialout, cdrom, sudo, audio, video, plugdev, games, users, input, netdev]\n"
        "    shell: /bin/bash\n"
        "    lock_passwd: false\n"
        f"    passwd: {quoted_hash}\n"
        "    sudo: ALL=(ALL) ALL\n"
        "runcmd:\n"
        f"  - [bash, {_yaml_quote(bootstrap_path)}]\n"
    )


def render_network_config(
    mode: str,
    ssid: str | None = None,
    wifi_password: str | None = None,
    country: str | None = None,
) -> str:
    """Build the Netplan v2 network-config file for Ethernet or Wi-Fi."""
    if mode == "ethernet":
        return (
            "version: 2\n"
            "ethernets:\n"
            "  eth0:\n"
            "    dhcp4: true\n"
            "    optional: true\n"
        )

    if mode == "wifi":
        if not ssid or not wifi_password or not country:
            raise ValueError("Wi-Fi mode requires ssid, wifi_password, and country.")

        return (
            "version: 2\n"
            "ethernets:\n"
            "  eth0:\n"
            "    dhcp4: true\n"
            "    optional: true\n"
            "wifis:\n"
            "  wlan0:\n"
            "    dhcp4: true\n"
            "    optional: true\n"
            f"    regulatory-domain: {_yaml_quote(country.upper())}\n"
            "    access-points:\n"
            f"      {_yaml_quote(ssid)}:\n"
            f"        password: {_yaml_quote(wifi_password)}\n"
        )

    raise ValueError(f"Unsupported network mode: {mode!r}. Expected 'ethernet' or 'wifi'.")
