# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    pihole_client.py                               ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 21:05:56 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 12:54:16 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Synced single-source-of-truth client for Pi-hole v6 controls and metrics."""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from braw.core.pihole_config import (
    get_upstream_preset,
    parse_pihole_versions,
    validate_blocklist_url,
    validate_domain,
    validate_pause_duration,
)

# Pi-hole v6 FTL query status codes that represent a blocked DNS query.
BLOCKED_QUERY_STATUSES = (1, 4, 5, 6, 7, 8, 9, 10, 11, 15, 16, 18)


@dataclass(frozen=True)
class CommandResult:
    """Structured outcome of a Pi-hole control or dry-run action."""

    ok: bool
    dry_run: bool
    command: list[str]
    stdout: str
    stderr: str


@dataclass(frozen=True)
class PiholeSummary:
    """Key Pi-hole metrics shown on BRAW's Control Panel and Metrics dashboard."""

    installed: bool
    blocking_enabled: bool | None
    total_queries_24h: int
    blocked_queries_24h: int
    percent_blocked_24h: float
    domains_on_blocklists: int
    active_clients_24h: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class PiholeClient:
    """Direct interface to Pi-hole v6 (reads live Pi-hole state; mutates via priv helper)."""

    def __init__(
        self,
        *,
        helper_script: Path = Path("/opt/pihole-deployer/scripts/braw-priv-helper.sh"),
        use_sudo: bool = True,
        dry_run: bool = False,
        ftl_db_path: Path = Path("/etc/pihole/pihole-FTL.db"),
        gravity_db_path: Path = Path("/etc/pihole/gravity.db"),
        status_cache_ttl: float = 4.0,
    ) -> None:
        self.helper_script = helper_script
        self.use_sudo = use_sudo
        self.dry_run = dry_run
        self.ftl_db_path = ftl_db_path
        self.gravity_db_path = gravity_db_path
        self._status_cache_ttl = status_cache_ttl
        self._cached_blocking: bool | None = None
        self._cached_blocking_at: float = 0.0
        self._cached_blocking_valid: bool = False

    def _run_helper(self, *args: str, timeout: int = 120) -> CommandResult:
        """Execute one whitelisted action through braw-priv-helper.sh (or simulate in dry-run)."""
        cmd = (["sudo", "-n"] if self.use_sudo else []) + [str(self.helper_script), *args]
        if self.dry_run:
            return CommandResult(
                ok=True,
                dry_run=True,
                command=cmd,
                stdout=f"[DRY-RUN] Would run: {' '.join(cmd)}",
                stderr="",
            )

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            return CommandResult(
                ok=proc.returncode == 0,
                dry_run=False,
                command=cmd,
                stdout=proc.stdout.strip(),
                stderr=proc.stderr.strip(),
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return CommandResult(ok=False, dry_run=False, command=cmd, stdout="", stderr=str(exc))

    def _open_readonly_db(self, db_path: Path) -> sqlite3.Connection | None:
        """Open a Pi-hole SQLite database strictly in read-only URI mode."""
        if not db_path.is_file():
            return None
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=3.0)
            conn.row_factory = sqlite3.Row
            return conn
        except sqlite3.Error:
            return None

    # --- Synced Everyday Controls (Write Directly to Pi-hole) ---

    def is_installed(self) -> bool:
        return shutil.which("pihole") is not None or Path("/etc/pihole").is_dir()

    def _invalidate_status_cache(self) -> None:
        self._cached_blocking_valid = False

    def get_blocking_status(self) -> bool | None:
        """Query live Pi-hole blocking status (`pihole status`) with a short TTL cache."""
        now = time.monotonic()
        if self._cached_blocking_valid and (now - self._cached_blocking_at) < self._status_cache_ttl:
            return self._cached_blocking

        result: bool | None = None
        if shutil.which("pihole"):
            try:
                proc = subprocess.run(
                    ["pihole", "status"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                output = proc.stdout.lower()
                if "blocking is enabled" in output:
                    result = True
                elif "blocking is disabled" in output:
                    result = False
            except (OSError, subprocess.SubprocessError):
                result = None

        self._cached_blocking = result
        self._cached_blocking_at = now
        self._cached_blocking_valid = True
        return result

    def enable_blocking(self) -> CommandResult:
        self._invalidate_status_cache()
        return self._run_helper("pihole-enable")

    def disable_blocking(self, duration: str | None = None) -> CommandResult:
        self._invalidate_status_cache()
        if duration:
            clean = validate_pause_duration(duration)
            return self._run_helper("pihole-disable", clean)
        return self._run_helper("pihole-disable")

    def allow_domain(self, domain: str) -> CommandResult:
        return self._run_helper("pihole-allow", validate_domain(domain))

    def remove_allowed_domain(self, domain: str) -> CommandResult:
        return self._run_helper("pihole-allow-remove", validate_domain(domain))

    def deny_domain(self, domain: str) -> CommandResult:
        return self._run_helper("pihole-deny", validate_domain(domain))

    def remove_denied_domain(self, domain: str) -> CommandResult:
        return self._run_helper("pihole-deny-remove", validate_domain(domain))

    def add_blocklist(self, url: str) -> CommandResult:
        """Add an adlist URL to Gravity and rebuild Gravity so it takes effect immediately."""
        return self._run_helper("pihole-blocklist-add", validate_blocklist_url(url), timeout=300)

    def remove_blocklist(self, url: str) -> CommandResult:
        """Remove an adlist URL from Gravity and rebuild Gravity."""
        return self._run_helper("pihole-blocklist-remove", validate_blocklist_url(url), timeout=300)

    def update_gravity(self) -> CommandResult:
        """Run `pihole -g` to refresh all subscribed blocklists."""
        return self._run_helper("pihole-gravity", timeout=300)

    def install_unbound(self) -> CommandResult:
        """Install and configure Unbound as a local recursive DNS resolver on 127.0.0.1#5335."""
        return self._run_helper("unbound-install", timeout=300)

    def import_firebog_green_lists(self) -> CommandResult:
        """Import Firebog's verified green (ticked) blocklists into Gravity and rebuild."""
        return self._run_helper("pihole-firebog-import", timeout=300)

    def set_upstream_preset(self, preset_key: str) -> CommandResult:
        """Configure Pi-hole v6 dns.upstreams using a validated resolver preset."""
        preset = get_upstream_preset(preset_key)
        servers_json = json.dumps(list(preset.servers))
        return self._run_helper("pihole-set-upstreams", servers_json)

    def restart_dns(self) -> CommandResult:
        self._invalidate_status_cache()
        return self._run_helper("pihole-restart-dns", timeout=30)

    def reboot_pi(self) -> CommandResult:
        return self._run_helper("system-reboot", timeout=15)

    # --- Live Read-Only Metrics & Lists (Single Source of Truth) ---

    def get_summary_metrics(self) -> PiholeSummary:
        """Read 24-hour query totals, percentage blocked, clients, and blocklist count."""
        installed = self.is_installed()
        blocking = self.get_blocking_status() if installed else None

        total_24h = 0
        blocked_24h = 0
        clients_24h = 0
        domains_on_lists = 0

        cutoff = int(datetime.now(timezone.utc).timestamp()) - 86400
        status_csv = ",".join(str(s) for s in BLOCKED_QUERY_STATUSES)

        ftl_conn = self._open_readonly_db(self.ftl_db_path)
        if ftl_conn is not None:
            try:
                row = ftl_conn.execute(
                    f"""
                    SELECT
                        COUNT(*) AS total,
                        SUM(CASE WHEN status IN ({status_csv}) THEN 1 ELSE 0 END) AS blocked,
                        COUNT(DISTINCT client) AS clients
                    FROM queries
                    WHERE timestamp >= ?
                    """,
                    (cutoff,),
                ).fetchone()
                if row:
                    total_24h = int(row["total"] or 0)
                    blocked_24h = int(row["blocked"] or 0)
                    clients_24h = int(row["clients"] or 0)
            except sqlite3.Error:
                pass
            finally:
                ftl_conn.close()

        grav_conn = self._open_readonly_db(self.gravity_db_path)
        if grav_conn is not None:
            try:
                row = grav_conn.execute("SELECT COUNT(DISTINCT domain) AS total FROM gravity").fetchone()
                if row:
                    domains_on_lists = int(row["total"] or 0)
            except sqlite3.Error:
                pass
            finally:
                grav_conn.close()

        pct = round((blocked_24h / total_24h) * 100.0, 1) if total_24h > 0 else 0.0
        return PiholeSummary(
            installed=installed,
            blocking_enabled=blocking,
            total_queries_24h=total_24h,
            blocked_queries_24h=blocked_24h,
            percent_blocked_24h=pct,
            domains_on_blocklists=domains_on_lists,
            active_clients_24h=clients_24h,
        )

    def _load_client_name_map(self, ftl_conn: sqlite3.Connection) -> dict[str, str]:
        """Map client IP addresses to friendly device hostnames via Pi-hole FTL & /etc/hosts."""
        names: dict[str, str] = {}

        # Fallback 1: local /etc/hosts mappings
        hosts_file = Path("/etc/hosts")
        if hosts_file.is_file():
            try:
                for line in hosts_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                    cleaned = line.split("#", 1)[0].strip()
                    parts = cleaned.split()
                    if len(parts) >= 2 and parts[0] not in {"127.0.0.1", "::1", "127.0.1.1"}:
                        names.setdefault(parts[0], parts[1])
            except OSError:
                pass

        # Primary: Pi-hole FTL's discovered network hostnames (if table exists in this DB)
        try:
            rows = ftl_conn.execute(
                "SELECT ip, name FROM network_addresses WHERE name IS NOT NULL AND TRIM(name) != ''"
            ).fetchall()
            for r in rows:
                ip_val = str(r["ip"]).strip()
                host_val = str(r["name"]).strip()
                if ip_val and host_val:
                    names[ip_val] = host_val
        except sqlite3.Error:
            pass

        return names

    def get_recent_blocked_sites(self, limit: int = 20) -> list[dict[str, Any]]:
        """Return the N most recently blocked domains directly from Pi-hole's query DB."""
        ftl_conn = self._open_readonly_db(self.ftl_db_path)
        if ftl_conn is None:
            return []

        status_csv = ",".join(str(s) for s in BLOCKED_QUERY_STATUSES)
        try:
            name_map = self._load_client_name_map(ftl_conn)
            rows = ftl_conn.execute(
                f"""
                SELECT timestamp, domain, client, status
                FROM queries
                WHERE status IN ({status_csv})
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [
                {
                    "timestamp_utc": datetime.fromtimestamp(int(r["timestamp"]), tz=timezone.utc)
                    .isoformat(timespec="seconds"),
                    "domain": str(r["domain"]),
                    "client": str(r["client"]),
                    "client_display": name_map.get(str(r["client"]), str(r["client"])),
                    "status_code": int(r["status"]),
                }
                for r in rows
            ]
        except sqlite3.Error:
            return []
        finally:
            ftl_conn.close()

    def get_recent_allowed_sites(self, limit: int = 20) -> list[dict[str, Any]]:
        """Return the N most recently allowed (forwarded/cached) domains from Pi-hole's query DB."""
        ftl_conn = self._open_readonly_db(self.ftl_db_path)
        if ftl_conn is None:
            return []

        status_csv = ",".join(str(s) for s in BLOCKED_QUERY_STATUSES)
        try:
            name_map = self._load_client_name_map(ftl_conn)
            rows = ftl_conn.execute(
                f"""
                SELECT timestamp, domain, client, status
                FROM queries
                WHERE status > 0 AND status NOT IN ({status_csv})
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [
                {
                    "timestamp_utc": datetime.fromtimestamp(int(r["timestamp"]), tz=timezone.utc)
                    .isoformat(timespec="seconds"),
                    "domain": str(r["domain"]),
                    "client": str(r["client"]),
                    "client_display": name_map.get(str(r["client"]), str(r["client"])),
                    "status_code": int(r["status"]),
                }
                for r in rows
            ]
        except sqlite3.Error:
            return []
        finally:
            ftl_conn.close()

    def get_recent_clients(self, limit: int = 12) -> list[dict[str, Any]]:
        """Return recently active clients over the last 24h with friendly device names when known."""
        ftl_conn = self._open_readonly_db(self.ftl_db_path)
        if ftl_conn is None:
            return []

        cutoff = int(datetime.now(timezone.utc).timestamp()) - 86400
        try:
            name_map = self._load_client_name_map(ftl_conn)
            rows = ftl_conn.execute(
                """
                SELECT client, COUNT(*) AS query_count, MAX(timestamp) AS last_seen
                FROM queries
                WHERE timestamp >= ?
                GROUP BY client
                ORDER BY last_seen DESC
                LIMIT ?
                """,
                (cutoff, limit),
            ).fetchall()
            return [
                {
                    "ip": str(r["client"]),
                    "name": name_map.get(str(r["client"])),
                    "display": name_map.get(str(r["client"]), str(r["client"])),
                    "queries": int(r["query_count"] or 0),
                    "last_seen_utc": datetime.fromtimestamp(int(r["last_seen"]), tz=timezone.utc)
                    .isoformat(timespec="seconds"),
                }
                for r in rows
            ]
        except sqlite3.Error:
            return []
        finally:
            ftl_conn.close()

    def get_hourly_history(self, hours: int = 24) -> list[dict[str, Any]]:
        """Return hourly total vs. blocked query counts for Chart.js time-series graphs."""
        ftl_conn = self._open_readonly_db(self.ftl_db_path)
        if ftl_conn is None:
            return []

        cutoff = int(datetime.now(timezone.utc).timestamp()) - (hours * 3600)
        status_csv = ",".join(str(s) for s in BLOCKED_QUERY_STATUSES)
        try:
            rows = ftl_conn.execute(
                f"""
                SELECT
                    (CAST(timestamp AS INTEGER) / 3600) * 3600 AS bucket_ts,
                    COUNT(*) AS total,
                    SUM(CASE WHEN status IN ({status_csv}) THEN 1 ELSE 0 END) AS blocked
                FROM queries
                WHERE timestamp >= ?
                GROUP BY bucket_ts
                ORDER BY bucket_ts ASC
                """,
                (cutoff,),
            ).fetchall()
            return [
                {
                    "label": datetime.fromtimestamp(int(r["bucket_ts"]), tz=timezone.utc).strftime("%H:00"),
                    "total": int(r["total"] or 0),
                    "blocked": int(r["blocked"] or 0),
                }
                for r in rows
            ]
        except sqlite3.Error:
            return []
        finally:
            ftl_conn.close()

    def get_managed_lists(self) -> dict[str, list[dict[str, Any]]]:
        """Read subscribed blocklists, allowlist, and denylist directly from gravity.db."""
        result: dict[str, list[dict[str, Any]]] = {
            "blocklists": [],
            "allowlist": [],
            "denylist": [],
        }
        grav_conn = self._open_readonly_db(self.gravity_db_path)
        if grav_conn is None:
            return result

        try:
            adlists = grav_conn.execute(
                "SELECT id, address, enabled, comment FROM adlist ORDER BY id DESC"
            ).fetchall()
            result["blocklists"] = [dict(row) for row in adlists]

            # Pi-hole gravity.db domainlist types: 0 = exact allow, 1 = exact deny.
            domains = grav_conn.execute(
                "SELECT id, type, domain, enabled, comment FROM domainlist WHERE type IN (0, 1) ORDER BY id DESC"
            ).fetchall()
            for row in domains:
                item = dict(row)
                if item["type"] == 0:
                    result["allowlist"].append(item)
                elif item["type"] == 1:
                    result["denylist"].append(item)
        except sqlite3.Error:
            pass
        finally:
            grav_conn.close()

        return result

    def check_updates(self) -> dict[str, dict[str, str | bool]]:
        """Check whether newer Pi-hole Core/Web/FTL versions are available (non-destructive)."""
        if not shutil.which("pihole"):
            return {}
        try:
            proc = subprocess.run(
                ["pihole", "-v"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            return parse_pihole_versions(proc.stdout)
        except (OSError, subprocess.SubprocessError):
            return {}
