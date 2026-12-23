# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    wifi.py                                        ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:48:46 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 19:51:03 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Validation and optional nearby-network checks for Raspberry Pi Wi-Fi setup."""

from __future__ import annotations

import shutil
import subprocess


def validate_wifi_settings(ssid: str, password: str, country: str) -> list[str]:
    """Return a list of plain-English problems (empty list means everything is valid)."""
    errors: list[str] = []

    ssid_bytes = ssid.encode("utf-8")
    if not ssid.strip():
        errors.append("Wi-Fi network name (SSID) cannot be empty.")
    elif len(ssid_bytes) > 32:
        errors.append("Wi-Fi network name (SSID) must be 32 bytes or fewer.")

    if len(password) < 8 or len(password) > 63:
        errors.append("Wi-Fi password must be between 8 and 63 characters (WPA2/WPA3 standard).")

    cleaned_country = country.strip()
    if len(cleaned_country) != 2 or not cleaned_country.isalpha():
        errors.append("Wi-Fi country code must be 2 letters (for example: PT, US, GB, DE).")

    return errors


def normalize_country_code(country: str) -> str:
    """Return an uppercase 2-letter Wi-Fi regulatory country code."""
    return country.strip().upper()


def scan_nearby_ssids() -> set[str] | None:
    """Return visible Wi-Fi names via nmcli, or None if scanning is unavailable."""
    if not shutil.which("nmcli"):
        return None
    try:
        result = subprocess.run(
            ["nmcli", "-t", "-f", "SSID", "dev", "wifi", "list"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    if result.returncode != 0:
        return None

    return {line.strip() for line in result.stdout.splitlines() if line.strip()}
