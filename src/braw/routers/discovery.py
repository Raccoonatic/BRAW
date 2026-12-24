# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    discovery.py                                   ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 20:48:32 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/24 21:20:40 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Read-only gateway router identification via neighbor table, OUI lookup, and port probes."""

from __future__ import annotations

import json
import shutil
import socket
import subprocess
from typing import Any

from braw.routers.base import RouterInfo

# Small curated map of common home router OUI prefixes (first 3 octets of MAC address).
OUI_VENDORS: dict[str, str] = {
    "cc:ce:1e": "AVM FRITZ!Box",
    "dc:39:6f": "AVM FRITZ!Box",
    "e0:28:6d": "AVM FRITZ!Box",
    "50:c7:bf": "TP-Link",
    "b0:be:76": "TP-Link",
    "ac:84:c6": "TP-Link",
    "04:d4:c4": "ASUS",
    "1c:87:2c": "ASUS",
    "a8:5e:45": "ASUS",
    "c0:56:27": "Linksys",
    "28:c6:8e": "NETGEAR",
    "a0:04:60": "NETGEAR",
    "74:ac:b9": "Ubiquiti",
    "fc:ec:da": "Ubiquiti",
    "d4:ca:6d": "MikroTik",
    "64:d1:54": "MikroTik",
    "34:8a:ae": "Sagemcom (ISP Router)",
    "a4:91:b1": "Technicolor (ISP Router)",
    "00:e0:fc": "Huawei",
}

MANAGEMENT_PORTS: dict[int, str] = {
    80: "HTTP Web UI",
    443: "HTTPS Web UI",
    8080: "Alternate HTTP Web UI",
    22: "SSH (possible OpenWrt/advanced router)",
    49000: "TR-064 (possible FRITZ!Box)",
}


def parse_neighbor_mac(raw_json: str, target_ip: str) -> str | None:
    """Extract the lowercase MAC address for target_ip from `ip -j neigh show` output."""
    try:
        entries: list[dict[str, Any]] = json.loads(raw_json)
    except json.JSONDecodeError:
        return None

    for entry in entries:
        if str(entry.get("dst", "")) == target_ip and entry.get("lladdr"):
            return str(entry["lladdr"]).lower()
    return None


def lookup_gateway_mac(gateway_ip: str | None) -> str | None:
    """Query Linux's local neighbor table for the gateway router's MAC address."""
    if not gateway_ip or not shutil.which("ip"):
        return None
    try:
        result = subprocess.run(
            ["ip", "-j", "neigh", "show", gateway_ip],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if result.returncode != 0:
            return None
        return parse_neighbor_mac(result.stdout, gateway_ip)
    except (OSError, subprocess.SubprocessError):
        return None


def identify_manufacturer(mac_address: str | None) -> str:
    """Match the first 3 octets (OUI) of a MAC address to a known router brand."""
    if not mac_address:
        return "Unknown"
    parts = mac_address.lower().replace("-", ":").split(":")
    if len(parts) < 3:
        return "Unknown"
    prefix = ":".join(parts[:3])
    return OUI_VENDORS.get(prefix, "Unknown")


def probe_management_ports(
    gateway_ip: str | None,
    timeout: float = 0.6,
) -> tuple[list[int], list[str]]:
    """Perform a fast, read-only TCP check for standard router management ports."""
    if not gateway_ip:
        return ([], [])

    open_ports: list[int] = []
    protocols: list[str] = []
    for port, label in MANAGEMENT_PORTS.items():
        try:
            with socket.create_connection((gateway_ip, port), timeout=timeout):
                open_ports.append(port)
                protocols.append(label)
        except OSError:
            continue
    return open_ports, protocols


def discover_router(gateway_ip: str | None, *, probe_ports: bool = True) -> RouterInfo:
    """Identify the local gateway router without attempting any login or changes."""
    mac = lookup_gateway_mac(gateway_ip)
    manufacturer = identify_manufacturer(mac)
    open_ports, protocols = probe_management_ports(gateway_ip) if probe_ports else ([], [])

    admin_url: str | None = None
    if gateway_ip:
        if 80 in open_ports:
            admin_url = f"http://{gateway_ip}"
        elif 8080 in open_ports and 443 not in open_ports:
            admin_url = f"http://{gateway_ip}:8080"
        elif 443 in open_ports:
            admin_url = f"https://{gateway_ip}"
        else:
            admin_url = f"http://{gateway_ip}"

    return RouterInfo(
        gateway_ip=gateway_ip,
        mac_address=mac,
        manufacturer=manufacturer,
        model="Unknown (auto-detection limited without login)",
        admin_url=admin_url,
        open_ports=open_ports,
        detected_protocols=protocols,
    )
