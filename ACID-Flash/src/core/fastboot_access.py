"""Explicit serial-scoped Fastboot administrative controls."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Callable


class FastbootAccessError(RuntimeError):
    """Fastboot control operation failed."""


class FastbootDeviceAccess:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    PARTITION_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
    BLOCKED_PARTITIONS = {"frp", "frp_a", "frp_b", "frp_ab", "frp_config"}
    FILE_IMAGE_SUFFIXES = {".img", ".bin"}
    ACTIONS = {
        "unlock": ["flashing", "unlock"],
        "lock": ["flashing", "lock"],
        "legacy-unlock": ["oem", "unlock"],
        "legacy-lock": ["oem", "lock"],
        "set-active-a": ["set_active", "a"],
        "set-active-b": ["set_active", "b"],
        "reboot-system": ["reboot"],
        "reboot-bootloader": ["reboot", "bootloader"],
        "reboot-recovery": ["reboot", "recovery"],
        "reboot-fastbootd": ["reboot", "fastboot"],
    }

    def __init__(self, fastboot_path: str | None, runner: Callable | None = None) -> None:
        self.fastboot_path = fastboot_path
        self._runner = runner or subprocess.run

    def _require_connected(self, serial: str) -> None:
        if not self.fastboot_path:
            raise FastbootAccessError("Fastboot nebyl nalezen. Nastav Platform Tools.")
        if not self.SERIAL_RE.fullmatch(serial or ""):
            raise FastbootAccessError("Neplatné sériové číslo Fastboot zařízení.")
        try:
            devices = self._runner(
                [self.fastboot_path, "devices", "-l"], capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=20,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise FastbootAccessError(f"Fastboot zařízení nelze ověřit: {exc}") from exc
        listed = any(line.split() and line.split()[0] == serial for line in (devices.stdout or "").splitlines())
        if devices.returncode != 0 or not listed:
            raise FastbootAccessError("Vybrané zařízení už není v seznamu Fastboot zařízení.")

    def _run_custom(self, serial: str, args: list[str], timeout: int = 300) -> str:
        self._require_connected(serial)
        try:
            result = self._runner(
                [self.fastboot_path, "-s", serial, *args], capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise FastbootAccessError("Fastboot čekal příliš dlouho; zkontroluj stav zařízení.") from exc
        except OSError as exc:
            raise FastbootAccessError(f"Fastboot nelze spustit: {exc}") from exc
        output = "\n".join(x.strip() for x in (result.stdout or "", result.stderr or "") if x.strip())
        if result.returncode != 0:
            raise FastbootAccessError(output or f"Fastboot operace selhala (kód {result.returncode}).")
        return output or "Fastboot příkaz byl odeslán. Ověř stav zařízení."

    @classmethod
    def validate_partition(cls, partition: str) -> str:
        value = str(partition or "").strip()
        normalized = value.casefold()
        if not cls.PARTITION_RE.fullmatch(value):
            raise FastbootAccessError("Neplatný název oddílu.")
        if normalized in cls.BLOCKED_PARTITIONS or normalized.startswith("frp_"):
            raise FastbootAccessError("Tento oddíl není dostupný přes servisní erase/format/flash operace.")
        return value

    def erase_partition(self, serial: str, partition: str) -> str:
        name = self.validate_partition(partition)
        return self._run_custom(serial, ["erase", name], timeout=300)

    def format_partition(self, serial: str, partition: str, filesystem: str = "ext4") -> str:
        name = self.validate_partition(partition)
        fs_type = str(filesystem or "").strip().casefold()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", fs_type):
            raise FastbootAccessError("Neplatný typ souborového systému.")
        return self._run_custom(serial, [f"format:{fs_type}", name], timeout=600)

    def boot_image(self, serial: str, image_path: str | Path) -> str:
        path = Path(image_path).expanduser().resolve()
        if not path.is_file() or path.suffix.casefold() not in self.FILE_IMAGE_SUFFIXES:
            raise FastbootAccessError("Vyber existující bootovací .img nebo .bin soubor.")
        if path.stat().st_size <= 0:
            raise FastbootAccessError("Bootovací obraz je prázdný.")
        return self._run_custom(serial, ["boot", str(path)], timeout=600)

    def run(self, serial: str, action: str, timeout: int = 180) -> str:
        if not self.fastboot_path:
            raise FastbootAccessError("Fastboot nebyl nalezen. Nastav Platform Tools.")
        if not self.SERIAL_RE.fullmatch(serial or ""):
            raise FastbootAccessError("Neplatné sériové číslo Fastboot zařízení.")
        if action not in self.ACTIONS:
            raise FastbootAccessError("Neznámá Fastboot administrativní operace.")
        try:
            devices = self._runner(
                [self.fastboot_path, "devices", "-l"], capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=20,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            listed = any(line.split() and line.split()[0] == serial for line in (devices.stdout or "").splitlines())
            if devices.returncode != 0 or not listed:
                raise FastbootAccessError("Vybrané zařízení už není v seznamu Fastboot zařízení.")
            result = self._runner(
                [self.fastboot_path, "-s", serial, *self.ACTIONS[action]],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise FastbootAccessError(
                "Fastboot čekal příliš dlouho. Zkontroluj obrazovku telefonu; může čekat na fyzické potvrzení."
            ) from exc
        except OSError as exc:
            raise FastbootAccessError(f"Fastboot nelze spustit: {exc}") from exc
        output = "\n".join(x.strip() for x in (result.stdout or "", result.stderr or "") if x.strip())
        if result.returncode != 0:
            raise FastbootAccessError(output or f"Fastboot akce {action} selhala (kód {result.returncode}).")
        return output or f"Fastboot příkaz {action} byl odeslán. Ověř stav zařízení."
