# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_updater.py                                ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/25 17:23:26 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 18:41:06 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated tests for braw.core.updater and the BRAW update FAQ article."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from braw.core.faq import get_faq_article
from braw.core.system import write_json_atomic
from braw.core.updater import (
    RemoteCommitInfo,
    check_for_braw_update,
    read_installed_version,
    run_braw_update,
    validate_git_ref,
)


def test_validate_git_ref_accepts_safe_and_rejects_dangerous() -> None:
    assert validate_git_ref("main") == "main"
    assert validate_git_ref("v0.2.1") == "v0.2.1"
    assert validate_git_ref("release/christmas") == "release/christmas"

    for bad in ("", "../evil", "/etc/passwd", "main; rm -rf /", "has space"):
        with pytest.raises(ValueError):
            validate_git_ref(bad)


def test_check_for_braw_update_detects_new_and_current_commits(tmp_path: Path) -> None:
    fake_remote = RemoteCommitInfo(
        repo="raccoonatic/braw",
        branch="main",
        sha="abcdef1234567890abcdef1234567890abcdef12",
        short_sha="abcdef1",
        message="Polish mobile Control Panel",
        date_utc="2026-12-25T17:00:00Z",
    )

    with patch("braw.core.updater.fetch_latest_github_commit", return_value=fake_remote):
        # First run before version.json exists: reachable, unknown local SHA
        first = check_for_braw_update(tmp_path)
        assert first.reachable is True
        assert first.update_available is None
        assert first.remote == fake_remote

        # Older SHA recorded locally -> update available
        write_json_atomic(tmp_path / "version.json", {"commit_sha": "1111111111111111"})
        behind = check_for_braw_update(tmp_path)
        assert behind.reachable is True
        assert behind.update_available is True

        # Matching SHA -> up to date
        write_json_atomic(tmp_path / "version.json", {"commit_sha": fake_remote.sha})
        current = check_for_braw_update(tmp_path)
        assert current.reachable is True
        assert current.update_available is False


def test_run_braw_update_dry_run_and_missing_prod_script(tmp_path: Path) -> None:
    missing_script = tmp_path / "braw-update.sh"
    assert run_braw_update(dry_run=True, update_script=missing_script) == 0
    assert run_braw_update(dry_run=False, update_script=missing_script) == 1


def test_updating_braw_faq_article_loads_cleanly() -> None:
    article = get_faq_article("23-updating-braw")
    assert article is not None
    assert "braw update" in article.html_body
    assert "{{" not in article.html_body

def test_read_installed_version_handles_permission_error(tmp_path: Path) -> None:
    with patch.object(Path, "is_file", side_effect=PermissionError("Permission denied")):
        assert read_installed_version(tmp_path) == {}
