"""Read-only Android storage, block-device and mounted-filesystem inspector."""
from __future__ import annotations

import re
import subprocess
from typing import Callable


class StorageInspectorError(RuntimeError):
    pass


class AndroidStorageInspector:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    CHECKS = (
        ("Volné místo a velikosti", ["shell", "df", "-k"]),
        ("Kernel partition table", ["shell", "cat", "/proc/partitions"]),
        ("Připojené souborové systémy", ["shell", "mount"]),
        ("Android disk services", ["shell", "sm", "list-disks"]),
        ("Android storage volumes", ["shell", "sm", "list-volumes", "all"]),
        ("Partition by-name links", ["shell", "ls", "-la", "/dev/block/by-name"]),
    )

    def __init__(self, adb_path: str | None, runner: Callable | None = None) -> None:
        self.adb_path = adb_path
        self._runner = runner or subprocess.run

    def collect(self, serial: str) -> dict[str, str]:
        if not self.adb_path:
            raise StorageInspectorError("ADB nebylo nalezeno.")
        if not self.SERIAL_RE.fullmatch(serial or ""):
            raise StorageInspectorError("Neplatné sériové číslo zařízení.")
        report: dict[str, str] = {}
        for label, suffix in self.CHECKS:
            try:
                proc = self._runner(
                    [self.adb_path, "-s", serial, *suffix], capture_output=True,
                    text=True, errors="replace", timeout=25,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except subprocess.TimeoutExpired:
                report[label] = "Kontrola překročila časový limit (25 s)."
                continue
            except OSError as exc:
                raise StorageInspectorError(f"ADB nelze spustit: {exc}") from exc
            output = "\n".join(part for part in (proc.stdout or "", proc.stderr or "") if part).strip()
            if proc.returncode != 0:
                report[label] = output or f"Nedostupné (kód {proc.returncode})."
            elif output:
                report[label] = output[:18000]
            else:
                report[label] = "Zařízení nevrátilo žádná data."
        report["Poznámka"] = (
            "Tato kontrola pouze čte stav úložiště. Přístup k /dev/block/by-name může být omezený; "
            "neúplný seznam neznamená, že oddíly neexistují. Neprovádí mount, format, wipe ani zápis do oddílů."
        )
        return report
