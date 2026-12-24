# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    system.py                                      ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 19:12:16 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/24 21:20:42 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Read-only hardware, OS, and compatibility inspection for BRAW."""

from __future__ import annotations

import json
import os
import platform
import shutil
import socket
import struct
import subprocess
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class NetworkInterfaceSummary:
    """Basic status of a single Linux network interface."""

    name: str
    kind: str  # "ethernet", "wifi", or "other"
    state: str  # "up", "down", or "unknown"


@dataclass(frozen=True)
class HardwareInfo:
    """Hardware snapshot matching /var/lib/pihole-deployer/hardware.json."""

    model: str
    is_raspberry_pi: bool
    architecture: str
    bitness: int
    cpu_cores: int
    ram_total_mb: int
    ram_available_mb: int
    disk_total_gb: float
    disk_free_gb: float
    cpu_temp_c: float | None
    interfaces: list[NetworkInterfaceSummary]


@dataclass(frozen=True)
class OperatingSystemInfo:
    """OS & environment snapshot matching /var/lib/pihole-deployer/operating-system.json."""

    pretty_name: str
    os_id: str
    version_id: str
    version_codename: str
    kernel_release: str
    python_version: str
    package_manager: str | None
    internet_reachable: bool
    pihole_installed: bool
    port_53_in_use: bool
    port_8085_in_use: bool
    braw_service_active: bool = False


@dataclass(frozen=True)
class CompatibilityCheck:
    """Single human-readable compatibility rule result."""

    name: str
    status: str  # "Working", "Needs attention", or "Unsupported"
    summary: str
    detail: str


@dataclass(frozen=True)
class InspectionReport:
    """Complete read-only inspection output."""

    timestamp_utc: str
    overall_status: str  # "Working", "Needs attention", or "Unsupported"
    hardware: HardwareInfo
    operating_system: OperatingSystemInfo
    checks: list[CompatibilityCheck]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def read_device_model(model_path: Path = Path("/proc/device-tree/model")) -> str:
    """Return the board model on a Raspberry Pi, or a generic Linux label."""
    try:
        # Raspberry Pi device-tree files end with a null byte (\x00).
        raw = model_path.read_text(encoding="utf-8", errors="ignore")
        cleaned = raw.replace("\x00", "").strip()
        if cleaned:
            return cleaned
    except OSError:
        pass
    return f"Generic Linux ({platform.machine()})"


def parse_os_release(os_release_path: Path = Path("/etc/os-release")) -> dict[str, str]:
    """Parse KEY=VALUE pairs from /etc/os-release into a dictionary."""
    data: dict[str, str] = {}
    try:
        for line in os_release_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            data[key.strip()] = value.strip().strip('"').strip("'")
    except OSError:
        pass
    return data


def read_memory_mb(meminfo_path: Path = Path("/proc/meminfo")) -> tuple[int, int]:
    """Return (total_mb, available_mb) read from /proc/meminfo."""
    values_kb: dict[str, int] = {}
    try:
        for line in meminfo_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0].endswith(":"):
                key = parts[0].rstrip(":")
                if parts[1].isdigit():
                    values_kb[key] = int(parts[1])
    except OSError:
        return (0, 0)

    total_mb = values_kb.get("MemTotal", 0) // 1024
    available_mb = values_kb.get("MemAvailable", values_kb.get("MemFree", 0)) // 1024
    return (total_mb, available_mb)


def read_disk_gb(mount_point: str = "/") -> tuple[float, float]:
    """Return (total_gb, free_gb) for the root filesystem."""
    usage = shutil.disk_usage(mount_point)
    gb = 1024 ** 3
    return (round(usage.total / gb, 2), round(usage.free / gb, 2))


def read_cpu_temperature(
    thermal_path: Path = Path("/sys/class/thermal/thermal_zone0/temp"),
) -> float | None:
    """Return CPU temperature in Celsius, or None if no sensor is exposed."""
    try:
        raw = thermal_path.read_text(encoding="utf-8").strip()
        if raw.lstrip("-").isdigit():
            # Linux reports thermal zones in millidegrees Celsius (e.g., 48250 = 48.3°C).
            return round(int(raw) / 1000.0, 1)
    except OSError:
        pass
    return None


