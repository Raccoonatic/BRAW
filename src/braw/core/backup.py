# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    backup.py                                      ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 20:14:43 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 20:15:27 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Configuration backup, restore, and retention helpers for BRAW."""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SAFE_LABEL_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def _sanitize_label(label: str) -> str:
    cleaned = SAFE_LABEL_RE.sub("-", label.strip().lower()).strip("-")
    return cleaned or "snapshot"


def create_backup(
    backups_dir: Path,
    files: list[Path],
    *,
    label: str,
    reason: str = "",
) -> Path:
    """Snapshot existing files into a timestamped folder with a manifest.json index."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    snapshot_dir = backups_dir / f"{timestamp}_{_sanitize_label(label)}"
    files_root = snapshot_dir / "files"
    files_root.mkdir(parents=True, exist_ok=True)

    entries: list[dict[str, str]] = []
    for index, source in enumerate(files):
        if not source.is_file():
            continue
        stored_name = f"{index:02d}_{source.name}"
        shutil.copy2(source, files_root / stored_name)
        entries.append(
            {
                "original_path": str(source.resolve()),
                "stored_name": stored_name,
            }
        )

    manifest = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "label": label,
        "reason": reason,
        "files": entries,
    }
    (snapshot_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    return snapshot_dir


def list_backups(backups_dir: Path) -> list[dict[str, Any]]:
    """Return available backup manifests sorted newest-first."""
    if not backups_dir.is_dir():
        return []

    results: list[dict[str, Any]] = []
    for entry in sorted(backups_dir.iterdir(), key=lambda p: p.name, reverse=True):
        manifest_path = entry / "manifest.json"
        if not manifest_path.is_file():
            continue
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        data["backup_dir"] = str(entry)
        results.append(data)
    return results


def restore_backup(backup_dir: Path, *, dry_run: bool = False) -> list[Path]:
    """Restore files recorded in manifest.json (or preview paths when dry_run=True)."""
    manifest_path = backup_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Backup manifest not found in: {backup_dir}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    restored: list[Path] = []

    for item in manifest.get("files", []):
        source = backup_dir / "files" / item["stored_name"]
        destination = Path(item["original_path"])
        if not source.is_file():
            raise FileNotFoundError(f"Backup file missing: {source}")

        if not dry_run:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        restored.append(destination)

    return restored


def prune_old_backups(backups_dir: Path, *, keep: int = 10) -> list[Path]:
    """Delete oldest backup folders beyond `keep` so SD card space stays clean."""
    if keep < 1 or not backups_dir.is_dir():
        return []

    folders = sorted(
        [p for p in backups_dir.iterdir() if p.is_dir() and (p / "manifest.json").is_file()],
        key=lambda p: p.name,
        reverse=True,
    )
    removed: list[Path] = []
    for old_dir in folders[keep:]:
        shutil.rmtree(old_dir)
        removed.append(old_dir)
    return removed
