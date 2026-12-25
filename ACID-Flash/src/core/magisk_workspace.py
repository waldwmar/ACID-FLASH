"""Magisk module control and Zygisk compatibility checks.

Only selected-device package-manager operations are performed. No module ZIP
script is ever executed by the host. Module state changes are queued for the
next Magisk boot by creating/removing Magisk marker files.
"""
from __future__ import annotations

import re
import subprocess
import zipfile
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


class MagiskWorkspaceError(RuntimeError):
    """Magisk control/inspection error."""


@dataclass(frozen=True)
class MagiskModuleState:
    module_id: str
    name: str
    version: str
    version_code: str
    author: str
    description: str
    state: str
    path: str


@dataclass(frozen=True)
class MagiskDeviceReport:
    serial: str
    magisk_version: str
    magisk_path: str
    root_available: bool
    modules: tuple[MagiskModuleState, ...]
    note: str


@dataclass(frozen=True)
class ZygiskModuleReport:
    path: str
    module_id: str
    name: str
    version: str
    version_code: str
    minimum_magisk_version: str
    architectures: tuple[str, ...]
    sha256: str
    requirements: tuple[str, ...]
    embedded_checksums_valid: int
    embedded_checksums_invalid: tuple[str, ...]
    warnings: tuple[str, ...]


