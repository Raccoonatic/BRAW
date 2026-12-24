# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    terminal.py                                    ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 23:09:50 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/24 21:20:48 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""3-layer-secured localhost SSH session manager for BRAW's web terminal."""

from __future__ import annotations

import queue
import secrets
import socket
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import paramiko

DEFAULT_IDLE_TIMEOUT_SECONDS = 600  # 10 minutes
UNCLAIMED_TICKET_TTL_SECONDS = 30
DISALLOWED_SSH_USERS = {"root", "braw"}


class TerminalAuthError(RuntimeError):
    """Raised when Layer 2 Linux credentials are rejected or disallowed."""


class TerminalUnavailableError(RuntimeError):
    """Raised when the local SSH daemon (127.0.0.1:22) cannot be reached."""


class TerminalSession(Protocol):
    """Minimal interactive PTY interface shared by live SSH and dry-run sessions."""

    def read(self, size: int = 4096) -> bytes: ...
    def write(self, data: str) -> None: ...
    def resize(self, cols: int, rows: int) -> None: ...
    def is_closed(self) -> bool: ...
    def close(self) -> None: ...


class SshTerminalSession:
    """Real localhost SSH PTY session connecting strictly to 127.0.0.1:22."""

    def __init__(
        self,
        username: str,
        password: str,
        *,
        cols: int = 80,
        rows: int = 24,
        port: int = 22,
    ) -> None:
        self._client = paramiko.SSHClient()
        # Localhost only (127.0.0.1); host key is generated fresh on Pi first boot.
        self._client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            self._client.connect(
                hostname="127.0.0.1",
                port=port,
                username=username,
                password=password,
                timeout=8.0,
                look_for_keys=False,
                allow_agent=False,
            )
            self._channel = self._client.invoke_shell(
                term="xterm-256color",
                width=max(20, cols),
                height=max(5, rows),
            )
            self._channel.settimeout(0.25)
        except paramiko.AuthenticationException as exc:
            self._client.close()
            raise TerminalAuthError("Invalid Linux username or password.") from exc
        except (OSError, paramiko.SSHException) as exc:
            self._client.close()
            raise TerminalUnavailableError(
                "Could not connect to the local SSH service on 127.0.0.1:22."
            ) from exc

    def read(self, size: int = 4096) -> bytes:
        try:
            return self._channel.recv(size)
        except socket.timeout:
            return b""
        except OSError:
            return b""

    def write(self, data: str) -> None:
        if not self.is_closed():
            self._channel.send(data.encode("utf-8", errors="ignore"))

    def resize(self, cols: int, rows: int) -> None:
        if not self.is_closed():
            try:
                self._channel.resize_pty(width=max(20, cols), height=max(5, rows))
            except paramiko.SSHException:
                pass

    def is_closed(self) -> bool:
        return self._channel.closed or self._channel.exit_status_ready()

    def close(self) -> None:
        try:
            self._channel.close()
        except Exception:
            pass
        try:
            self._client.close()
        except Exception:
            pass


class DryRunTerminalSession:
    """Safe in-memory sandbox shell used in development dry-run mode and tests."""

    def __init__(self, username: str) -> None:
        self._username = username
        self._out: queue.Queue[bytes] = queue.Queue()
        self._buffer = ""
        self._closed = False
        self._prompt = f"\x1b[36m{username}@braw-sandbox\x1b[0m \x1b[32m~\x1b[0m $ "
        self._out.put(
            (
                "\x1b[32m[BRAW DRY-RUN SANDBOX TERMINAL]\x1b[0m\r\n"
                "Simulated Oh My Zsh session (real Pi connects via localhost SSH).\r\n"
                "Try: help, whoami, pwd, or exit\r\n"
                + self._prompt
            ).encode("utf-8")
        )

    def read(self, size: int = 4096) -> bytes:
        try:
            return self._out.get(timeout=0.2)
        except queue.Empty:
            return b""

    def write(self, data: str) -> None:
        if self._closed:
            return
        for ch in data:
            if ch in {"\r", "\n"}:
                cmd = self._buffer.strip()
                self._buffer = ""
                self._out.put(b"\r\n")
                self._handle_command(cmd)
            elif ch in {"\x7f", "\b"}:
                if self._buffer:
                    self._buffer = self._buffer[:-1]
                    self._out.put(b"\b \b")
            else:
                self._buffer += ch
                self._out.put(ch.encode("utf-8", errors="ignore"))

    def _handle_command(self, cmd: str) -> None:
        if cmd == "exit":
            self._out.put(b"logout\r\n")
            self._closed = True
            return
        if cmd == "whoami":
            self._out.put(f"{self._username}\r\n".encode("utf-8"))
        elif cmd == "pwd":
            self._out.put(f"/home/{self._username}\r\n".encode("utf-8"))
        elif cmd == "help":
            self._out.put(b"Sandbox commands: help, whoami, pwd, exit\r\n")
        elif cmd:
            self._out.put(f"[sandbox] command simulated: {cmd}\r\n".encode("utf-8"))
        self._out.put(self._prompt.encode("utf-8"))

    def resize(self, cols: int, rows: int) -> None:
        return

    def is_closed(self) -> bool:
        return self._closed

    def close(self) -> None:
        self._closed = True


