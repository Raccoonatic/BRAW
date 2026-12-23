# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    passwords.py                                   ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:48:10 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 19:51:04 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Password hashing helpers for BRAW web login and Linux cloud-init."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import shutil
import subprocess

PBKDF2_ITERATIONS = 600_000


def hash_for_braw(password: str) -> dict[str, str | int]:
    """Create a salted SHA-256 hash dictionary for BRAW's auth.json file."""
    if not password:
        raise ValueError("Password cannot be empty.")

    salt_bytes = secrets.token_bytes(16)
    derived_key = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_bytes,
        PBKDF2_ITERATIONS,
    )
    return {
        "algorithm": "pbkdf2_sha256",
        "iterations": PBKDF2_ITERATIONS,
        "salt": salt_bytes.hex(),
        "hash": derived_key.hex(),
    }


def verify_braw_password(password: str, stored: dict[str, str | int]) -> bool:
    """Safely check a typed password against a stored BRAW hash dictionary."""
    if stored.get("algorithm") != "pbkdf2_sha256":
        return False

    try:
        salt_bytes = bytes.fromhex(str(stored["salt"]))
        expected_hash = str(stored["hash"])
        iterations = int(stored["iterations"])
    except (KeyError, ValueError, TypeError):
        return False

    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_bytes,
        iterations,
    ).hex()
    # compare_digest prevents timing attacks that guess characters by speed.
    return hmac.compare_digest(candidate, expected_hash)


def hash_for_linux(password: str) -> str:
    """Create a Linux SHA-512 ($6$...) password hash using OpenSSL via stdin."""
    if not password:
        raise ValueError("Password cannot be empty.")

    openssl_bin = shutil.which("openssl")
    if not openssl_bin:
        raise RuntimeError(
            "OpenSSL is required to hash Linux passwords. Install it with: sudo apt install openssl"
        )

    # Pass the password through stdin so it never appears in system process lists.
    result = subprocess.run(
        [openssl_bin, "passwd", "-6", "-stdin"],
        input=f"{password}\n",
        capture_output=True,
        text=True,
        check=True,
    )
    hashed = result.stdout.strip()
    if not hashed.startswith("$6$"):
        raise RuntimeError("OpenSSL did not return a valid SHA-512 ($6$) hash.")
    return hashed
