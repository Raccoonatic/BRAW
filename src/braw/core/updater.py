# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    updater.py                                     ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/25 17:08:00 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 18:39:58 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Read-only GitHub update checker and safe CLI runner for BRAW self-updates."""

from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

DEFAULT_REPO = "Raccoonatic/BRAW"
DEFAULT_BRANCH = "main"
PRODUCTION_STATE_DIR = Path("/var/lib/pihole-deployer")
PRODUCTION_VERSION_FILE = Path("/opt/pihole-deployer/version.json")
PRODUCTION_UPDATE_SCRIPT = Path("/opt/pihole-deployer/scripts/braw-update.sh")
REF_RE = re.compile(r"^[a-zA-Z0-9._/-]{1,64}$")


@dataclass(frozen=True)
class RemoteCommitInfo:
    """Latest commit metadata fetched from GitHub's public API."""

    repo: str
    branch: str
    sha: str
    short_sha: str
    message: str
    date_utc: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class UpdateCheckResult:
    """Comparison between the Pi's last recorded BRAW snapshot and GitHub."""

    reachable: bool
    update_available: bool | None  # None if local version.json has never been written yet
    installed_sha: str | None
    remote: RemoteCommitInfo | None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def validate_git_ref(ref: str) -> str:
    """Ensure a branch or tag name contains only safe characters."""
    cleaned = ref.strip()
    if not cleaned or not REF_RE.match(cleaned) or ".." in cleaned or cleaned.startswith("/"):
        raise ValueError(f"Invalid branch or tag name: {ref!r}")
    return cleaned


def read_installed_version(state_dir: Path) -> dict[str, Any]:
    """Load installed BRAW commit metadata safely without failing on restricted permissions."""
    candidates = [state_dir / "version.json"]
    if state_dir == PRODUCTION_STATE_DIR:
        candidates.append(PRODUCTION_VERSION_FILE)

    for version_file in candidates:
        try:
            if version_file.is_file():
                data = json.loads(version_file.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
        except (OSError, json.JSONDecodeError):
            continue
    return {}


def fetch_latest_github_commit(
    *,
    repo: str = DEFAULT_REPO,
    branch: str = DEFAULT_BRANCH,
    timeout: float = 8.0,
) -> RemoteCommitInfo:
    """Query GitHub's public REST API for the newest commit on `branch`."""
    safe_branch = validate_git_ref(branch)
    url = f"https://api.github.com/repos/{repo}/commits/{safe_branch}"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "BRAW-Updater",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    sha = str(data.get("sha", "")).strip()
    commit = data.get("commit", {}) or {}
    raw_msg = str(commit.get("message", "")).strip()
    first_line = raw_msg.splitlines()[0] if raw_msg else "(no commit message)"
    date_utc = str((commit.get("committer") or {}).get("date", "")).strip()

    return RemoteCommitInfo(
        repo=repo,
        branch=safe_branch,
        sha=sha,
        short_sha=sha[:7] if sha else "",
        message=first_line,
        date_utc=date_utc,
    )


def check_for_braw_update(
    state_dir: Path,
    *,
    repo: str = DEFAULT_REPO,
    branch: str = DEFAULT_BRANCH,
) -> UpdateCheckResult:
    """Compare locally recorded version.json against the latest commit on GitHub."""
    safe_branch = validate_git_ref(branch)
    local = read_installed_version(state_dir)
    installed_sha = str(local.get("commit_sha", "")).strip() or None

    try:
        remote = fetch_latest_github_commit(repo=repo, branch=safe_branch)
    except (OSError, urllib.error.URLError, json.JSONDecodeError, ValueError) as exc:
        return UpdateCheckResult(
            reachable=False,
            update_available=None,
            installed_sha=installed_sha,
            remote=None,
            error=str(exc),
        )

    if installed_sha is None:
        update_available: bool | None = None
    else:
        update_available = bool(remote.sha and remote.sha != installed_sha)

    return UpdateCheckResult(
        reachable=True,
        update_available=update_available,
        installed_sha=installed_sha,
        remote=remote,
    )


def run_braw_update(
    *,
    branch: str = DEFAULT_BRANCH,
    dry_run: bool = False,
    update_script: Path = PRODUCTION_UPDATE_SCRIPT,
) -> int:
    """Run scripts/braw-update.sh safely (prompting via sudo when not already root)."""
    safe_branch = validate_git_ref(branch)

    if dry_run:
        print(f"[DRY-RUN] Would download https://github.com/{DEFAULT_REPO}/archive/refs/heads/{safe_branch}.tar.gz")
        print("[DRY-RUN] Would verify archive and swap /opt/pihole-deployer (keeping .venv, /etc/pihole-deployer, /var/lib/pihole-deployer, and Pi-hole untouched)")
        print("[DRY-RUN] Would update Python dependencies only if pyproject.toml changed and restart braw.service after 2 seconds.")
        return 0

    if not update_script.is_file():
        print(
            "BRAW is running from a local development checkout (not /opt/pihole-deployer).\n"
            "On your dev PC, use `git pull` to update files — or run `braw update --check` to inspect GitHub."
        )
        return 1

    cmd = [str(update_script), safe_branch]
    if os.geteuid() != 0:
        cmd = ["sudo", *cmd]

    try:
        proc = subprocess.run(cmd, check=False)
        return proc.returncode
    except OSError as exc:
        print(f"Error launching updater: {exc}")
        return 1
