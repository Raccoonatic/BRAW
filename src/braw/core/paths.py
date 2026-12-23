# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    paths.py                                       ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 20:10:31 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 20:12:32 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Centralized filesystem paths for BRAW (production Pi vs. local dev sandbox)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BrawPaths:
    """Resolved directories and core file locations for a BRAW instance."""

    config_dir: Path
    state_dir: Path
    log_dir: Path

    @property
    def config_file(self) -> Path:
        return self.config_dir / "config.json"

    @property
    def auth_file(self) -> Path:
        return self.config_dir / "auth.json"

    @property
    def router_file(self) -> Path:
        return self.config_dir / "router.json"

    @property
    def db_path(self) -> Path:
        return self.state_dir / "braw.db"

    @property
    def backups_dir(self) -> Path:
        return self.state_dir / "backups"

    def ensure_dirs(self) -> None:
        """Create any missing BRAW directories safely (idempotent)."""
        for folder in (self.config_dir, self.state_dir, self.log_dir, self.backups_dir):
            folder.mkdir(parents=True, exist_ok=True)


def get_paths(env: Mapping[str, str] | None = None) -> BrawPaths:
    """Resolve BRAW paths from environment variables with safe defaults."""
    source = os.environ if env is None else env
    mode = source.get("BRAW_ENV", "production").strip().lower()

    if mode == "development":
        default_config = Path(".dev-data/etc")
        default_state = Path(".dev-data/lib")
        default_log = Path(".dev-data/log")
    else:
        default_config = Path("/etc/pihole-deployer")
        default_state = Path("/var/lib/pihole-deployer")
        default_log = Path("/var/log/pihole-deployer")

    config_dir = Path(source["BRAW_CONFIG_DIR"]) if source.get("BRAW_CONFIG_DIR") else default_config
    state_dir = Path(source["BRAW_STATE_DIR"]) if source.get("BRAW_STATE_DIR") else default_state
    log_dir = Path(source["BRAW_LOG_DIR"]) if source.get("BRAW_LOG_DIR") else default_log

    return BrawPaths(
        config_dir=config_dir,
        state_dir=state_dir,
        log_dir=log_dir,
    )