@dataclass
class ManagedTerminal:
    """Tracks one active or pending terminal session and its idle clock."""

    ticket: str
    owner_user: str
    linux_user: str
    session: TerminalSession
    created_at: float
    last_activity: float
    idle_timeout: int
    claimed: bool = False


class TerminalSessionManager:
    """Coordinates Layer 2 terminal unlocks, single-use tickets, and idle cleanup."""

    def __init__(
        self,
        *,
        dry_run: bool = False,
        idle_timeout: int = DEFAULT_IDLE_TIMEOUT_SECONDS,
        dry_run_verifier: Callable[[str], bool] | None = None,
    ) -> None:
        self.dry_run = dry_run
        self.idle_timeout = idle_timeout
        self._dry_run_verifier = dry_run_verifier
        self._lock = threading.Lock()
        self._sessions: dict[str, ManagedTerminal] = {}

    def open_session(
        self,
        linux_user: str,
        password: str,
        *,
        owner_user: str,
        cols: int = 80,
        rows: int = 24,
    ) -> str:
        """Authenticate Layer 2 credentials and return a single-use WebSocket ticket."""
        cleaned_user = linux_user.strip()
        if not cleaned_user or not password:
            raise TerminalAuthError("Both Linux username and password are required.")
        if cleaned_user.lower() in DISALLOWED_SSH_USERS:
            raise TerminalAuthError(
                f"Direct login as '{cleaned_user}' is disabled. Sign in with your regular user and use sudo."
            )

        self.prune_expired()

        if self.dry_run:
            if self._dry_run_verifier is not None and not self._dry_run_verifier(password):
                raise TerminalAuthError("Invalid password for sandbox terminal.")
            term_session: TerminalSession = DryRunTerminalSession(cleaned_user)
        else:
            term_session = SshTerminalSession(cleaned_user, password, cols=cols, rows=rows)

        ticket = secrets.token_urlsafe(24)
        now = time.monotonic()
        managed = ManagedTerminal(
            ticket=ticket,
            owner_user=owner_user,
            linux_user=cleaned_user,
            session=term_session,
            created_at=now,
            last_activity=now,
            idle_timeout=self.idle_timeout,
        )

        with self._lock:
            # Close any previous session held by this user so stray shells don't pile up.
            for existing_ticket, existing in list(self._sessions.items()):
                if existing.owner_user == owner_user:
                    existing.session.close()
                    del self._sessions[existing_ticket]
            self._sessions[ticket] = managed

        return ticket

    def claim_ticket(self, ticket: str, *, owner_user: str) -> ManagedTerminal | None:
        """Atomically claim a single-use ticket for the matching logged-in browser user."""
        self.prune_expired()
        with self._lock:
            managed = self._sessions.get(ticket)
            if managed is None or managed.claimed or managed.owner_user != owner_user:
                return None
            managed.claimed = True
            managed.last_activity = time.monotonic()
            return managed

    def touch(self, ticket: str) -> None:
        """Reset the idle countdown clock whenever the user types."""
        with self._lock:
            managed = self._sessions.get(ticket)
            if managed is not None:
                managed.last_activity = time.monotonic()

    def is_idle_expired(self, managed: ManagedTerminal, *, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else now
        return (current - managed.last_activity) >= managed.idle_timeout

    def close_ticket(self, ticket: str) -> None:
        with self._lock:
            managed = self._sessions.pop(ticket, None)
        if managed is not None:
            managed.session.close()

    def close_user_sessions(self, owner_user: str) -> int:
        to_close: list[ManagedTerminal] = []
        with self._lock:
            for ticket, managed in list(self._sessions.items()):
                if managed.owner_user == owner_user:
                    to_close.append(self._sessions.pop(ticket))
        for managed in to_close:
            managed.session.close()
        return len(to_close)

    def prune_expired(self, *, now: float | None = None) -> int:
        """Close unclaimed tickets past 30s and active sessions idle past timeout."""
        current = time.monotonic() if now is None else now
        expired: list[ManagedTerminal] = []

        with self._lock:
            for ticket, managed in list(self._sessions.items()):
                unclaimed_stale = (not managed.claimed) and (
                    current - managed.created_at >= UNCLAIMED_TICKET_TTL_SECONDS
                )
                idle_stale = (current - managed.last_activity) >= managed.idle_timeout
                if unclaimed_stale or idle_stale or managed.session.is_closed():
                    expired.append(self._sessions.pop(ticket))

        for managed in expired:
            managed.session.close()
        return len(expired)
