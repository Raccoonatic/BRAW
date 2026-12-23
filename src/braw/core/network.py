# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    network.py                                     ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 20:21:29 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 20:37:22 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Live Linux network discovery, traffic counters, and snapshot persistence."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from braw.core.network_parsers import (
    parse_default_route_json,
    parse_interface_addr_json,
    parse_resolv_conf,
)
from braw.core.system import write_json_atomic


@dataclass(frozen=True)
class TrafficCounters:
    """Cumulative received (rx) and transmitted (tx) byte counters for an interface."""

    interface: str
    rx_bytes: int
    tx_bytes: int


@dataclass(frozen=True)
class NetworkSnapshot:
    """Complete network discovery report matching /var/lib/pihole-deployer/network.json."""

    timestamp_utc: str
    active_interface: str | None
    interface_kind: str  # "ethernet", "wifi", "other", or "unknown"
    mac_address: str | None
    ipv4_address: str | None
    ipv4_subnet: str | None
    ipv4_is_dhcp: bool | None
    gateway_ip: str | None
    gateway_reachable: bool
    link_speed_mbps: int | None
    ipv6_addresses: list[str]
    ipv4_dns_servers: list[str]
    ipv6_dns_servers: list[str]
    ipv6_dns_detected: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _run_ip_command(args: list[str]) -> str:
    """Run an `ip` subcommand safely and return stdout (empty string on failure)."""
    if not shutil.which("ip"):
        return ""
    try:
        result = subprocess.run(
            ["ip", *args],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return result.stdout if result.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def detect_interface_kind(interface: str, sys_net_path: Path = Path("/sys/class/net")) -> str:
    """Classify an interface name as ethernet, wifi, or other."""
    entry = sys_net_path / interface
    if (entry / "wireless").exists() or interface.startswith(("wl", "wlan")):
        return "wifi"
    if interface.startswith(("eth", "en")):
        return "ethernet"
    return "other"


def read_link_speed_mbps(
    interface: str,
    sys_net_path: Path = Path("/sys/class/net"),
) -> int | None:
    """Read Ethernet link speed in Mbps (returns None on Wi-Fi or unsupported drivers)."""
    speed_file = sys_net_path / interface / "speed"
    try:
        raw = speed_file.read_text(encoding="utf-8").strip()
        value = int(raw)
        return value if value > 0 else None
    except (OSError, ValueError):
        return None


def read_traffic_counters(
    interface: str,
    sys_net_path: Path = Path("/sys/class/net"),
) -> TrafficCounters | None:
    """Read cumulative RX/TX byte counters for live Metrics traffic charts."""
    stats_dir = sys_net_path / interface / "statistics"
    try:
        rx_bytes = int((stats_dir / "rx_bytes").read_text(encoding="utf-8").strip())
        tx_bytes = int((stats_dir / "tx_bytes").read_text(encoding="utf-8").strip())
        return TrafficCounters(interface=interface, rx_bytes=rx_bytes, tx_bytes=tx_bytes)
    except (OSError, ValueError):
        return None


def check_gateway_reachable(gateway_ip: str | None, timeout_sec: int = 2) -> bool:
    """Send a single quick ICMP ping to verify the router/gateway responds."""
    if not gateway_ip or not shutil.which("ping"):
        return False
    try:
        result = subprocess.run(
            ["ping", "-c", "1", "-W", str(timeout_sec), gateway_ip],
            capture_output=True,
            timeout=timeout_sec + 2,
            check=False,
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def read_system_dns(resolv_path: Path = Path("/etc/resolv.conf")) -> tuple[list[str], list[str]]:
    """Read configured IPv4 and IPv6 DNS servers from /etc/resolv.conf."""
    try:
        contents = resolv_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ([], [])
    return parse_resolv_conf(contents)


def discover_network(check_gateway: bool = True) -> NetworkSnapshot:
    """Collect active interface, IPv4/IPv6, subnet, gateway, MAC, speed, and DNS details."""
    route = parse_default_route_json(_run_ip_command(["-j", "route", "show", "default"]))
    ipv4_dns, ipv6_dns = read_system_dns()
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")

    if route is None:
        return NetworkSnapshot(
            timestamp_utc=timestamp,
            active_interface=None,
            interface_kind="unknown",
            mac_address=None,
            ipv4_address=None,
            ipv4_subnet=None,
            ipv4_is_dhcp=None,
            gateway_ip=None,
            gateway_reachable=False,
            link_speed_mbps=None,
            ipv6_addresses=[],
            ipv4_dns_servers=ipv4_dns,
            ipv6_dns_servers=ipv6_dns,
            ipv6_dns_detected=bool(ipv6_dns),
        )

    addr_info = parse_interface_addr_json(
        _run_ip_command(["-j", "addr", "show", "dev", route.interface])
    )
    gateway_ok = check_gateway_reachable(route.gateway_ip) if check_gateway else False

    return NetworkSnapshot(
        timestamp_utc=timestamp,
        active_interface=route.interface,
        interface_kind=detect_interface_kind(route.interface),
        mac_address=addr_info.mac_address,
        ipv4_address=addr_info.ipv4_address or route.source_ip,
        ipv4_subnet=addr_info.ipv4_subnet,
        ipv4_is_dhcp=addr_info.ipv4_is_dhcp,
        gateway_ip=route.gateway_ip,
        gateway_reachable=gateway_ok,
        link_speed_mbps=read_link_speed_mbps(route.interface),
        ipv6_addresses=addr_info.ipv6_addresses,
        ipv4_dns_servers=ipv4_dns,
        ipv6_dns_servers=ipv6_dns,
        ipv6_dns_detected=bool(ipv6_dns),
    )


def save_network_snapshot(snapshot: NetworkSnapshot, state_dir: Path) -> Path:
    """Persist network.json atomically into BRAW's state directory."""
    target = state_dir / "network.json"
    write_json_atomic(target, snapshot.to_dict(), mode=0o644)
    return target
