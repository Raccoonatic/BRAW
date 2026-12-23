# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    wizard.py                                      ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:54:53 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 19:55:08 by Mapache            ▒ ░██  ██░ ▒           #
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
    candidates = find_bootfs_candidates()
    if candidates:
        print("\nDetected possible Raspberry Pi boot partition(s):")
        for idx, path in enumerate(candidates, start=1):
            print(f"  [{idx}] {path}")
        choice = input("Select a number (or type a custom path) [1]: ").strip() or "1"
        if choice.isdigit() and 1 <= int(choice) <= len(candidates):
            selected = candidates[int(choice) - 1]
        else:
            selected = Path(choice).expanduser()
    else:
        print("\nCould not auto-detect 'bootfs'. Make sure the SD card is plugged in and mounted.")
        raw = input("Enter the full path to the mounted bootfs folder: ").strip()
        selected = Path(raw).expanduser()

    if not selected.is_dir():
        raise SystemExit(f"Error: '{selected}' is not a valid mounted folder.")

    confirm = input(f"Confirm writing BRAW setup files to '{selected}'? (y/n): ").strip().lower()
    if confirm != "y":
        raise SystemExit("Cancelled. Nothing was written to the microSD card.")
    return selected


def prompt_credentials() -> tuple[str, str, str]:
    """Collect username, email, and confirmed password."""
    while True:
        username = input("\nChoose your Raspberry Pi & BRAW username (lowercase, e.g. mapache): ").strip()
        errors = validate_linux_username(username)
        if not errors:
            break
        for err in errors:
            print(f"  ! {err}")

    while True:
        email = input("Enter your email (saved for future alert notifications): ").strip()
        if "@" in email and "." in email.split("@", 1)[-1]:
            break
        print("  ! Please enter a valid email address (e.g. name@example.com).")

    while True:
        password = getpass.getpass("Choose a password (min 8 characters, input hidden): ")
        if len(password) < 8:
            print("  ! Password must be at least 8 characters long.")
            continue
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("  ! Passwords did not match. Please try again.")
            continue
        break

    return username, email, password


def prompt_network() -> tuple[str, str | None, str | None, str | None]:
    """Ask whether the Pi will use Ethernet or Wi-Fi and validate Wi-Fi details."""
    while True:
        choice = input("\nHow will the Raspberry Pi connect? [1] Ethernet (recommended)  [2] Wi-Fi: ").strip()
        if choice in {"1", "ethernet", ""}:
            return ("ethernet", None, None, None)
        if choice in {"2", "wifi", "wi-fi"}:
            break
        print("  ! Please enter 1 for Ethernet or 2 for Wi-Fi.")

    print("\nNote: Raspberry Pi 4 supports 2.4 GHz and 5 GHz Wi-Fi (not 6 GHz / Wi-Fi 6E).")
    nearby = scan_nearby_ssids()

    while True:
        ssid = input("Wi-Fi network name (SSID): ").strip()
        if nearby is not None and ssid not in nearby:
            print(f"  ! Heads up: '{ssid}' was not seen in a local Wi-Fi scan on this PC.")
            proceed = input("    Continue with this name anyway (e.g., setting up for another house)? (y/n): ").strip().lower()
            if proceed != "y":
                continue

        wifi_pass = getpass.getpass("Wi-Fi password (input hidden): ")
        wifi_confirm = getpass.getpass("Confirm Wi-Fi password: ")
        if wifi_pass != wifi_confirm:
            print("  ! Wi-Fi passwords did not match. Please try again.")
            continue

        country = normalize_country_code(input("2-letter country code (e.g. PT, US, GB): "))
        errors = validate_wifi_settings(ssid, wifi_pass, country)
        if not errors:
            return ("wifi", ssid, wifi_pass, country)
        for err in errors:
            print(f"  ! {err}")


def main() -> int:
    repo_root = Path(__file__).resolve().parents[3]
    bootfs_dir = prompt_bootfs_path()
    username, email, password = prompt_credentials()
    net_mode, ssid, wifi_pass, country = prompt_network()

    print("\nHashing password securely and writing BRAW setup payload...")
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
    print(f"\nSuccess! BRAW setup files written to: {setup_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