def list_network_interfaces(
    sys_net_path: Path = Path("/sys/class/net"),
) -> list[NetworkInterfaceSummary]:
    """List non-loopback network interfaces and whether they are Ethernet or Wi-Fi."""
    interfaces: list[NetworkInterfaceSummary] = []
    if not sys_net_path.exists():
        return interfaces

    for entry in sorted(sys_net_path.iterdir(), key=lambda p: p.name):
        name = entry.name
        if name == "lo" or not entry.is_dir():
            continue

        if (entry / "wireless").exists() or name.startswith(("wl", "wlan")):
            kind = "wifi"
        elif name.startswith(("eth", "en")):
            kind = "ethernet"
        else:
            kind = "other"

        try:
            state = (entry / "operstate").read_text(encoding="utf-8").strip().lower()
        except OSError:
            state = "unknown"

        interfaces.append(NetworkInterfaceSummary(name=name, kind=kind, state=state))

    return interfaces


def parse_ss_listening_ports(ss_output: str) -> set[int]:
    """Extract listening TCP/UDP port numbers from `ss -tuln` output."""
    ports: set[int] = set()
    for line in ss_output.splitlines():
        parts = line.split()
        if len(parts) < 5 or parts[0].lower() == "netid":
            continue
        local_address = parts[4]
        if ":" not in local_address:
            continue
        port_str = local_address.rsplit(":", 1)[-1]
        if port_str.isdigit():
            ports.add(int(port_str))
    return ports


