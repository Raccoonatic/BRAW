# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    wizard.py                                      ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:54:40 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 22:16:38 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Interactive Linux terminal wizard for populating a Raspberry Pi bootfs card."""

from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

from braw.provisioning.cloud_init import validate_linux_username
from braw.provisioning.passwords import hash_for_braw, hash_for_linux
from braw.provisioning.payload import ProvisioningConfig, write_bootfs_payload
from braw.provisioning.wifi import (
    normalize_country_code,
    scan_nearby_ssids,
    validate_wifi_settings,
)

# --- Abyssal Bioluminescence ANSI Palette (matches braw_installer.sh) ---
USE_COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")

C_RESET = "\033[0m" if USE_COLOR else ""
C_BOLD = "\033[1m" if USE_COLOR else ""
C_DIM = "\033[2m" if USE_COLOR else ""
C_ITALIC = "\033[3m" if USE_COLOR else ""
C_WHITE = "\033[97m" if USE_COLOR else ""
C_MINT = "\033[38;2;9;224;163m" if USE_COLOR else ""
C_BLUE = "\033[38;2;56;182;255m" if USE_COLOR else ""
C_PURPLE = "\033[38;2;157;125;255m" if USE_COLOR else ""
C_GREEN = "\033[38;2;0;230;118m" if USE_COLOR else ""
C_MAGENTA = "\033[38;2;255;26;140m" if USE_COLOR else ""


def _badge(num: int | str) -> str:
    """Render a colored bracketed number like [1] with blue brackets and green digit."""
    return f"{C_BLUE}[{C_GREEN}{C_BOLD}{num}{C_RESET}{C_BLUE}]{C_RESET}"


def _section(step: int, total: int, title: str, *, leading_blank: bool = True) -> None:
    """Print a clean Abyssal section header with step counter."""
    prefix = "\n" if leading_blank else ""
    line = f"{C_MINT}{'─' * 66}{C_RESET}"
    print(f"{prefix}  {line}")
    print(
        f"  {C_BOLD}{C_WHITE}Step {C_GREEN}{step}{C_WHITE} of {C_GREEN}{total}{C_RESET}"
        f"  {C_MINT}·{C_RESET}  {C_BOLD}{C_WHITE}{title}{C_RESET}"
    )
    print(f"  {line}\n")


def _option(num: int | str, label: str, note: str = "") -> None:
    """Print one indented bullet-style numbered option."""
    suffix = f" {C_ITALIC}{C_DIM}({note}){C_RESET}" if note else ""
    print(f"    {_badge(num)}  {C_WHITE}{label}{C_RESET}{suffix}")


def _info(message: str) -> None:
    print(f"  {C_BLUE}{C_BOLD}!{C_RESET} {C_WHITE}{message}{C_RESET}")


def _ok(message: str) -> None:
    print(f"  {C_MINT}{C_BOLD}✓{C_RESET} {C_WHITE}{message}{C_RESET}")


def _warn(message: str) -> None:
    print(f"  {C_MAGENTA}{C_BOLD}!{C_RESET} {C_WHITE}{message}{C_RESET}")


def _ask(question: str, *, hint: str = "", default_badge: str = "", secret: bool = False) -> str:
    """Print a spaced prompt line and read input after a colored '>' arrow."""
    parts = [f"  {C_WHITE}{question}{C_RESET}"]
    if hint:
        parts.append(f"{C_ITALIC}{C_DIM}({hint}){C_RESET}")
    if default_badge:
        parts.append(default_badge)

    print(" ".join(parts))
    arrow = f"  {C_BLUE}{C_BOLD}>{C_RESET} "
    value = getpass.getpass(arrow) if secret else input(arrow)
    print()
    return value


def find_bootfs_candidates() -> list[Path]:
    """Look in standard Linux auto-mount folders for a mounted Raspberry Pi bootfs partition."""
    user = os.environ.get("USER", "")
    search_roots = [
        Path("/media") / user,
        Path("/run/media") / user,
        Path("/mnt"),
    ]
    matches: list[Path] = []
    for root in search_roots:
        if not root.is_dir():
            continue
        for child in root.iterdir():
            if child.is_dir() and (child.name == "bootfs" or (child / "config.txt").is_file()):
                matches.append(child)
    return matches


