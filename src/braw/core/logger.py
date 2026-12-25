# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    logger.py                                      ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 20:14:05 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/25 19:18:37 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Rotating file logging with automatic secret redaction and notification sync."""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable
from logging.handlers import RotatingFileHandler
from pathlib import Path

from braw.core.storage import BrawStore

MAX_LOG_BYTES = 5 * 1024 * 1024  # 5 MB per log file (SD-card friendly)
BACKUP_COUNT = 3
REDACTED = "[REDACTED]"

# Patterns that commonly leak credentials in command output or HTTP headers.
SECRET_PATTERNS = (
    re.compile(r"(?i)(\b(?:password|passwd|secret|token|api[_-]?key|psk)\s*[:=]\s*)([^\s'\",;]+)"),
    re.compile(r"(?i)(Authorization\s*:\s*Bearer\s+)([^\s]+)"),
    re.compile(r"(\$6\$[^\s'\":]+)"),
)


def redact_secrets(text: str, extra_secrets: Iterable[str] = ()) -> str:
    """Replace sensitive credentials or hashes inside text with [REDACTED]."""
    cleaned = text
    for secret in extra_secrets:
        if secret:
            cleaned = cleaned.replace(secret, REDACTED)

    for pattern in SECRET_PATTERNS:
        if pattern.groups == 2:
            cleaned = pattern.sub(rf"\1{REDACTED}", cleaned)
        else:
            cleaned = pattern.sub(REDACTED, cleaned)

    return cleaned


class SecretRedactingFilter(logging.Filter):
    """Logging filter that scrubs secrets before any handler writes to disk."""

    def __init__(self, extra_secrets: Iterable[str] = ()) -> None:
        super().__init__()
        self._extra_secrets = tuple(s for s in extra_secrets if s)

    def filter(self, record: logging.LogRecord) -> bool:
        rendered = record.getMessage()
        record.msg = redact_secrets(rendered, self._extra_secrets)
        record.args = ()
        return True


def create_rotating_logger(
    name: str,
    log_file: Path,
    *,
    level: int = logging.INFO,
    max_bytes: int = MAX_LOG_BYTES,
    backup_count: int = BACKUP_COUNT,
    extra_secrets: Iterable[str] = (),
) -> logging.Logger:
    """Create a dedicated rotating file logger with automatic secret scrubbing."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False

    # Close any prior handlers on the same logger name to prevent duplicate lines.
    close_logger(logger)

    handler = RotatingFileHandler(
        log_file,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )
    handler.addFilter(SecretRedactingFilter(extra_secrets=extra_secrets))
    logger.addHandler(handler)
    return logger


def close_logger(logger: logging.Logger) -> None:
    """Flush and close all handlers attached to a logger."""
    for handler in list(logger.handlers):
        handler.flush()
        handler.close()
        logger.removeHandler(handler)


def log_and_notify(
    store: BrawStore,
    logger: logging.Logger,
    *,
    level: str,
    component: str,
    message: str,
    operation: str = "",
    likely_cause: str = "",
    next_step: str = "",
    details: str = "",
    extra_secrets: Iterable[str] = (),
) -> int:
    """Write a redacted message to both the rotating log file and SQLite notifications."""
    safe_message = redact_secrets(message, extra_secrets)
    safe_cause = redact_secrets(likely_cause, extra_secrets)
    safe_next = redact_secrets(next_step, extra_secrets)
    safe_details = redact_secrets(details, extra_secrets).strip()
    if len(safe_details) > 12000:
        safe_details = "... [earlier output truncated] ...\n" + safe_details[-11950:]

    normalized = level.strip().upper()
    py_level = getattr(logging, normalized, logging.INFO)
    logger.log(py_level, "[%s] %s", component, safe_message)

    return store.add_event(
        level=normalized,
        component=component,
        operation=operation,
        message=safe_message,
        likely_cause=safe_cause,
        next_step=safe_next,
        details=safe_details,
    )
