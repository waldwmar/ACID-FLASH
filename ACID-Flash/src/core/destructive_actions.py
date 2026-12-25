"""Explicitly-confirmed, device-scoped data removal for authorized servicing.

These operations intentionally do not remove FRP, Activation Lock, MDM, finance
or other ownership protections. They only clear user/app data on the selected
and currently reachable device.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from typing import Callable
from pathlib import Path


class DestructiveActionError(RuntimeError):
    """A destructive operation failed validation or execution."""


@dataclass(frozen=True)
class FastbootWipePlan:
    serial: str
    command_args: tuple[str, ...]
    checks: tuple[str, ...]


class DestructiveActionManager:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    PACKAGE_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+\Z")
    WIPE_CONFIRMATION = "SMAZAT VSECHNA DATA"
    APP_CLEAR_CONFIRMATION = "VYMAZAT DATA APLIKACE"

    def __init__(self, adb_path: str | None, fastboot_path: str | None,
                 runner: Callable | None = None) -> None:
        self.adb_path = adb_path
        self.fastboot_path = fastboot_path
        self._runner = runner or subprocess.run

    @staticmethod
    def _output(result) -> str:
        return "\n".join(part for part in (result.stdout or "", result.stderr or "") if part).strip()

    def _run(self, executable: str | None, args: list[str], timeout: int) -> subprocess.CompletedProcess:
        resolved = str(Path(executable).resolve()) if executable and Path(executable).is_file() else (shutil.which(executable) if executable else None)
        if not resolved:
            raise DestructiveActionError("Požadovaný ADB/Fastboot executable nebyl nalezen.")
        try:
            result = self._runner(
                [resolved, *args], capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise DestructiveActionError(f"Příkaz překročil časový limit {timeout} s.") from exc
        except OSError as exc:
            raise DestructiveActionError(f"Nástroj nelze spustit: {exc}") from exc
        if result.returncode != 0:
            raise DestructiveActionError(self._output(result) or f"Nástroj skončil s kódem {result.returncode}.")
        return result

    def prepare_fastboot_wipe(self, serial: str) -> FastbootWipePlan:
        value = (serial or "").strip()
        if not self.SERIAL_RE.fullmatch(value):
            raise DestructiveActionError("Neplatné sériové číslo zařízení.")
        if not self.fastboot_path or not (Path(self.fastboot_path).is_file() or shutil.which(self.fastboot_path)):
            raise DestructiveActionError("Fastboot executable nebyl nalezen.")
        devices = self._run(self.fastboot_path, ["devices", "-l"], timeout=20)
        present = any(line.split() and line.split()[0] == value for line in (devices.stdout or "").splitlines())
        if not present:
            raise DestructiveActionError(f"Fastboot zařízení {value} není připojeno.")
        unlocked_result = self._run(self.fastboot_path, ["-s", value, "getvar", "unlocked"], timeout=20)
        output = self._output(unlocked_result)
        match = re.search(r"(?:\(bootloader\)\s*)?unlocked\s*:\s*(yes|no|true|false|1|0)\b", output, re.I)
        if not match or match.group(1).casefold() not in {"yes", "true", "1"}:
            raise DestructiveActionError("Bootloader nevrátil ověřený stav unlocked=yes. Mazání nebylo připraveno.")
        executable = str(Path(self.fastboot_path).resolve()) if Path(self.fastboot_path).is_file() else str(shutil.which(self.fastboot_path))
        command = (executable, "-s", value, "-w")
        return FastbootWipePlan(
            serial=value, command_args=command,
            checks=(f"Fastboot zařízení {value} je připojeno.",
                    "Bootloader hlásí unlocked=yes.",
                    "Příkaz fastboot -w smaže userdata a cache, pokud je zařízení podporuje.",
                    "FRP / Google účet / jiné ownership protection zůstávají aktivní."),
        )

    def execute_fastboot_wipe(self, plan: FastbootWipePlan, *, confirmation_phrase: str) -> str:
        if not isinstance(plan, FastbootWipePlan):
            raise DestructiveActionError("Neplatný plán mazání.")
        if confirmation_phrase != self.WIPE_CONFIRMATION:
            raise DestructiveActionError(f"Pro potvrzení napiš přesně: {self.WIPE_CONFIRMATION}")
        # Revalidate serial presence and bootloader state immediately before wipe.
        current = self.prepare_fastboot_wipe(plan.serial)
        if current.command_args != plan.command_args:
            raise DestructiveActionError("Stav zařízení se změnil; připrav nový plán mazání.")
        result = self._run(self.fastboot_path, ["-s", plan.serial, "-w"], timeout=900)
        output = self._output(result) or "Fastboot wipe byl dokončen."
        return f"{output}\n\nUpozornění: reset neodstraňuje FRP, Google účet, Activation Lock ani MDM."

    def clear_app_data(self, serial: str, package: str, *, confirmation_phrase: str) -> str:
        value = (serial or "").strip()
        app = (package or "").strip()
        if not self.SERIAL_RE.fullmatch(value):
            raise DestructiveActionError("Neplatné sériové číslo zařízení.")
        if not self.PACKAGE_RE.fullmatch(app):
            raise DestructiveActionError("Neplatný Android package ID.")
        if confirmation_phrase != self.APP_CLEAR_CONFIRMATION:
            raise DestructiveActionError(f"Pro potvrzení napiš přesně: {self.APP_CLEAR_CONFIRMATION}")
        state = self._run(self.adb_path, ["-s", value, "get-state"], timeout=20)
        if (state.stdout or "").strip().casefold() != "device":
            raise DestructiveActionError("ADB zařízení není autorizované a ve stavu device.")
        result = self._run(self.adb_path, ["-s", value, "shell", "pm", "clear", app], timeout=120)
        output = self._output(result)
        if "success" not in output.casefold():
            raise DestructiveActionError(output or "Android nepotvrdil vymazání dat aplikace.")
        return f"Data aplikace {app} byla vymazána na zařízení {value}."

    ACCOUNT_CONFIRMATION = "OTEVRIT NASTAVENI UCTU"
    ERASE_CONFIRMATION = "VYMAZAT ODDIL"
    SAFE_ERASE_PARTITIONS = {"cache", "userdata", "metadata", "misc", "vendor_boot", "boot", "recovery"}
    PROTECTED_PARTITIONS = {"frp", "frp_a", "frp_b", "frp_ab", "frp_config", "persist"}

    def _validate_serial(self, serial: str) -> str:
        value = (serial or "").strip()
        if not self.SERIAL_RE.fullmatch(value):
            raise DestructiveActionError("Neplatné sériové číslo zařízení.")
        return value

    def open_android_account_settings(self, serial: str, *, confirmation_phrase: str) -> str:
        """Open Android's own account settings; credentials are entered by the owner."""
        value = self._validate_serial(serial)
        if confirmation_phrase != self.ACCOUNT_CONFIRMATION:
            raise DestructiveActionError(f"Pro potvrzení napiš přesně: {self.ACCOUNT_CONFIRMATION}")
        state = self._run(self.adb_path, ["-s", value, "get-state"], timeout=20)
        if (state.stdout or "").strip().casefold() != "device":
            raise DestructiveActionError("ADB zařízení není autorizované a ve stavu device.")
        result = self._run(self.adb_path, ["-s", value, "shell", "am", "start", "-a", "android.settings.SYNC_SETTINGS"], timeout=30)
        return self._output(result) or "Otevřeno systémové nastavení účtů. Přihlášení, odebrání a ověření účtu dokončí uživatel přímo v Androidu."

    def reboot_android(self, serial: str, target: str = "system") -> str:
        value = self._validate_serial(serial)
        targets = {"system": ["reboot"], "recovery": ["reboot", "recovery"], "bootloader": ["reboot", "bootloader"]}
        if target not in targets:
            raise DestructiveActionError("Nepodporovaný cíl restartu.")
        state = self._run(self.adb_path, ["-s", value, "get-state"], timeout=20)
        if (state.stdout or "").strip().casefold() != "device":
            raise DestructiveActionError("ADB zařízení není autorizované a ve stavu device.")
        result = self._run(self.adb_path, ["-s", value, *targets[target]], timeout=30)
        return self._output(result) or f"Restart zařízení {value} byl odeslán: {target}."

    def erase_fastboot_partition(self, serial: str, partition: str, *, confirmation_phrase: str) -> str:
        value = self._validate_serial(serial)
        name = (partition or "").strip().casefold()
        if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,63}", name):
            raise DestructiveActionError("Neplatný název oddílu.")
        if name in self.PROTECTED_PARTITIONS or name.startswith("frp_"):
            raise DestructiveActionError("Oddíl souvisí s vlastnickou/aktivační ochranou nebo citlivým stavem; mazání je zablokováno.")
        if name not in self.SAFE_ERASE_PARTITIONS:
            raise DestructiveActionError("Oddíl není v seznamu podporovaných erase cílů. Použij Flash Engine pro ověřený obraz a konkrétní oddíl.")
        if confirmation_phrase != self.ERASE_CONFIRMATION:
            raise DestructiveActionError(f"Pro potvrzení napiš přesně: {self.ERASE_CONFIRMATION}")
        devices = self._run(self.fastboot_path, ["devices", "-l"], timeout=20)
        if not any(line.split() and line.split()[0] == value for line in (devices.stdout or "").splitlines()):
            raise DestructiveActionError(f"Fastboot zařízení {value} není připojeno.")
        result = self._run(self.fastboot_path, ["-s", value, "erase", name], timeout=300)
        return self._output(result) or f"Fastboot potvrdil erase {name} na zařízení {value}."
