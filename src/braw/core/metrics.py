# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    metrics.py                                     ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 22:22:38 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/24 01:20:51 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Live Raspberry Pi hardware vitals and persistent 3-minute network traffic metrics."""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any

import psutil

from braw.core.network import (
    discover_network,
    read_link_speed_mbps,
    read_traffic_counters,
)
from braw.core.network_parsers import calculate_throughput_kbps
from braw.core.system import read_cpu_temperature

TRAFFIC_WINDOW_POINTS = 60  # 60 points * 3 seconds = 3 minutes of rolling history
TRAFFIC_SAMPLE_INTERVAL = 3.0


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
    """Tracks live KB/s and keeps a persistent 3-minute rolling history in memory."""

    def __init__(
        self,
        *,
        max_points: int = TRAFFIC_WINDOW_POINTS,
        interval_seconds: float = TRAFFIC_SAMPLE_INTERVAL,
    ) -> None:
        self._lock = threading.Lock()
        self._interval = interval_seconds
        self._last_sample: tuple[str, float, int, int] | None = None
        self._history: deque[dict[str, Any]] = deque(maxlen=max_points)
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def sample(self, interface: str | None) -> tuple[float, float]:
        """Compute (download_kbps, upload_kbps) since the last read and append to history."""
        if not interface:
            return (0.0, 0.0)

        counters = read_traffic_counters(interface)
        if counters is None:
            return (0.0, 0.0)

        now = time.monotonic()
        label = datetime.now().strftime("%H:%M:%S")

        with self._lock:
            prev = self._last_sample
            self._last_sample = (interface, now, counters.rx_bytes, counters.tx_bytes)

            if prev is None or prev[0] != interface:
                down_kbps, up_kbps = (0.0, 0.0)
            else:
                down_kbps, up_kbps = calculate_throughput_kbps(
                    rx_before=prev[2],
                    tx_before=prev[3],
                    rx_after=counters.rx_bytes,
                    tx_after=counters.tx_bytes,
                    elapsed_seconds=now - prev[1],
                )

            self._history.append({"label": label, "down": down_kbps, "up": up_kbps})
            return (down_kbps, up_kbps)

    def get_history(self) -> list[dict[str, Any]]:
        """Return a snapshot of the last 3 minutes of recorded traffic points."""
        with self._lock:
            return list(self._history)

    def get_latest(self) -> tuple[float, float]:
        """Return the most recent (download_kbps, upload_kbps) without forcing a new read."""
        with self._lock:
            if not self._history:
                return (0.0, 0.0)
            last = self._history[-1]
            return (float(last["down"]), float(last["up"]))

    def start_background(self) -> None:
        """Start a lightweight background thread sampling every 3 seconds."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run_loop,
                daemon=True,
                name="braw-traffic-sampler",
            )
            self._thread.start()

    def stop_background(self) -> None:
        self._stop_event.set()

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                net = discover_network(check_gateway=False)
                if net.active_interface:
                    self.sample(net.active_interface)
            except Exception:
                pass
            self._stop_event.wait(self._interval)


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

    # Use background history if already running; otherwise take an immediate sample.
    if tracker.get_history():
        down_kbps, up_kbps = tracker.get_latest()
    else:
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