class MagiskWorkspace:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    MODULE_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
    MODULE_ROOT = "/data/adb/modules"

    def __init__(self, adb_path: str | None, runner: Callable | None = None):
        self.adb_path = adb_path
        self._runner = runner or subprocess.run

    @staticmethod
    def _run(runner: Callable, command: list[str], timeout: int = 25):
        if not command or not command[0]:
            raise MagiskWorkspaceError("Není nastaven ADB z Android SDK Platform-Tools.")
        try:
            return runner(
                command, capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise MagiskWorkspaceError("Příkaz ADB překročil časový limit.") from exc
        except OSError as exc:
            raise MagiskWorkspaceError(f"ADB nelze spustit: {exc}") from exc

    @classmethod
    def _serial(cls, serial: str) -> str:
        value = str(serial or "").strip()
        if not cls.SERIAL_RE.fullmatch(value):
            raise MagiskWorkspaceError("Neplatné sériové číslo zařízení.")
        return value

    @classmethod
    def _module_id(cls, module_id: str) -> str:
        value = str(module_id or "").strip()
        if not cls.MODULE_ID_RE.fullmatch(value) or value in {".", ".."}:
            raise MagiskWorkspaceError("Neplatné ID Magisk modulu.")
        return value

    def _adb(self, serial: str, *args: str, timeout: int = 25):
        serial = self._serial(serial)
        return self._run(self._runner, [self.adb_path or "", "-s", serial, *args], timeout)

    def _root(self, serial: str) -> None:
        state = self._adb(serial, "get-state", timeout=12)
        if state.returncode != 0 or (state.stdout or "").strip().casefold() != "device":
            raise MagiskWorkspaceError("Zařízení není dostupné nebo není autorizováno přes ADB.")
        root = self._adb(serial, "shell", "su", "-c", "id", timeout=15)
        output = (root.stdout or "") + (root.stderr or "")
        if root.returncode != 0 or "uid=0" not in output:
            raise MagiskWorkspaceError(
                "Root není dostupný. Zkontroluj MagiskSU a schválení ADB/root požadavku přímo na telefonu."
            )

    @staticmethod
    def _parse_prop(text: str) -> dict[str, str]:
        result: dict[str, str] = {}
        for line in (text or "").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                result[key.strip()] = value.strip()
        return result

    def inspect_device(self, serial: str) -> MagiskDeviceReport:
        serial = self._serial(serial)
        self._root(serial)
        version = self._adb(serial, "shell", "su", "-c", "magisk -v", timeout=15)
        if version.returncode != 0 or not (version.stdout or "").strip():
            raise MagiskWorkspaceError("Magisk CLI nebylo nalezeno; zařízení nemusí mít Magisk nainstalovaný.")
        path = self._adb(serial, "shell", "su", "-c", "magisk --path", timeout=15)
        modules = self._adb(serial, "shell", "su", "-c", f"ls -1 {self.MODULE_ROOT}", timeout=15)
        if modules.returncode != 0:
            raise MagiskWorkspaceError("Nelze načíst /data/adb/modules.")
        module_states: list[MagiskModuleState] = []
        ids = []
        for raw in (modules.stdout or "").splitlines():
            item = raw.strip()
            if self.MODULE_ID_RE.fullmatch(item) and item not in {".", ".."}:
                ids.append(item)
        for module_id in sorted(set(ids), key=str.casefold):
            base = f"{self.MODULE_ROOT}/{module_id}"
            prop_proc = self._adb(serial, "shell", "su", "-c", f"cat {base}/module.prop", timeout=12)
            props = self._parse_prop(prop_proc.stdout or "") if prop_proc.returncode == 0 else {}
            checks = self._adb(
                serial, "shell", "su", "-c",
                f"for f in disable remove update; do if [ -e {base}/$f ]; then echo $f; fi; done",
                timeout=12,
            )
            markers = set((checks.stdout or "").split())
            if "remove" in markers:
                status = "Odebrání naplánováno"
            elif "disable" in markers:
                status = "Vypnuto"
            elif "update" in markers:
                status = "Aktualizace čeká"
            else:
                status = "Zapnuto"
            module_states.append(MagiskModuleState(
                module_id=module_id,
                name=props.get("name", module_id),
                version=props.get("version", ""),
                version_code=props.get("versionCode", ""),
                author=props.get("author", ""),
                description=props.get("description", ""),
                state=status,
                path=base,
            ))
        return MagiskDeviceReport(
            serial=serial,
            magisk_version=(version.stdout or "").strip(),
            magisk_path=(path.stdout or "").strip(),
            root_available=True,
            modules=tuple(module_states),
            note="Změny stavových značek se projeví při dalším startu Androidu; žádný modulový skript nebyl spuštěn.",
        )

    def set_module_enabled(self, serial: str, module_id: str, enabled: bool) -> str:
        serial = self._serial(serial)
        module_id = self._module_id(module_id)
        self._root(serial)
        base = f"{self.MODULE_ROOT}/{module_id}"
        exists = self._adb(serial, "shell", "su", "-c", f"test -d {base}", timeout=12)
        if exists.returncode != 0:
            raise MagiskWorkspaceError(f"Modul {module_id} na zařízení neexistuje.")
        marker_command = f"rm -f {base}/remove; " + (
            f"rm -f {base}/disable" if enabled else f"touch {base}/disable"
        )
        result = self._adb(serial, "shell", "su", "-c", marker_command, timeout=15)
        if result.returncode != 0:
            raise MagiskWorkspaceError((result.stderr or result.stdout or "Změna stavu modulu selhala.").strip())
        return "Modul bude zapnut při dalším startu." if enabled else "Modul bude vypnut při dalším startu."

    def request_module_uninstall(self, serial: str, module_id: str) -> str:
        serial = self._serial(serial)
        module_id = self._module_id(module_id)
        self._root(serial)
        base = f"{self.MODULE_ROOT}/{module_id}"
        exists = self._adb(serial, "shell", "su", "-c", f"test -d {base}", timeout=12)
        if exists.returncode != 0:
            raise MagiskWorkspaceError(f"Modul {module_id} na zařízení neexistuje.")
        result = self._adb(serial, "shell", "su", "-c", f"touch {base}/remove", timeout=15)
        if result.returncode != 0:
            raise MagiskWorkspaceError((result.stderr or result.stdout or "Naplánování odebrání selhalo.").strip())
        return "Odebrání je naplánované v Magisku; obsah adresáře se nesmazal ručně."


def inspect_zygisk_module(path: str | Path) -> ZygiskModuleReport:
    archive = Path(path).expanduser().resolve()
    if not archive.is_file() or archive.stat().st_size > 256 * 1024 * 1024:
        raise MagiskWorkspaceError("ZIP modulu nebyl nalezen nebo překračuje limit 256 MB.")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    try:
        with zipfile.ZipFile(archive) as zf:
            infos = zf.infolist()
            if len(infos) > 4000:
                raise MagiskWorkspaceError("ZIP obsahuje příliš mnoho položek.")
            names = {info.filename for info in infos}
            if "module.prop" not in names:
                raise MagiskWorkspaceError("V kořeni ZIP chybí module.prop.")
            for info in infos:
                normalized = info.filename.replace("\\", "/")
                parts = normalized.split("/")
                if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized) or ".." in parts:
                    raise MagiskWorkspaceError("ZIP obsahuje nebezpečnou cestu.")
                if info.file_size > 64 * 1024 * 1024:
                    raise MagiskWorkspaceError("ZIP obsahuje nepřiměřeně velkou položku.")
            raw = zf.read("module.prop").decode("utf-8", "replace")
            props = MagiskWorkspace._parse_prop(raw)
            if props.get("id") != "zygisksu":
                raise MagiskWorkspaceError("Vybraný ZIP není rozpoznán jako Zygisk Next (ID zygisksu).")
            archs = []
            for arch in ("arm64-v8a", "armeabi-v7a", "x86_64", "x86", "riscv64"):
                if f"bin/{arch}/zygiskd" in names:
                    archs.append(arch)
            readme = zf.read("README.md").decode("utf-8", "replace") if "README.md" in names else ""
            reqs = []
            for line in readme.splitlines():
                line = line.strip()
                if line.startswith(("+", "-")) and any(k in line.lower() for k in ("magisk", "kernelsu", "root")):
                    reqs.append(line.lstrip("+- ").strip())
            checksum_valid = 0
            checksum_invalid = []
            for checksum_name in sorted(name for name in names if name.endswith(".sha256")):
                base_name = checksum_name[:-7]
                if base_name not in names:
                    checksum_invalid.append(checksum_name + " (chybí cílový soubor)")
                    continue
                try:
                    checksum_text = zf.read(checksum_name).decode("ascii", "replace")
                    match = re.search(r"\b([0-9a-fA-F]{64})\b", checksum_text)
                    if not match:
                        checksum_invalid.append(checksum_name + " (neplatný formát)")
                        continue
                    hasher = hashlib.sha256()
                    with zf.open(base_name) as stream:
                        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                            hasher.update(chunk)
                    if hasher.hexdigest().casefold() == match.group(1).casefold():
                        checksum_valid += 1
                    else:
                        checksum_invalid.append(checksum_name + " (hash nesouhlasí)")
                except (KeyError, OSError, UnicodeError, zipfile.BadZipFile):
                    checksum_invalid.append(checksum_name + " (nelze ověřit)")
            warnings = [
                "ZIP je analyzován staticky; instalační skripty nebyly spuštěny.",
                "Před instalací musí být odinstalována jiná konkurenční root implementace.",
                "U Zygisk Next na Magisku vypni vestavěný Zygisk; nepoužívej dvě implementace současně.",
            ]
            if checksum_invalid:
                warnings.append("Některé vnořené SHA-256 soubory neprošly kontrolou.")
            return ZygiskModuleReport(
                path=str(archive), module_id=props["id"], name=props.get("name", "Zygisk Next"),
                version=props.get("version", ""), version_code=props.get("versionCode", ""),
                minimum_magisk_version="26402", architectures=tuple(archs), sha256=digest,
                requirements=tuple(reqs), embedded_checksums_valid=checksum_valid,
                embedded_checksums_invalid=tuple(checksum_invalid), warnings=tuple(warnings),
            )
    except zipfile.BadZipFile as exc:
        raise MagiskWorkspaceError("Soubor není platný ZIP.") from exc


