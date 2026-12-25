# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    payload.py                                     ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:54:20 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 19:18:46 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Assemble and write the BRAW first-boot payload onto a Raspberry Pi bootfs partition."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from braw.provisioning.cloud_init import (
    render_meta_data,
    render_network_config,
    render_user_data,
)

ALLOWED_WEB_ASSETS = ("main.png", "silhouette.png", "bw.png", "favicon.png")
EXCLUDED_REPO_NAMES = {
    ".git",
    ".venv",
    "venv",
    ".dev-data",
    ".braw-tools",
    ".pytest_cache",
    "__pycache__",
    ".env",
}


@dataclass(frozen=True)
class ProvisioningConfig:
    """All inputs required to prepare a BRAW microSD card (hashes only, no plain BRAW password)."""

    username: str
    email: str
    linux_password_hash: str
    braw_password_hash: dict[str, str | int]
    network_mode: str  # "ethernet" or "wifi"
    wifi_ssid: str | None = None
    wifi_password: str | None = None
    wifi_country: str | None = None
    hostname: str = "braw"


def copy_brand_assets(repo_root: Path, static_img_dir: Path) -> list[str]:
    """Copy only the three approved PNG logos from .assets/ into web static/img/."""
    assets_dir = repo_root / ".assets"
    static_img_dir.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []

    for filename in ALLOWED_WEB_ASSETS:
        source = assets_dir / filename
        if source.is_file():
            shutil.copy2(source, static_img_dir / filename)
            copied.append(filename)

    return copied


def _ignore_repo_entries(_directory: str, names: list[str]) -> set[str]:
    """Filter out local dev caches, secrets, and git history when copying repo to SD card."""
    return {
        name for name in names
        if name in EXCLUDED_REPO_NAMES or name.endswith((".pyc", ".pyo", ".egg-info"))
    }


def write_bootfs_payload(
    bootfs_dir: Path,
    repo_root: Path,
    config: ProvisioningConfig,
) -> Path:
    """Write cloud-init files and the braw-setup folder onto a mounted bootfs partition."""
    if not bootfs_dir.is_dir():
        raise FileNotFoundError(f"bootfs directory does not exist: {bootfs_dir}")

    # 1. Write the three cloud-init files read automatically on first boot.
    (bootfs_dir / "meta-data").write_text(
        render_meta_data(config.hostname), encoding="utf-8"
    )
    (bootfs_dir / "user-data").write_text(
        render_user_data(
            username=config.username,
            linux_password_hash=config.linux_password_hash,
            hostname=config.hostname,
        ),
        encoding="utf-8",
    )
    (bootfs_dir / "network-config").write_text(
        render_network_config(
            mode=config.network_mode,
            ssid=config.wifi_ssid,
            wifi_password=config.wifi_password,
            country=config.wifi_country,
        ),
        encoding="utf-8",
    )

    # 2. Prepare a clean braw-setup directory on bootfs.
    setup_dir = bootfs_dir / "braw-setup"
    if setup_dir.exists():
        shutil.rmtree(setup_dir)
    setup_dir.mkdir(parents=True)

    # 3. Write profile (non-secret) and auth (hashed only).
    profile = {
        "username": config.username,
        "email": config.email,
        "hostname": config.hostname,
        "network_mode": config.network_mode,
    }
    (setup_dir / "profile.json").write_text(
        json.dumps(profile, indent=2) + "\n", encoding="utf-8"
    )
    (setup_dir / "auth.json").write_text(
        json.dumps({"username": config.username, **config.braw_password_hash}, indent=2) + "\n",
        encoding="utf-8",
    )

    # 4. Copy first-boot scripts and a clean snapshot of the BRAW repository.
    bootstrap_src = repo_root / "scripts" / "braw-bootstrap.sh"
    if bootstrap_src.is_file():
        shutil.copy2(bootstrap_src, setup_dir / "braw-bootstrap.sh")

    status_src = repo_root / "src" / "braw" / "provisioning" / "status_server.py"
    if status_src.is_file():
        shutil.copy2(status_src, setup_dir / "status_server.py")

    silhouette_src = repo_root / ".assets" / "silhouette.png"
    if silhouette_src.is_file():
        shutil.copy2(silhouette_src, setup_dir / "silhouette.png")

    favicon_src = repo_root / ".assets" / "favicon.png"
    if favicon_src.is_file():
        shutil.copy2(favicon_src, setup_dir / "favicon.png")

    shutil.copytree(
        repo_root,
        setup_dir / "repo",
        ignore=_ignore_repo_entries,
    )

    return setup_dir
