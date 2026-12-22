"""Explicitly-confirmed, serial-scoped Android reboot controls."""
from __future__ import annotations

import re
import subprocess
from typing import Callable


class DeviceControlError(RuntimeError):
    pass


class DeviceControlManager:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    TARGETS = {
        "System": [],
        "Recovery": ["recovery"],
        "Bootloader": ["bootloader"],
        "FastbootD": ["fastboot"],
    }

    def __init__(self, adb_path: str | None, runner: Callable | None = None) -> None:
        self.adb_path = adb_path
        self._runner = runner or subprocess.run

    def reboot(self, serial: str, target: str) -> str:
        if not self.adb_path:
            raise DeviceControlError("ADB nebylo nalezeno.")
        if not self.SERIAL_RE.fullmatch(serial or ""):
            raise DeviceControlError("Neplatné sériové číslo zařízení.")
        if target not in self.TARGETS:
            raise DeviceControlError("Nepovolený cílový režim restartu.")
        command = [self.adb_path, "-s", serial, "reboot", *self.TARGETS[target]]
        try:
            result = self._runner(
                command, capture_output=True, text=True, errors="replace", timeout=20,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise DeviceControlError("Příkaz restartu překročil časový limit.") from exc
        except OSError as exc:
            raise DeviceControlError(f"ADB nelze spustit: {exc}") from exc
        output = "\n".join(part for part in (result.stdout or "", result.stderr or "") if part).strip()
        if result.returncode != 0:
            raise DeviceControlError(output or f"ADB skončilo s kódem {result.returncode}.")
        return output or f"Příkaz restartu do režimu {target} byl odeslán zařízení {serial}."
