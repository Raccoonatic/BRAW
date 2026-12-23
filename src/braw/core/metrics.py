# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    metrics.py                                     ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 22:22:38 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 22:23:54 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Live Raspberry Pi hardware vitals and non-blocking network traffic metrics."""

from __future__ import annotations

import threading
import time
from dataclasses import asdict, dataclass
from typing import Any

import psutil

from braw.core.network import (
    discover_network,
    read_link_speed_mbps,
    read_traffic_counters,
)
from braw.core.network_parsers import calculate_throughput_kbps
from braw.core.system import read_cpu_temperature


@dataclass(frozen=True)
class HostMetrics:
    """Live Raspberry Pi / Linux host vitals for the Metrics dashboard."""

    cpu_percent: float
    ram_used_mb: int
    ram_total_mb: int
    ram_percent: float
    disk_used_gb: float
    disk_total_gb: float
    disk_percent: float
    cpu_temp_c: float | None
    cpu_temp_state: str  # "ok", "warn", "hot", or "unknown"
    uptime_seconds: int
    uptime_human: str
    active_interface: str | None
    link_speed_mbps: int | None
    download_kbps: float
    upload_kbps: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def format_uptime(seconds: int) -> str:
    """Turn raw uptime seconds into a readable string like '2d 4h 15m'."""
    total = max(0, int(seconds))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, _ = divmod(rem, 60)

    parts: list[str] = []
    if days:
        parts.append(f"{days}d")
    if hours or days:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    return " ".join(parts)


def classify_cpu_temp(temp_c: float | None) -> str:
    """Map CPU temperature to VIBE.md color bands: <65C ok, 65-75C warn, >75C hot."""
    if temp_c is None:
        return "unknown"
    if temp_c > 75.0:
        return "hot"
    if temp_c >= 65.0:
        return "warn"
    return "ok"


class TrafficTracker:
    """Remembers the last RX/TX byte sample to calculate live KB/s without sleeping."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._last_sample: tuple[str, float, int, int] | None = None

    def sample(self, interface: str | None) -> tuple[float, float]:
        """Return (download_kbps, upload_kbps) since the previous call."""
        if not interface:
            return (0.0, 0.0)

        counters = read_traffic_counters(interface)
        if counters is None:
            return (0.0, 0.0)

        now = time.monotonic()
        with self._lock:
            prev = self._last_sample
            self._last_sample = (interface, now, counters.rx_bytes, counters.tx_bytes)

        if prev is None or prev[0] != interface:
            return (0.0, 0.0)

        return calculate_throughput_kbps(
            rx_before=prev[2],
            tx_before=prev[3],
            rx_after=counters.rx_bytes,
            tx_after=counters.tx_bytes,
            elapsed_seconds=now - prev[1],
        )


def collect_host_metrics(tracker: TrafficTracker) -> HostMetrics:
    """Collect live CPU, RAM, storage, temperature, uptime, link speed, and traffic."""
    cpu_pct = round(float(psutil.cpu_percent(interval=None)), 1)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    gb = 1024 ** 3

    temp_c = read_cpu_temperature()
    uptime_sec = max(0, int(time.time() - psutil.boot_time()))

    net = discover_network(check_gateway=False)
    iface = net.active_interface
    link_speed = read_link_speed_mbps(iface) if iface else None
    down_kbps, up_kbps = tracker.sample(iface)

    return HostMetrics(
        cpu_percent=cpu_pct,
        ram_used_mb=int(mem.used // (1024 * 1024)),
        ram_total_mb=int(mem.total // (1024 * 1024)),
        ram_percent=round(float(mem.percent), 1),
        disk_used_gb=round(disk.used / gb, 2),
        disk_total_gb=round(disk.total / gb, 2),
        disk_percent=round(float(disk.percent), 1),
        cpu_temp_c=temp_c,
        cpu_temp_state=classify_cpu_temp(temp_c),
        uptime_seconds=uptime_sec,
        uptime_human=format_uptime(uptime_sec),
        active_interface=iface,
        link_speed_mbps=link_speed,
        download_kbps=down_kbps,
        upload_kbps=up_kbps,
    )
