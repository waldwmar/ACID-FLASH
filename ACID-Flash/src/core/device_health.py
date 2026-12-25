"""Read-only Android hardware, battery, memory, storage and network snapshots."""
from __future__ import annotations

import re
import subprocess
from typing import Callable


class DeviceHealthError(RuntimeError):
    pass


class DeviceHealthMonitor:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    CHECKS = (
        ("Baterie", ["shell", "dumpsys", "battery"]),
        ("Teploty", ["shell", "dumpsys", "thermalservice"]),
        ("RAM", ["shell", "cat", "/proc/meminfo"]),
        ("Úložiště", ["shell", "df", "-h", "/data", "/storage/emulated/0"]),
        ("Síťové trasy", ["shell", "ip", "route"]),
        ("Síťová rozhraní", ["shell", "ip", "addr"]),
        ("Wi-Fi", ["shell", "dumpsys", "wifi"]),
    )

    def __init__(self, adb_path: str | None, runner: Callable | None = None) -> None:
        self.adb_path = adb_path
        self._runner = runner or subprocess.run

    def collect(self, serial: str) -> dict[str, str]:
        if not self.adb_path:
            raise DeviceHealthError("ADB nebylo nalezeno.")
        if not self.SERIAL_RE.fullmatch(serial or ""):
            raise DeviceHealthError("Neplatné sériové číslo zařízení.")
        result: dict[str, str] = {}
        for label, suffix in self.CHECKS:
            try:
                proc = self._runner(
                    [self.adb_path, "-s", serial, *suffix], capture_output=True, text=True,
                    errors="replace", timeout=25,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except subprocess.TimeoutExpired:
                result[label] = "Kontrola překročila časový limit."
                continue
            except OSError as exc:
                raise DeviceHealthError(f"ADB nelze spustit: {exc}") from exc
            output = "\n".join(part for part in (proc.stdout or "", proc.stderr or "") if part).strip()
            if proc.returncode != 0:
                result[label] = output or f"Nedostupné (kód {proc.returncode})."
            else:
                result[label] = output[:16000] or "Zařízení nevrátilo žádná data."
        return result
