# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_provisioning.py                           ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:50:22 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 19:51:02 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated unit tests for braw.provisioning modules."""

from __future__ import annotations

import shutil
import pytest

from braw.provisioning.cloud_init import (
    render_meta_data,
    render_network_config,
    render_user_data,
    validate_linux_username,
)
from braw.provisioning.passwords import (
    hash_for_braw,
    hash_for_linux,
    verify_braw_password,
)
from braw.provisioning.wifi import normalize_country_code, validate_wifi_settings


def test_braw_password_hash_and_verify() -> None:
    stored = hash_for_braw("SuperSecret!2026")
    assert stored["algorithm"] == "pbkdf2_sha256"
    assert verify_braw_password("SuperSecret!2026", stored) is True
    assert verify_braw_password("WrongPassword", stored) is False


@pytest.mark.skipif(shutil.which("openssl") is None, reason="openssl not installed")
def test_linux_password_hash_starts_with_sha512_prefix() -> None:
    hashed = hash_for_linux("MyPiPass!123")
    assert hashed.startswith("$6$")
    assert "MyPiPass!123" not in hashed


def test_validate_linux_username() -> None:
    assert validate_linux_username("mapache") == []
    assert validate_linux_username("brother_01") == []
    assert validate_linux_username("Root") != []
    assert validate_linux_username("root") != []
    assert validate_linux_username("braw") != []
    assert validate_linux_username("bad name") != []


def test_validate_wifi_settings() -> None:
    assert validate_wifi_settings("HomeWiFi", "StrongPass123", "pt") == []
    assert normalize_country_code(" pt ") == "PT"
    assert len(validate_wifi_settings("", "short", "Portugal")) == 3


def test_render_meta_data_sets_braw_hostname() -> None:
    meta = render_meta_data("braw")
    assert "local-hostname: braw" in meta


def test_render_user_data_has_cloud_config_header_and_no_nopasswd() -> None:
    user_data = render_user_data("mapache", "$6$fakehashvalue")
    assert user_data.startswith("#cloud-config\n")
    assert "NOPASSWD" not in user_data
    assert 'name: "mapache"' in user_data
    assert "sudo: ALL=(ALL) ALL" in user_data


def test_render_user_data_rejects_plaintext_password() -> None:
    with pytest.raises(ValueError):
        render_user_data("mapache", "not-a-hash")


def test_render_network_config_ethernet_and_wifi() -> None:
    eth_cfg = render_network_config("ethernet")
    assert "ethernets:" in eth_cfg
    assert "wifis:" not in eth_cfg

    wifi_cfg = render_network_config(
        mode="wifi",
        ssid="My:Home#WiFi",
        wifi_password='P@ss"word:123',
        country="pt",
    )
    assert 'regulatory-domain: "PT"' in wifi_cfg
    assert '"My:Home#WiFi":' in wifi_cfg
    assert 'password: "P@ss\\"word:123"' in wifi_cfg