def prompt_bootfs_path() -> Path:
    """Ask the user to confirm or enter the microSD card's bootfs folder."""
    _section(1, 3, "MicroSD Boot Partition", leading_blank=False)
    candidates = find_bootfs_candidates()

    if candidates:
        print(f"  {C_WHITE}Detected Raspberry Pi boot partition(s):{C_RESET}\n")
        for idx, path in enumerate(candidates, start=1):
            _option(idx, f"{C_PURPLE}{path}{C_RESET}")
        print()

        choice = _ask(
            "Select a number or type a custom path",
            default_badge=f"{C_DIM}default:{C_RESET} {_badge(1)}",
        ).strip() or "1"

        if choice.isdigit() and 1 <= int(choice) <= len(candidates):
            selected = candidates[int(choice) - 1]
        else:
            selected = Path(choice).expanduser()
    else:
        _warn("Could not auto-detect 'bootfs'. Make sure the SD card is plugged in and mounted.")
        print()
        raw = _ask("Enter the full path to the mounted bootfs folder").strip()
        selected = Path(raw).expanduser()

    if not selected.is_dir():
        raise SystemExit(
            f"  {C_MAGENTA}{C_BOLD}[✗]{C_RESET} {C_WHITE}Error: '{selected}' is not a valid mounted folder.{C_RESET}\n"
        )

    confirm = _ask(
        f"Confirm writing BRAW setup files to {C_PURPLE}{selected}{C_WHITE}?",
        hint="y/n",
    ).strip().lower()
    if confirm != "y":
        raise SystemExit(
            f"  {C_BLUE}{C_BOLD}!{C_RESET} {C_WHITE}Cancelled. Nothing was written to the microSD card.{C_RESET}\n"
        )
    return selected


def prompt_credentials() -> tuple[str, str, str]:
    """Collect username, email, and confirmed password."""
    _section(2, 3, "Account Credentials")

    while True:
        username = _ask(
            "Choose your Raspberry Pi & BRAW username",
            hint="lowercase, e.g. mapache",
        ).strip()
        errors = validate_linux_username(username)
        if not errors:
            break
        for err in errors:
            _warn(err)
        print()

    while True:
        email = _ask(
            "Enter your email",
            hint="saved for future alert notifications",
        ).strip()
        if "@" in email and "." in email.split("@", 1)[-1]:
            break
        _warn("Please enter a valid email address (e.g. name@example.com).")
        print()

    while True:
        password = _ask(
            "Choose a password",
            hint="min 8 characters, input hidden",
            secret=True,
        )
        if len(password) < 8:
            _warn("Password must be at least 8 characters long.")
            print()
            continue

        confirm = _ask("Confirm password", secret=True)
        if password != confirm:
            _warn("Passwords did not match. Please try again.")
            print()
            continue
        break

    return username, email, password


def prompt_network() -> tuple[str, str | None, str | None, str | None]:
    """Ask whether the Pi will use Ethernet or Wi-Fi and validate Wi-Fi details."""
    _section(3, 3, "Network Connection")

    print(f"  {C_WHITE}How will the Raspberry Pi connect to your router?{C_RESET}\n")
    _option(1, "Ethernet", note="recommended")
    _option(2, "Wi-Fi")
    print()

    while True:
        choice = _ask(
            "Choose connection type",
            default_badge=f"{C_DIM}default:{C_RESET} {_badge(1)}",
        ).strip().lower()
        if choice in {"1", "ethernet", ""}:
            return ("ethernet", None, None, None)
        if choice in {"2", "wifi", "wi-fi"}:
            break
        _warn("Please enter 1 for Ethernet or 2 for Wi-Fi.")
        print()

    _info("Raspberry Pi 4 supports 2.4 GHz and 5 GHz Wi-Fi (not 6 GHz / Wi-Fi 6E).")
    print()
    nearby = scan_nearby_ssids()

    while True:
        ssid = _ask("Wi-Fi network name", hint="SSID").strip()
        if nearby is not None and ssid not in nearby:
            _warn(f"Heads up: '{ssid}' was not seen in a local Wi-Fi scan on this PC.")
            print()
            proceed = _ask(
                "Continue with this name anyway?",
                hint="e.g. setting up for another house — y/n",
            ).strip().lower()
            if proceed != "y":
                continue

        wifi_pass = _ask("Wi-Fi password", hint="input hidden", secret=True)
        wifi_confirm = _ask("Confirm Wi-Fi password", secret=True)
        if wifi_pass != wifi_confirm:
            _warn("Wi-Fi passwords did not match. Please try again.")
            print()
            continue

        country = normalize_country_code(
            _ask("2-letter country code", hint="e.g. PT, US, GB")
        )
        errors = validate_wifi_settings(ssid, wifi_pass, country)
        if not errors:
            return ("wifi", ssid, wifi_pass, country)
        for err in errors:
            _warn(err)
        print()


def main() -> int:
    repo_root = Path(__file__).resolve().parents[3]
    bootfs_dir = prompt_bootfs_path()
    username, email, password = prompt_credentials()
    net_mode, ssid, wifi_pass, country = prompt_network()

    _info("Hashing password securely and writing BRAW setup payload...")
    config = ProvisioningConfig(
        username=username,
        email=email,
        linux_password_hash=hash_for_linux(password),
        braw_password_hash=hash_for_braw(password),
        network_mode=net_mode,
        wifi_ssid=ssid,
        wifi_password=wifi_pass,
        wifi_country=country,
    )
    setup_dir = write_bootfs_payload(bootfs_dir, repo_root, config)
    print()
    _ok(f"BRAW setup files written to {C_PURPLE}{setup_dir}{C_RESET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
