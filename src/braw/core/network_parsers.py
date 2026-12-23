# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    network_parsers.py                             ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 20:20:53 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 20:21:16 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Pure parsing helpers for Linux network routes, addresses, DNS, and traffic."""

from __future__ import annotations

import ipaddress
import json
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class DefaultRoute:
    """Primary outbound route discovered from Linux routing tables."""

    interface: str
    gateway_ip: str | None
    source_ip: str | None


@dataclass(frozen=True)
class InterfaceAddresses:
    """IPv4, IPv6, subnet, and MAC details for one network interface."""

    mac_address: str | None
    ipv4_address: str | None
    ipv4_subnet: str | None
    ipv4_is_dhcp: bool | None
    ipv6_addresses: list[str]


def parse_default_route_json(raw_json: str) -> DefaultRoute | None:
    """Parse `ip -j route show default` and pick the highest-priority route."""
    try:
        routes: list[dict[str, Any]] = json.loads(raw_json)
    except json.JSONDecodeError:
        return None

    if not routes:
        return None

    # Lower metric means higher priority in Linux routing (e.g., Ethernet beats Wi-Fi).
    routes.sort(key=lambda item: int(item.get("metric", 1000)))
    chosen = routes[0]
    interface = chosen.get("dev")
    if not interface:
        return None

    return DefaultRoute(
        interface=str(interface),
        gateway_ip=str(chosen["gateway"]) if chosen.get("gateway") else None,
        source_ip=str(chosen["prefsrc"]) if chosen.get("prefsrc") else None,
    )


def parse_interface_addr_json(raw_json: str) -> InterfaceAddresses:
    """Parse `ip -j addr show dev <iface>` into IPv4, subnet, IPv6, and MAC fields."""
    try:
        entries: list[dict[str, Any]] = json.loads(raw_json)
    except json.JSONDecodeError:
        return InterfaceAddresses(None, None, None, None, [])

    if not entries:
        return InterfaceAddresses(None, None, None, None, [])

    iface = entries[0]
    mac = str(iface["address"]).lower() if iface.get("address") else None

    ipv4_address: str | None = None
    ipv4_subnet: str | None = None
    ipv4_is_dhcp: bool | None = None
    ipv6_addresses: list[str] = []

    for info in iface.get("addr_info", []):
        family = info.get("family")
        local = info.get("local")
        prefix = info.get("prefixlen")
        if not local:
            continue

        if family == "inet" and ipv4_address is None:
            ipv4_address = str(local)
            ipv4_is_dhcp = bool(info.get("dynamic", False))
            if prefix is not None:
                network = ipaddress.IPv4Interface(f"{local}/{prefix}").network
                ipv4_subnet = str(network)
        elif family == "inet6":
            # Keep global/unique-local addresses as well as link-local for diagnostics.
            ipv6_addresses.append(str(local))

    return InterfaceAddresses(
        mac_address=mac,
        ipv4_address=ipv4_address,
        ipv4_subnet=ipv4_subnet,
        ipv4_is_dhcp=ipv4_is_dhcp,
        ipv6_addresses=ipv6_addresses,
    )


def parse_resolv_conf(contents: str) -> tuple[list[str], list[str]]:
    """Parse /etc/resolv.conf into (ipv4_dns_servers, ipv6_dns_servers)."""
    ipv4_servers: list[str] = []
    ipv6_servers: list[str] = []

    for line in contents.splitlines():
        cleaned = line.strip()
        if not cleaned or cleaned.startswith("#"):
            continue
        parts = cleaned.split()
        if len(parts) < 2 or parts[0].lower() != "nameserver":
            continue

        candidate = parts[1].split("%", 1)[0]  # Strip optional IPv6 zone suffix (e.g. %eth0)
        try:
            addr = ipaddress.ip_address(candidate)
        except ValueError:
            continue

        if addr.version == 4 and candidate not in ipv4_servers:
            ipv4_servers.append(candidate)
        elif addr.version == 6 and candidate not in ipv6_servers:
            ipv6_servers.append(candidate)

    return ipv4_servers, ipv6_servers


def calculate_throughput_kbps(
    rx_before: int,
    tx_before: int,
    rx_after: int,
    tx_after: int,
    elapsed_seconds: float,
) -> tuple[float, float]:
    """Compute (download_kbps, upload_kbps) in kilobytes/sec from two byte snapshots."""
    if elapsed_seconds <= 0:
        return (0.0, 0.0)

    rx_delta = max(0, rx_after - rx_before)
    tx_delta = max(0, tx_after - tx_before)
    return (
        round((rx_delta / 1024.0) / elapsed_seconds, 2),
        round((tx_delta / 1024.0) / elapsed_seconds, 2),
    )
