"""ACID FLASH desktop entry point."""
from __future__ import annotations

import logging

from src.core.app_logging import configure_logging
from src.ui.app import run


def main() -> int:
    logger, log_path = configure_logging()
    logger.info("Starting ACID FLASH")
    try:
        run()
    except Exception:
        logger.exception("Fatal application error")
        try:
            import tkinter.messagebox as messagebox
            messagebox.showerror(
                "ACID FLASH",
                f"Aplikaci se nepodařilo spustit. Podrobnosti jsou v logu:\n{log_path}",
            )
        except Exception:
            pass
        return 1
    logger.info("ACID FLASH closed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
