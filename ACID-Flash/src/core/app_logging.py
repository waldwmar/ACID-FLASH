"""Per-user rotating log configuration for ACID FLASH."""
from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path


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
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        ))
        logger.addHandler(handler)
    return logger, path