def check_zygisk_compatibility(
    *,
    root_implementation: str,
    magisk_version_code: int | None = None,
    kernelsu_version_code: int | None = None,
    kernelsu_manager_version_code: int | None = None,
    built_in_zygisk_enabled: bool = False,
    other_root_implementation_installed: bool = False,
) -> tuple[str, ...]:
    issues = []
    root = root_implementation.casefold().strip()
    if other_root_implementation_installed:
        issues.append("Před instalací odstraň jinou současně instalovanou root implementaci.")
    if root == "magisk":
        if magisk_version_code is None or magisk_version_code < 26402:
            issues.append("Vyžaduje se Magisk alespoň 26402.")
        if built_in_zygisk_enabled:
            issues.append("Vypni vestavěný Zygisk v Magisku, pokud používáš Zygisk Next.")
    elif root == "kernelsu":
        if kernelsu_version_code is None or kernelsu_version_code < 10940:
            issues.append("Vyžaduje se KernelSU alespoň 10940.")
        if kernelsu_manager_version_code is None or kernelsu_manager_version_code < 11575:
            issues.append("Vyžaduje se KernelSU Manager (ksud) alespoň 11575.")
    else:
        issues.append("Nepodporovaná nebo neznámá root implementace; kompatibilitu nelze potvrdit.")
    return tuple(issues)
