"""Collect a minimal, read-only set of lock-related device evidence.

Only fixed ADB/Fastboot commands are executed. No shell, writes, resets,
account operations, credential access, or generic getvar-all collection.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable
import re
import subprocess


@dataclass(frozen=True)
class EvidenceCapture:
    source: str
    command_label: str
    output: str
    return_code: int | None
    status: str


@dataclass(frozen=True)
class LockEvidenceBundle:
    device_label: str
    captured_at: str
    captures: tuple[EvidenceCapture, ...]
    warnings: tuple[str, ...]

    def as_text(self) -> str:
        blocks = [f"ACID FLASH READ-ONLY LOCK EVIDENCE", f"Zařízení: {self.device_label}",
                  f"Čas UTC: {self.captured_at}", ""]
        for item in self.captures:
            blocks += [f"[{item.source}] {item.command_label} — {item.status}", item.output or "(bez výstupu)", ""]
        if self.warnings:
            blocks += ["UPOZORNĚNÍ", *[f"- {x}" for x in self.warnings]]
        return "\n".join(blocks)


class LockEvidenceCollector:
    """Gather minimal read-only lock indicators from a selected ADB/Fastboot device."""

    ADB_PROPERTIES = (
        "ro.boot.flash.locked", "ro.boot.vbmeta.device_state",
        "ro.boot.verifiedbootstate", "ro.frp.pst",
    )
    ADB_COMMANDS = tuple(("adb", "getprop", key) for key in ADB_PROPERTIES) + (
        ("adb", "shell", "dumpsys", "device_policy"),
    )
    FASTBOOT_COMMANDS = (
        ("fastboot", "getvar", "unlocked"),
        ("fastboot", "getvar", "secure"),
        ("fastboot", "getvar", "product"),
    )

    def __init__(self, adb_path: str | None, fastboot_path: str | None,
                 runner: Callable[..., tuple[str, str, int | None]] | None = None):
        self.adb_path = adb_path
        self.fastboot_path = fastboot_path
        self.runner = runner or self._run

    @staticmethod
    def _run(args: list[str], timeout: int = 12):
        proc = subprocess.run(args, capture_output=True, text=True, errors="replace",
                              timeout=timeout, shell=False,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return proc.stdout or "", proc.stderr or "", proc.returncode

    @staticmethod
    def _redact(value: str) -> str:
        value = re.sub(r"(?i)\b(serial(?:no)?|imei|meid|android_id|email|username|token|password)\b\s*[:=]\s*[^\s,;]+",
                       lambda match: match.group(1) + "=[REDACTED]", value)
        value = re.sub(r"(?i)\b[A-F0-9]{14,16}\b", "[IDENTIFIER_REDACTED]", value)
        return value[:12000]

    def collect(self, serial: str, mode: str = "ADB") -> LockEvidenceBundle:
        if not serial or len(serial) > 256 or any(c in serial for c in "\r\n\x00"):
            raise ValueError("Neplatný identifikátor zařízení.")
        mode_key = str(mode).strip().lower()
        if mode_key not in ("adb", "fastboot"):
            raise ValueError("Podporován je pouze režim ADB nebo Fastboot.")
        binary = self.adb_path if mode_key == "adb" else self.fastboot_path
        if not binary:
            raise FileNotFoundError(f"Nástroj {'ADB' if mode_key == 'adb' else 'Fastboot'} nebyl nalezen.")
        commands = self.ADB_COMMANDS if mode_key == "adb" else self.FASTBOOT_COMMANDS
        captures: list[EvidenceCapture] = []
        warnings = ["Sběr je pouze orientační; OEM mohou některé hodnoty skrývat nebo přepisovat.",
                    "Nebyl proveden žádný zápis, reset ani pokus o změnu zámku."]
        for command in commands:
            args = [binary, "-s", serial, *command[1:]]
            try:
                stdout, stderr, code = self.runner(args, timeout=15)
                raw = "\n".join(x for x in (stdout, stderr) if x).strip()
                status = "OK" if code == 0 else (f"EXIT_{code}" if code is not None else "NO_EXIT_CODE")
                captures.append(EvidenceCapture(mode_key.upper(), " ".join(command[1:]),
                                                self._redact(raw), code, status))
            except subprocess.TimeoutExpired:
                captures.append(EvidenceCapture(mode_key.upper(), " ".join(command[1:]),
                                                "Časový limit příkazu.", None, "TIMEOUT"))
            except OSError as exc:
                captures.append(EvidenceCapture(mode_key.upper(), " ".join(command[1:]),
                                                f"Nástroj nelze spustit: {exc}", None, "ERROR"))
        return LockEvidenceBundle(serial, datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                  tuple(captures), tuple(warnings))
