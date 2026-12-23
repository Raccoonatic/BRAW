# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_payload.py                                ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:57:17 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 19:58:00 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated unit tests for braw.provisioning.payload and status_server."""

from __future__ import annotations

import json
from pathlib import Path

from braw.provisioning.passwords import hash_for_braw
from braw.provisioning.payload import (
    ProvisioningConfig,
    copy_brand_assets,
    write_bootfs_payload,
)
from braw.provisioning.status_server import load_status, render_status_html


def test_copy_brand_assets_only_copies_whitelisted_pngs(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    assets = repo / ".assets"
    assets.mkdir(parents=True)
    (assets / "main.png").write_bytes(b"PNG-MAIN")
    (assets / "silhouette.png").write_bytes(b"PNG-SIL")
    (assets / "bw.png").write_bytes(b"PNG-BW")
    (assets / "banner.png").write_bytes(b"PNG-BANNER")
    (assets / "secret.txt").write_text("do not copy", encoding="utf-8")

    static_img = tmp_path / "static" / "img"
    copied = copy_brand_assets(repo, static_img)

    assert set(copied) == {"main.png", "silhouette.png", "bw.png"}
    assert not (static_img / "banner.png").exists()
    assert not (static_img / "secret.txt").exists()


def test_write_bootfs_payload_excludes_dev_files_and_plaintext_passwords(tmp_path: Path) -> None:
    fake_repo = tmp_path / "repo"
    (fake_repo / "scripts").mkdir(parents=True)
    (fake_repo / "src" / "braw" / "provisioning").mkdir(parents=True)
    (fake_repo / ".venv").mkdir()
    (fake_repo / ".braw-tools").mkdir()
    (fake_repo / ".env").write_text("SECRET=123", encoding="utf-8")
    (fake_repo / "scripts" / "braw-bootstrap.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    (fake_repo / "src" / "braw" / "provisioning" / "status_server.py").write_text("# status\n", encoding="utf-8")

    fake_bootfs = tmp_path / "bootfs"
    fake_bootfs.mkdir()

    secret_pw = "MySuperSecretPassword!"
    cfg = ProvisioningConfig(
        username="mapache",
        email="luis@example.com",
        linux_password_hash="$6$rounds=5000$fakehash",
        braw_password_hash=hash_for_braw(secret_pw),
        network_mode="ethernet",
    )

    setup_dir = write_bootfs_payload(fake_bootfs, fake_repo, cfg)

    assert (fake_bootfs / "meta-data").is_file()
    assert (fake_bootfs / "user-data").is_file()
    assert (fake_bootfs / "network-config").is_file()
    assert (setup_dir / "braw-bootstrap.sh").is_file()
    assert (setup_dir / "status_server.py").is_file()
    assert not (setup_dir / "repo" / ".venv").exists()
    assert not (setup_dir / "repo" / ".braw-tools").exists()
    assert not (setup_dir / "repo" / ".env").exists()

    # Verify plain-text password never appears anywhere in user-data or auth.json.
    assert secret_pw not in (fake_bootfs / "user-data").read_text(encoding="utf-8")
    auth_text = (setup_dir / "auth.json").read_text(encoding="utf-8")
    assert secret_pw not in auth_text
    assert json.loads(auth_text)["algorithm"] == "pbkdf2_sha256"


def test_status_server_renders_progress_and_escapes_html(tmp_path: Path) -> None:
    status_file = tmp_path / "bootstrap-status.json"
    status_file.write_text(
        json.dumps(
            {
                "stage": "Installing <packages>",
                "percent": 40,
                "state": "running",
                "steps": ["Step 1", "Step 2"],
            }
        ),
        encoding="utf-8",
    )
    data = load_status(status_file)
    page = render_status_html(data)

    assert "Installing &lt;packages&gt; (40%)" in page
    assert "width: 40%" in page
    assert "Step 1" in page
