"""Read-only Batterystats capture, conservative parsing and safe export."""
from __future__ import annotations

import re
import subprocess
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable


class BatteryStatsError(RuntimeError):
    """Batterystats could not be collected or exported safely."""


@dataclass(frozen=True)
class BatteryStatsReport:
    serial: str
    mode: str
    package: str | None
    captured_at: str
    raw_output: str
    line_count: int
    record_counts: tuple[tuple[str, int], ...]

    def render_text(self) -> str:
        lines = [
            "ACID FLASH | ANDROID BATTERYSTATS",
            "=" * 68,
            f"Zařízení: {self.serial}",
            f"Režim: {self.mode}",
            f"Balíček: {self.package or 'všechny aplikace / celý systém'}",
            f"Čas zachycení UTC: {self.captured_at}",
            f"Počet řádků: {self.line_count}",
            "",
            "ROZPOZNANÉ TYPY CHECKIN ZÁZNAMŮ:",
        ]
        if self.record_counts:
            lines.extend(f"{kind}: {count}" for kind, count in self.record_counts)
        else:
            lines.append("Formát neobsahuje rozpoznatelné checkin záznamy; původní výstup je zachován.")
        lines.extend([
            "",
            "PŮVODNÍ VÝSTUP:",
            self.raw_output,
            "",
            "Upozornění: jde o orientační statistiky a odhady, nikoli přesné měření fyzického odběru v mAh.",
            "ACID FLASH historii baterie pouze přečetl; její stav nezměnilo. Příkaz --reset nebyl spuštěn ani nabídnut.",
            "Výstup může obsahovat názvy aplikací a další diagnostické údaje; před sdílením jej zkontroluj.",
        ])
        return "\n".join(lines)


class BatteryStatsManager:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    PACKAGE_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+\Z")
    CHECKIN_RECORD_TYPES = frozenset({
        "i", "l", "h", "p", "uid", "uidtop", "wakelock", "job", "sync", "proc",
        "pkg", "wifi", "mobile", "screen", "bt", "gnss", "sensor", "alarm", "fg",
    })

    def __init__(self, adb_path: str | None, runner: Callable | None = None) -> None:
        self.adb_path = str(adb_path) if adb_path else None
        self._runner = runner or subprocess.run

    @classmethod
    def validate_serial(cls, serial: str) -> str:
        value = (serial or "").strip()
        if not cls.SERIAL_RE.fullmatch(value):
            raise BatteryStatsError("Identifikátor ADB zařízení obsahuje nepovolené znaky.")
        return value

    @classmethod
    def validate_package(cls, package: str) -> str:
        value = (package or "").strip()
        if not cls.PACKAGE_RE.fullmatch(value):
            raise BatteryStatsError("Zadej platný název balíčku Android, například com.example.app.")
        return value

    def capture(self, serial: str, mode: str = "checkin", package: str | None = None) -> BatteryStatsReport:
        device = self.validate_serial(serial)
        normalized_mode = (mode or "").strip().casefold()
        if normalized_mode not in {"checkin", "charged"}:
            raise BatteryStatsError("Podporovaný režim je pouze checkin nebo charged. Reset není dostupný.")
        args = ["-s", device, "shell", "dumpsys", "batterystats"]
        normalized_package = None
        if normalized_mode == "checkin":
            if package:
                raise BatteryStatsError("Režim checkin nepřijímá filtr balíčku.")
            args.append("--checkin")
        else:
            if not package:
                raise BatteryStatsError("Pro režim charged je nutné zadat název balíčku.")
            normalized_package = self.validate_package(package)
            args.extend(("--charged", normalized_package))
        if not self.adb_path:
            raise BatteryStatsError("ADB nebylo nalezeno. Nastav Android Platform-Tools.")
        try:
            result = self._runner(
                [self.adb_path, *args], capture_output=True, text=True, errors="replace",
                timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise BatteryStatsError("Načtení Batterystats překročilo časový limit 60 sekund.") from exc
        except OSError as exc:
            raise BatteryStatsError(f"ADB nelze spustit: {exc}") from exc
        output = result.stdout or ""
        stderr = result.stderr or ""
        if result.returncode != 0:
            raise BatteryStatsError("\n".join(part for part in (output, stderr) if part).strip() or f"ADB skončilo s kódem {result.returncode}.")
        if not output.strip():
            raise BatteryStatsError("Zařízení vrátilo prázdný výstup Batterystats.")
        counts: Counter[str] = Counter()
        if normalized_mode == "checkin":
            for line in output.splitlines():
                parts = line.strip().split(",")
                if len(parts) >= 3 and parts[0].isdigit() and parts[2] in self.CHECKIN_RECORD_TYPES:
                    counts[parts[2]] += 1
        return BatteryStatsReport(
            serial=device, mode=normalized_mode, package=normalized_package,
            captured_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            raw_output=output.rstrip(), line_count=len(output.splitlines()),
            record_counts=tuple(sorted(counts.items())),
        )

    @staticmethod
    def export(report: BatteryStatsReport, output_path: str | Path) -> Path:
        if not isinstance(report, BatteryStatsReport):
            raise BatteryStatsError("Chybí platný Batterystats report.")
        target = Path(output_path).expanduser().resolve()
        expected_suffix = ".csv" if report.mode == "checkin" else ".txt"
        if target.suffix.casefold() != expected_suffix:
            raise BatteryStatsError(f"Pro režim {report.mode} použij příponu {expected_suffix}.")
        if not target.parent.is_dir():
            raise BatteryStatsError("Cílová složka neexistuje.")
        try:
            with target.open("x", encoding="utf-8-sig", newline="") as handle:
                handle.write(report.raw_output if report.mode == "checkin" else report.render_text())
                handle.write("\n")
        except FileExistsError as exc:
            raise BatteryStatsError("Cílový soubor už existuje; ACID FLASH jej nepřepíše.") from exc
        except OSError as exc:
            raise BatteryStatsError(f"Batterystats nelze uložit: {exc}") from exc
        return target