def get_listening_ports() -> set[int]:
    """Inspect currently bound local TCP/UDP ports without requiring sudo."""
    if not shutil.which("ss"):
        return set()
    try:
        result = subprocess.run(
            ["ss", "-tulnH"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return parse_ss_listening_ports(result.stdout)
    except (OSError, subprocess.SubprocessError):
        return set()


def check_internet_connectivity(host: str = "1.1.1.1", port: int = 53, timeout: float = 2.0) -> bool:
    """Check basic outbound IP reachability without relying on local DNS."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def detect_package_manager() -> str | None:
    """Return the system's supported package manager if present."""
    for manager in ("apt-get", "apt"):
        if shutil.which(manager):
            return manager
    return None


def detect_pihole_installed() -> bool:
    """Return True if a Pi-hole binary or configuration directory already exists."""
    return shutil.which("pihole") is not None or Path("/etc/pihole").is_dir()


def detect_braw_service_active() -> bool:
    """Return True if BRAW's own systemd service is currently active."""
    if not shutil.which("systemctl"):
        return False
    try:
        result = subprocess.run(
            ["systemctl", "is-active", "--quiet", "braw.service"],
            capture_output=True,
            timeout=3,
            check=False,
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def evaluate_compatibility(
    hardware: HardwareInfo,
    os_info: OperatingSystemInfo,
) -> tuple[str, list[CompatibilityCheck]]:
    """Assess whether this system can safely run BRAW + Pi-hole."""
    checks: list[CompatibilityCheck] = []

    # 1. CPU Architecture
    if hardware.architecture == "aarch64":
        checks.append(
            CompatibilityCheck(
                name="CPU Architecture",
                status="Working",
                summary=f"64-bit ARM ({hardware.architecture})",
                detail="Matches BRAW's verified Raspberry Pi 4 64-bit target.",
            )
        )
    elif hardware.architecture == "armv7l":
        checks.append(
            CompatibilityCheck(
                name="CPU Architecture",
                status="Needs attention",
                summary="32-bit ARM (armv7l)",
                detail="Supported by Pi-hole, but 64-bit Raspberry Pi OS Lite is recommended on Pi 4.",
            )
        )
    elif hardware.architecture == "x86_64":
        checks.append(
            CompatibilityCheck(
                name="CPU Architecture",
                status="Needs attention",
                summary="64-bit Intel/AMD (x86_64)",
                detail="Great for local BRAW development and testing, but not a Raspberry Pi target.",
            )
        )
    else:
        checks.append(
            CompatibilityCheck(
                name="CPU Architecture",
                status="Unsupported",
                summary=f"Unsupported architecture ({hardware.architecture})",
                detail="BRAW v1.0 requires a 64-bit ARM (aarch64) Raspberry Pi.",
            )
        )

    # 2. Operating System & Package Manager
    if os_info.os_id in {"debian", "raspbian", "ubuntu"} and os_info.package_manager:
        checks.append(
            CompatibilityCheck(
                name="Operating System",
                status="Working",
                summary=os_info.pretty_name,
                detail=f"APT package manager ({os_info.package_manager}) is available.",
            )
        )
    else:
        checks.append(
            CompatibilityCheck(
                name="Operating System",
                status="Unsupported",
                summary=os_info.pretty_name,
                detail="BRAW expects Debian / Raspberry Pi OS with the apt package manager.",
            )
        )

    # 3. Memory (RAM)
    if hardware.ram_total_mb < 512:
        checks.append(
            CompatibilityCheck(
                name="Memory (RAM)",
                status="Unsupported",
                summary=f"{hardware.ram_total_mb} MB total",
                detail="At least 512 MB of RAM is required; 2-4 GB is recommended.",
            )
        )
    elif hardware.ram_total_mb < 1024:
        checks.append(
            CompatibilityCheck(
                name="Memory (RAM)",
                status="Needs attention",
                summary=f"{hardware.ram_total_mb} MB total ({hardware.ram_available_mb} MB free)",
                detail="Usable for basic Pi-hole, though 2-4 GB provides much safer headroom.",
            )
        )
    else:
        checks.append(
            CompatibilityCheck(
                name="Memory (RAM)",
                status="Working",
                summary=f"{hardware.ram_total_mb} MB total ({hardware.ram_available_mb} MB available)",
                detail="Plenty of headroom for Pi-hole, BRAW, metrics, and future Unbound.",
            )
        )

    # 4. Storage
    if hardware.disk_free_gb < 2.0:
        checks.append(
            CompatibilityCheck(
                name="Storage Space",
                status="Unsupported",
                summary=f"{hardware.disk_free_gb:.2f} GB free of {hardware.disk_total_gb:.2f} GB",
                detail="At least 2 GB of free space is required for packages, Gravity, and backups.",
            )
        )
    elif hardware.disk_free_gb < 5.0:
        checks.append(
            CompatibilityCheck(
                name="Storage Space",
                status="Needs attention",
                summary=f"{hardware.disk_free_gb:.2f} GB free of {hardware.disk_total_gb:.2f} GB",
                detail="Enough to install, but keep an eye on log and backup space.",
            )
        )
    else:
        checks.append(
            CompatibilityCheck(
                name="Storage Space",
                status="Working",
                summary=f"{hardware.disk_free_gb:.2f} GB free of {hardware.disk_total_gb:.2f} GB",
                detail="Healthy storage headroom for logs, SQLite state, and configuration backups.",
            )
        )

    # 5. DNS Port 53
    if os_info.port_53_in_use and not os_info.pihole_installed:
        checks.append(
            CompatibilityCheck(
                name="DNS Port 53",
                status="Needs attention",
                summary="Port 53 is already in use",
                detail="Another DNS service (often systemd-resolved on desktop Linux) is bound to port 53.",
            )
        )
    elif os_info.port_53_in_use and os_info.pihole_installed:
        checks.append(
            CompatibilityCheck(
                name="DNS Port 53",
                status="Working",
                summary="Port 53 active (Pi-hole already detected)",
                detail="Existing Pi-hole installation detected; BRAW will avoid blindly reinstalling.",
            )
        )
    else:
        checks.append(
            CompatibilityCheck(
                name="DNS Port 53",
                status="Working",
                summary="Port 53 is free",
                detail="Ready for Pi-hole's DNS engine (pihole-FTL).",
            )
        )

    # 6. BRAW Dashboard Port 8085
    if os_info.port_8085_in_use and os_info.braw_service_active:
        checks.append(
            CompatibilityCheck(
                name="Dashboard Port 8085",
                status="Working",
                summary="Port 8085 active (BRAW dashboard running)",
                detail="BRAW's local web dashboard is currently serving on port 8085.",
            )
        )
    elif os_info.port_8085_in_use:
        checks.append(
            CompatibilityCheck(
                name="Dashboard Port 8085",
                status="Needs attention",
                summary="Port 8085 is already in use",
                detail="BRAW may already be running, or another service occupies port 8085.",
            )
        )
    else:
        checks.append(
            CompatibilityCheck(
                name="Dashboard Port 8085",
                status="Working",
                summary="Port 8085 is free",
                detail="Ready for the BRAW local web dashboard.",
            )
        )

    # 7. Internet Connectivity
    if os_info.internet_reachable:
        checks.append(
            CompatibilityCheck(
                name="Internet Connectivity",
                status="Working",
                summary="Outbound internet reachable",
                detail="Required packages and Pi-hole can be downloaded during setup.",
            )
        )
    else:
        checks.append(
            CompatibilityCheck(
                name="Internet Connectivity",
                status="Needs attention",
                summary="No outbound internet detected",
                detail="Connect Ethernet or Wi-Fi before running installation.",
            )
        )

    # 8. CPU Temperature (when sensor is present)
    if hardware.cpu_temp_c is not None:
        if hardware.cpu_temp_c >= 80.0:
            checks.append(
                CompatibilityCheck(
                    name="CPU Temperature",
                    status="Needs attention",
                    summary=f"{hardware.cpu_temp_c:.1f} °C (Hot)",
                    detail="Approaching thermal throttling; verify heatsink contact and airflow.",
                )
            )
        else:
            checks.append(
                CompatibilityCheck(
                    name="CPU Temperature",
                    status="Working",
                    summary=f"{hardware.cpu_temp_c:.1f} °C",
                    detail="Within safe operating temperatures.",
                )
            )

    statuses = {c.status for c in checks}
    if "Unsupported" in statuses:
        overall = "Unsupported"
    elif "Needs attention" in statuses:
        overall = "Needs attention"
    else:
        overall = "Working"

    return overall, checks


def collect_inspection_report(check_network: bool = True) -> InspectionReport:
    """Gather all hardware and OS facts and evaluate compatibility."""
    model = read_device_model()
    ram_total_mb, ram_available_mb = read_memory_mb()
    disk_total_gb, disk_free_gb = read_disk_gb("/")
    os_release = parse_os_release()
    listening_ports = get_listening_ports()

    hardware = HardwareInfo(
        model=model,
        is_raspberry_pi="raspberry pi" in model.lower(),
        architecture=platform.machine(),
        bitness=struct.calcsize("P") * 8,
        cpu_cores=os.cpu_count() or 1,
        ram_total_mb=ram_total_mb,
        ram_available_mb=ram_available_mb,
        disk_total_gb=disk_total_gb,
        disk_free_gb=disk_free_gb,
        cpu_temp_c=read_cpu_temperature(),
        interfaces=list_network_interfaces(),
    )

    os_info = OperatingSystemInfo(
        pretty_name=os_release.get("PRETTY_NAME", platform.platform()),
        os_id=os_release.get("ID", "unknown").lower(),
        version_id=os_release.get("VERSION_ID", "unknown"),
        version_codename=os_release.get("VERSION_CODENAME", "unknown"),
        kernel_release=platform.release(),
        python_version=platform.python_version(),
        package_manager=detect_package_manager(),
        internet_reachable=check_internet_connectivity() if check_network else False,
        pihole_installed=detect_pihole_installed(),
        port_53_in_use=53 in listening_ports,
        port_8085_in_use=8085 in listening_ports,
        braw_service_active=detect_braw_service_active(),
    )

    overall_status, checks = evaluate_compatibility(hardware, os_info)
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")

    return InspectionReport(
        timestamp_utc=timestamp,
        overall_status=overall_status,
        hardware=hardware,
        operating_system=os_info,
        checks=checks,
    )


def write_json_atomic(
    target_path: Path,
    payload: dict[str, Any],
    mode: int = 0o644,
) -> None:
    """Write JSON atomically so sudden power loss cannot corrupt files."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{target_path.name}.",
        suffix=".tmp",
        dir=target_path.parent,
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temp_path, mode)
        os.replace(temp_path, target_path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


def save_inspection_snapshots(report: InspectionReport, state_dir: Path) -> tuple[Path, Path]:
    """Persist hardware.json and operating-system.json into the state directory."""
    hardware_path = state_dir / "hardware.json"
    os_path = state_dir / "operating-system.json"

    write_json_atomic(
        hardware_path,
        {"timestamp_utc": report.timestamp_utc, **asdict(report.hardware)},
    )
    write_json_atomic(
        os_path,
        {"timestamp_utc": report.timestamp_utc, **asdict(report.operating_system)},
    )
    return hardware_path, os_path
