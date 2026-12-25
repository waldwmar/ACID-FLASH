"""Per-user rotating log configuration for ACID FLASH."""
from __future__ import annotations

import logging
import os
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path


class SecretRedactionFilter(logging.Filter):
    """Redact common bearer/OAuth credential patterns before they reach disk."""
    PATTERNS = (
        re.compile(r"(?i)(authorization\s*[:=]\s*bearer\s+)[A-Za-z0-9._~+/-]+=*"),
        re.compile(r"(?i)((?:access_token|refresh_token|client_secret|api_key|token)\s*[=:]\s*)[^\s,;]+"),
        re.compile(r"(?i)(-----BEGIN [A-Z ]*PRIVATE KEY-----).*?(-----END [A-Z ]*PRIVATE KEY-----)", re.DOTALL),
    )

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
            for pattern in self.PATTERNS:
                message = pattern.sub(lambda match: (match.group(1) if match.lastindex else "") + "[REDACTED]" +
                                      (match.group(2) if match.lastindex and match.lastindex >= 2 else ""), message)
            record.msg = message
            record.args = ()
        except Exception:
            record.msg = "[LOG MESSAGE REDACTED: formatting error]"
            record.args = ()
        return True


def log_directory() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    root = Path(base) if base else Path.home() / ".local" / "share"
    return root / "ACIDFlash" / "logs"


def configure_logging() -> tuple[logging.Logger, Path]:
    directory = log_directory()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "acid-flash.log"
    logger = logging.getLogger("acid_flash")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    # Avoid duplicate handlers when the app is initialized repeatedly in tests.
    if not any(getattr(handler, "baseFilename", None) == str(path.resolve()) for handler in logger.handlers):
        handler = RotatingFileHandler(
            path, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
        )
        handler.addFilter(SecretRedactionFilter())
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        ))
        logger.addHandler(handler)
    return logger, path
