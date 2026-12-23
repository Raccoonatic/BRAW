# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    test_system.py                                 ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:14:12 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 19:14:41 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Automated unit tests for braw.core.system."""

from __future__ import annotations

import json
from pathlib import Path

from braw.core.system import (
    HardwareInfo,
    InspectionReport,
    NetworkInterfaceSummary,
    OperatingSystemInfo,
    evaluate_compatibility,
    parse_os_release,
    parse_ss_listening_ports,
    read_cpu_temperature,
    read_device_model,
    read_memory_mb,
    save_inspection_snapshots,
)


def test_read_device_model_strips_null_bytes(tmp_path: Path) -> None:
    model_file = tmp_path / "model"
    model_file.write_bytes(b"Raspberry Pi 4 Model B Rev 1.5\x00")
    assert read_device_model(model_file) == "Raspberry Pi 4 Model B Rev 1.5"


def test_parse_os_release(tmp_path: Path) -> None:
    os_file = tmp_path / "os-release"
    os_file.write_text(
        'PRETTY_NAME="Debian GNU/Linux 12 (bookworm)"\n'
        "ID=debian\n"
        'VERSION_ID="12"\n'
        "VERSION_CODENAME=bookworm\n",
        encoding="utf-8",
    )
    parsed = parse_os_release(os_file)
    assert parsed["ID"] == "debian"
    assert parsed["VERSION_CODENAME"] == "bookworm"
    assert parsed["PRETTY_NAME"] == "Debian GNU/Linux 12 (bookworm)"


def test_read_memory_mb(tmp_path: Path) -> None:
    meminfo = tmp_path / "meminfo"
    meminfo.write_text(
        "MemTotal:        4096000 kB\n"
        "MemFree:         1024000 kB\n"
        "MemAvailable:    3072000 kB\n",
        encoding="utf-8",
    )
    assert read_memory_mb(meminfo) == (4000, 3000)


def test_read_cpu_temperature(tmp_path: Path) -> None:
    temp_file = tmp_path / "temp"
    temp_file.write_text("48250\n", encoding="utf-8")
    assert read_cpu_temperature(temp_file) == 48.2
    assert read_cpu_temperature(tmp_path / "missing") is None


def test_parse_ss_listening_ports_ignores_mdns_5353() -> None:
    sample_ss = (
        "udp   UNCONN 0  0  0.0.0.0:5353          0.0.0.0:*\n"
        "tcp   LISTEN 0  5  127.0.0.53%lo:53      0.0.0.0:*\n"
        "tcp   LISTEN 0  5  [::]:8085             [::]:*\n"
    )
    ports = parse_ss_listening_ports(sample_ss)
    assert 53 in ports
    assert 8085 in ports
    assert 5353 in ports
    assert 80 not in ports


def test_compatibility_ideal_pi4_returns_working() -> None:
    hw = HardwareInfo(
        model="Raspberry Pi 4 Model B Rev 1.5",
        is_raspberry_pi=True,
        architecture="aarch64",
        bitness=64,
        cpu_cores=4,
        ram_total_mb=3880,
        ram_available_mb=3400,
        disk_total_gb=58.4,
        disk_free_gb=52.1,
        cpu_temp_c=47.5,
        interfaces=[NetworkInterfaceSummary(name="eth0", kind="ethernet", state="up")],
    )
    os_info = OperatingSystemInfo(
        pretty_name="Debian GNU/Linux 12 (bookworm)",
        os_id="debian",
        version_id="12",
        version_codename="bookworm",
        kernel_release="6.6.51+rpt-rpi-v8",
        python_version="3.11.2",
        package_manager="apt-get",
        internet_reachable=True,
        pihole_installed=False,
        port_53_in_use=False,
        port_8085_in_use=False,
    )

    overall, checks = evaluate_compatibility(hw, os_info)
    assert overall == "Working"
    assert all(c.status == "Working" for c in checks)


def test_compatibility_flags_port_53_conflict_on_workstation() -> None:
    hw = HardwareInfo(
        model="Generic Linux (x86_64)",
        is_raspberry_pi=False,
        architecture="x86_64",
        bitness=64,
        cpu_cores=8,
        ram_total_mb=16000,
        ram_available_mb=10000,
        disk_total_gb=250.0,
        disk_free_gb=120.0,
        cpu_temp_c=None,
        interfaces=[NetworkInterfaceSummary(name="wlp2s0", kind="wifi", state="up")],
    )
    os_info = OperatingSystemInfo(
        pretty_name="Ubuntu 24.04 LTS",
        os_id="ubuntu",
        version_id="24.04",
        version_codename="noble",
        kernel_release="6.8.0",
        python_version="3.12.3",
        package_manager="apt-get",
        internet_reachable=True,
        pihole_installed=False,
        port_53_in_use=True,
        port_8085_in_use=False,
    )

    overall, checks = evaluate_compatibility(hw, os_info)
    assert overall == "Needs attention"
    port_check = next(c for c in checks if c.name == "DNS Port 53")
    assert port_check.status == "Needs attention"


def test_compatibility_blocks_low_ram_and_old_arch() -> None:
    hw = HardwareInfo(
        model="Raspberry Pi Model B Rev 2",
        is_raspberry_pi=True,
        architecture="armv6l",
        bitness=32,
        cpu_cores=1,
        ram_total_mb=256,
        ram_available_mb=120,
        disk_total_gb=8.0,
        disk_free_gb=1.1,
        cpu_temp_c=82.4,
        interfaces=[],
    )
    os_info = OperatingSystemInfo(
        pretty_name="Alpine Linux",
        os_id="alpine",
        version_id="3.20",
        version_codename="unknown",
        kernel_release="6.6.0",
        python_version="3.11.9",
        package_manager=None,
        internet_reachable=False,
        pihole_installed=False,
        port_53_in_use=False,
        port_8085_in_use=False,
    )

    overall, checks = evaluate_compatibility(hw, os_info)
    assert overall == "Unsupported"
    unsupported_names = {c.name for c in checks if c.status == "Unsupported"}
    assert {"CPU Architecture", "Operating System", "Memory (RAM)", "Storage Space"} <= unsupported_names


def test_save_inspection_snapshots_writes_valid_json_without_temp_files(tmp_path: Path) -> None:
    hw = HardwareInfo(
        model="Raspberry Pi 4 Model B",
        is_raspberry_pi=True,
        architecture="aarch64",
        bitness=64,
        cpu_cores=4,
        ram_total_mb=4096,
        ram_available_mb=3500,
        disk_total_gb=64.0,
        disk_free_gb=55.0,
        cpu_temp_c=45.0,
        interfaces=[],
    )
    os_info = OperatingSystemInfo(
        pretty_name="Debian GNU/Linux 12 (bookworm)",
        os_id="debian",
        version_id="12",
        version_codename="bookworm",
        kernel_release="6.6",
        python_version="3.11.2",
        package_manager="apt-get",
        internet_reachable=True,
        pihole_installed=False,
        port_53_in_use=False,
        port_8085_in_use=False,
    )
    report = InspectionReport(
        timestamp_utc="2026-12-23T18:00:00+00:00",
        overall_status="Working",
        hardware=hw,
        operating_system=os_info,
        checks=[],
    )

    hw_path, os_path = save_inspection_snapshots(report, tmp_path)
    assert hw_path.name == "hardware.json"
    assert os_path.name == "operating-system.json"
    assert json.loads(hw_path.read_text(encoding="utf-8"))["architecture"] == "aarch64"
    assert json.loads(os_path.read_text(encoding="utf-8"))["os_id"] == "debian"
    assert list(tmp_path.glob("*.tmp")) == []
