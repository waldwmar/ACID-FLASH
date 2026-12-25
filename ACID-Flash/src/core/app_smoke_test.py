"""Run a bounded Android app launch smoke test and collect new crash/ANR logs.

The tester does not clear logcat buffers, erase app data, or alter package
permissions. It launches the already-installed app once, observes fresh logs,
and reports evidence rather than claiming complete QA coverage.
"""
from __future__ import annotations

import re
import subprocess
import time
from collections import Counter
from dataclasses import dataclass
from typing import Callable


_SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
_PACKAGE_RE = re.compile(r"^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$")
_CRASH_MARKERS = (
    "FATAL EXCEPTION", "Fatal signal", "ANR in ", "Application Not Responding",
    "am_crash", "am_anr",
)


class AppSmokeTestError(RuntimeError):
    pass


@dataclass(frozen=True)
class AppSmokeTestReport:
    serial: str
    package: str
    duration_seconds: int
    launch_output: str
    result: str
    crash_lines: tuple[str, ...]
    new_log_lines: int

    @property
    def passed(self) -> bool:
        return self.result == "PASS"

    def to_text(self) -> str:
        labels = {
            "PASS": "SPUŠTĚNÍ BEZ ZACHYCENÉHO PÁDU / ANR",
            "CRASH": "ZACHYCEN PÁD APLIKACE",
            "ANR": "ZACHYCENO ANR",
        }
        lines = [
            f"APK SMOKE TEST: {labels.get(self.result, self.result)}",
            f"Zařízení: {self.serial}",
            f"Package: {self.package}",
            f"Doba pozorování: {self.duration_seconds} s",
            f"Nové řádky logcat: {self.new_log_lines}",
            f"Výstup spuštění: {self.launch_output or 'bez výstupu'}",
        ]
        if self.crash_lines:
            lines.append("\nZACHYCENÉ UDÁLOSTI:")
            lines.extend(f"- {line[:500]}" for line in self.crash_lines[:30])
        lines.append("\nPASS znamená pouze to, že se během sledovaného intervalu v nových logách nenašel známý marker pádu/ANR. Není to úplný test funkčnosti aplikace.")
        return "\n".join(lines)


class AndroidAppSmokeTester:
    def __init__(self, adb_path: str, runner: Callable | None = None,
                 sleeper: Callable[[float], None] | None = None,
                 clock: Callable[[], float] | None = None) -> None:
        self.adb_path = adb_path
        self._runner = runner or subprocess.run
        self._sleep = sleeper or time.sleep
        self._clock = clock or time.time

    @staticmethod
    def _validate(serial: str, package: str) -> tuple[str, str]:
        serial = str(serial or "").strip()
        package = str(package or "").strip()
        if not _SERIAL_RE.fullmatch(serial):
            raise AppSmokeTestError("Neplatné sériové číslo ADB zařízení.")
        if not _PACKAGE_RE.fullmatch(package):
            raise AppSmokeTestError("Neplatný Android package ID.")
        return serial, package

    def _run(self, args: list[str], timeout: int = 60):
        try:
            return self._runner(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired as exc:
            raise AppSmokeTestError(f"ADB příkaz překročil časový limit ({timeout} s).") from exc
        except OSError as exc:
            raise AppSmokeTestError(f"ADB nelze spustit: {exc}") from exc

    @staticmethod
    def _details(result) -> str:
        return "\n".join(x.strip() for x in (result.stdout or "", result.stderr or "") if x.strip())

    def _device_ready(self, serial: str) -> None:
        result = self._run([self.adb_path, "-s", serial, "get-state"], 20)
        if result.returncode != 0 or (result.stdout or "").strip() != "device":
            raise AppSmokeTestError(self._details(result) or "Zařízení není autorizované a online v ADB.")

    def run(self, serial: str, package: str, duration_seconds: int = 15) -> AppSmokeTestReport:
        serial, package = self._validate(serial, package)
        if isinstance(duration_seconds, bool) or not isinstance(duration_seconds, int) or not 5 <= duration_seconds <= 60:
            raise AppSmokeTestError("Doba testu musí být 5 až 60 sekund.")
        self._device_ready(serial)
        installed = self._run([self.adb_path, "-s", serial, "shell", "pm", "path", package], 25)
        if installed.returncode != 0 or "package:" not in (installed.stdout or ""):
            raise AppSmokeTestError(self._details(installed) or f"Balíček {package} není v zařízení nainstalovaný.")
        before = self._run([self.adb_path, "-s", serial, "logcat", "-d", "-t", "2000"], 40)
        if before.returncode != 0:
            raise AppSmokeTestError(self._details(before) or "Před spuštěním se nepodařilo přečíst logcat.")
        started = self._clock()
        launch = self._run([
            self.adb_path, "-s", serial, "shell", "monkey", "-p", package,
            "-c", "android.intent.category.LAUNCHER", "1",
        ], 45)
        launch_output = self._details(launch)
        if launch.returncode != 0 or "No activities found to run" in launch_output:
            raise AppSmokeTestError(launch_output or "Android nedokázal spustit launcher aktivitu aplikace.")
        self._sleep(duration_seconds)
        after = self._run([self.adb_path, "-s", serial, "logcat", "-d", "-t", "3000"], 50)
        if after.returncode != 0:
            raise AppSmokeTestError(self._details(after) or "Po spuštění se nepodařilo přečíst logcat.")
        before_lines = (before.stdout or "").splitlines()
        after_lines = (after.stdout or "").splitlines()
        delta = Counter(after_lines) - Counter(before_lines)
        new_lines = list(delta.elements())
        # If the ring buffer rotated and most of its prior content disappeared,
        # inspect the tail returned after launch instead of losing all evidence.
        if len(new_lines) < 3 and len(after_lines) > len(before_lines):
            new_lines = after_lines[-min(300, len(after_lines)):]
        # Do not pretend to use timestamps unless logcat supplies parseable epochs.
        crash_lines = tuple(
            line for line in new_lines
            if any(marker.casefold() in line.casefold() for marker in _CRASH_MARKERS)
            and (package.casefold() in line.casefold() or "FATAL EXCEPTION" in line or "ANR in " in line)
        )
        has_anr = any("ANR in " in line or "Application Not Responding" in line or "am_anr" in line for line in crash_lines)
        has_crash = any("FATAL EXCEPTION" in line or "Fatal signal" in line or "am_crash" in line for line in crash_lines)
        result = "ANR" if has_anr else "CRASH" if has_crash else "PASS"
        return AppSmokeTestReport(
            serial=serial, package=package, duration_seconds=duration_seconds,
            launch_output=launch_output, result=result,
            crash_lines=crash_lines, new_log_lines=len(new_lines),
        )
