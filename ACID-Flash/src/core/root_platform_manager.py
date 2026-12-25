"""Provider-aware root module management for authorized Android devices.

The host never extracts or executes module scripts. A supplied module ZIP is
statically inspected, staged through ADB, and handed to the native root-provider
CLI only after an explicit user confirmation. Device operations are serial-scoped.
"""
from __future__ import annotations

import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from src.core.magisk_module_inspector import MagiskModuleInspector, MagiskModuleReport, MagiskModuleError


class RootPlatformManagerError(RuntimeError):
    """Root provider detection or module-management error."""


@dataclass(frozen=True)
class RootProviderState:
    provider_id: str
    cli_name: str
    executable: str


@dataclass(frozen=True)
class RootPlatformModule:
    module_id: str
    name: str
    version: str
    version_code: str
    author: str
    description: str
    state: str
    path: str


@dataclass(frozen=True)
class RootPlatformReport:
    serial: str
    root_available: bool
    providers: tuple[RootProviderState, ...]
    modules: tuple[RootPlatformModule, ...]
    note: str


class RootPlatformManager:
    """Detect Magisk, KernelSU and APatch and manage their shared modules."""

    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    MODULE_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
    MODULE_ROOT = "/data/adb/modules"
    PROVIDERS = {
        "magisk": "magisk",
        "kernelsu": "ksud",
        "apatch": "apd",
    }

    def __init__(self, adb_path: str | None, runner: Callable | None = None):
        self.adb_path = adb_path
        self._runner = runner or subprocess.run

    @staticmethod
    def _run(runner: Callable, command: list[str], timeout: int = 30):
        if not command or not command[0]:
            raise RootPlatformManagerError("Není nastaven ADB z Android SDK Platform-Tools.")
        try:
            return runner(
                command, capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise RootPlatformManagerError("Příkaz ADB překročil časový limit.") from exc
        except OSError as exc:
            raise RootPlatformManagerError(f"ADB nelze spustit: {exc}") from exc

    @classmethod
    def _serial(cls, serial: str) -> str:
        value = str(serial or "").strip()
        if not cls.SERIAL_RE.fullmatch(value):
            raise RootPlatformManagerError("Neplatné sériové číslo zařízení.")
        return value

    @classmethod
    def _provider_id(cls, provider_id: str) -> str:
        value = str(provider_id or "").strip().casefold()
        if value not in cls.PROVIDERS:
            raise RootPlatformManagerError("Vyber podporovaný root správce: Magisk, KernelSU nebo APatch.")
        return value

    @classmethod
    def _module_id(cls, module_id: str) -> str:
        value = str(module_id or "").strip()
        if not cls.MODULE_ID_RE.fullmatch(value) or value in {".", ".."}:
            raise RootPlatformManagerError("Neplatné ID root modulu.")
        return value

    def _adb(self, serial: str, *args: str, timeout: int = 30):
        serial = self._serial(serial)
        return self._run(self._runner, [self.adb_path or "", "-s", serial, *args], timeout)

    def _root(self, serial: str) -> None:
        state = self._adb(serial, "get-state", timeout=12)
        if state.returncode != 0 or (state.stdout or "").strip().casefold() != "device":
            raise RootPlatformManagerError("Zařízení není dostupné nebo není autorizováno přes ADB.")
        identity = self._adb(serial, "shell", "su", "-c", "id", timeout=15)
        output = (identity.stdout or "") + (identity.stderr or "")
        if identity.returncode != 0 or not re.search(r"\buid=0(?:\(|\s|$)", output):
            raise RootPlatformManagerError(
                "Root není dostupný. Schval ADB a root požadavek přímo na vlastním zařízení."
            )

    def _root_command(self, serial: str, command: str, timeout: int = 30):
        return self._adb(serial, "shell", "su", "-c", command, timeout=timeout)

    def _detect_providers(self, serial: str) -> tuple[RootProviderState, ...]:
        found: list[RootProviderState] = []
        for provider_id, cli_name in self.PROVIDERS.items():
            proc = self._root_command(serial, f"command -v {shlex.quote(cli_name)}", timeout=12)
            executable = (proc.stdout or "").strip().splitlines()
            if proc.returncode == 0 and executable:
                path = executable[0].strip()
                if path:
                    found.append(RootProviderState(provider_id, cli_name, path))
        return tuple(found)

    @staticmethod
    def _parse_prop(text: str) -> dict[str, str]:
        result: dict[str, str] = {}
        for raw in (text or "").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", key):
                result[key] = value.strip()
        return result

    def inspect_device(self, serial: str) -> RootPlatformReport:
        serial = self._serial(serial)
        self._root(serial)
        providers = self._detect_providers(serial)
        listing = self._root_command(serial, f"ls -1 {shlex.quote(self.MODULE_ROOT)}", timeout=15)
        listing_text = (listing.stdout or "").strip()
        missing_dir = "no such file or directory" in ((listing.stderr or "") + listing_text).casefold()
        if listing.returncode != 0 and not missing_dir:
            raise RootPlatformManagerError(
                (listing.stderr or listing.stdout or "Nelze načíst seznam root modulů.").strip()
            )

        modules: list[RootPlatformModule] = []
        ids = []
        for raw in listing_text.splitlines():
            item = raw.strip()
            if self.MODULE_ID_RE.fullmatch(item) and item not in {".", ".."}:
                ids.append(item)
        for module_id in sorted(set(ids), key=str.casefold):
            base = f"{self.MODULE_ROOT}/{module_id}"
            prop = self._root_command(serial, f"cat {shlex.quote(base + '/module.prop')}", timeout=12)
            props = self._parse_prop(prop.stdout or "") if prop.returncode == 0 else {}
            # Keep shell variable expansion in a fixed script; the validated module ID
            # is embedded only in the directory prefix, not supplied as arbitrary shell text.
            marker_cmd = (
                f"for f in disable remove update; do "
                f"if [ -e {shlex.quote(base)}/$f ]; then echo $f; fi; done"
            )
            marker_proc = self._root_command(serial, marker_cmd, timeout=12)
            markers = set((marker_proc.stdout or "").split())
            if "remove" in markers:
                state = "Odebrání naplánováno"
            elif "disable" in markers:
                state = "Vypnuto"
            elif "update" in markers:
                state = "Aktualizace čeká"
            else:
                state = "Zapnuto"
            modules.append(RootPlatformModule(
                module_id=module_id,
                name=props.get("name", module_id),
                version=props.get("version", ""),
                version_code=props.get("versionCode", ""),
                author=props.get("author", ""),
                description=props.get("description", ""),
                state=state,
                path=base,
            ))
        note = (
            "Vyber vždy přesně jednoho root správce. Při více nalezených správcích se žádný nevybírá automaticky. "
            "Inventarizace pouze čte metadata a stavové značky; instalační skripty se nespouštějí."
        )
        if not providers:
            note += " Nebyl nalezen Magisk, KernelSU ani APatch CLI."
        return RootPlatformReport(serial, True, providers, tuple(modules), note)

    def inspect_module_archive(self, archive_path: str | Path) -> MagiskModuleReport:
        try:
            return MagiskModuleInspector.inspect(archive_path)
        except MagiskModuleError as exc:
            raise RootPlatformManagerError(str(exc)) from exc

    def _require_provider(self, serial: str, provider_id: str) -> RootProviderState:
        provider_id = self._provider_id(provider_id)
        providers = self._detect_providers(serial)
        provider = next((p for p in providers if p.provider_id == provider_id), None)
        if provider is None:
            raise RootPlatformManagerError(
                f"Na zařízení nebylo nalezeno CLI správce {provider_id}. Vybraný správce nebyl spuštěn."
            )
        return provider

    def _require_module(self, serial: str, module_id: str) -> str:
        module_id = self._module_id(module_id)
        path = f"{self.MODULE_ROOT}/{module_id}"
        check = self._root_command(serial, f"test -d {shlex.quote(path)}", timeout=12)
        if check.returncode != 0:
            raise RootPlatformManagerError(f"Modul {module_id} na zařízení neexistuje.")
        return path

    @staticmethod
    def _require_success(proc, fallback: str) -> str:
        output = "\n".join(part.strip() for part in (proc.stdout or "", proc.stderr or "") if part.strip())
        if proc.returncode != 0:
            raise RootPlatformManagerError(output or fallback)
        return output or fallback

    def install_module(
        self, serial: str, provider_id: str, archive_path: str | Path, *, confirmed: bool = False,
    ) -> str:
        """Install a reviewed module using the selected provider's native CLI.

        `confirmed` must be set only after the UI has shown the module identity,
        SHA-256 and static-audit warnings to the operator.
        """
        if confirmed is not True:
            raise RootPlatformManagerError("Instalace vyžaduje výslovné potvrzení uživatele.")
        serial = self._serial(serial)
        provider_id = self._provider_id(provider_id)
        try:
            report = self.inspect_module_archive(archive_path)
        except RootPlatformManagerError:
            raise
        self._root(serial)
        provider = self._require_provider(serial, provider_id)
        local_path = Path(archive_path).expanduser().resolve()
        remote_path = f"/data/local/tmp/acidflash-root-module-{report.sha256[:16]}.zip"
        pushed = self._adb(serial, "push", str(local_path), remote_path, timeout=180)
        self._require_success(pushed, "Přenos modulu do zařízení selhal.")
        try:
            executable = shlex.quote(provider.executable)
            remote = shlex.quote(remote_path)
            if provider_id == "magisk":
                command = f"{executable} --install-module {remote}"
            else:
                command = f"{executable} module install {remote}"
            result = self._root_command(serial, command, timeout=900)
            output = self._require_success(result, "Instalační CLI nevrátilo výstup.")
            return (
                f"Modul {report.name or report.module_id} byl předán správci {provider_id}. "
                "Zkontroluj výstup instalátoru a stav zařízení; restart se nespouští automaticky.\n" + output
            )
        finally:
            # Best-effort cleanup; never replace the original install result/error.
            try:
                self._root_command(serial, f"rm -f {shlex.quote(remote_path)}", timeout=15)
            except RootPlatformManagerError:
                pass

    def set_module_enabled(self, serial: str, provider_id: str, module_id: str, enabled: bool) -> str:
        serial = self._serial(serial)
        provider_id = self._provider_id(provider_id)
        module_id = self._module_id(module_id)
        if not isinstance(enabled, bool):
            raise RootPlatformManagerError("Stav modulu musí být zapnuto nebo vypnuto.")
        self._root(serial)
        provider = self._require_provider(serial, provider_id)
        base = self._require_module(serial, module_id)
        if provider_id == "magisk":
            remove_marker = shlex.quote(base + "/remove")
            disable_marker = shlex.quote(base + "/disable")
            command = f"rm -f {remove_marker}; " + (
                f"rm -f {disable_marker}" if enabled else f"touch {disable_marker}"
            )
        else:
            action = "enable" if enabled else "disable"
            command = f"{shlex.quote(provider.executable)} module {action} {shlex.quote(module_id)}"
        result = self._root_command(serial, command, timeout=30)
        fallback = "Modul bude zapnut při dalším startu." if enabled else "Modul bude vypnut při dalším startu."
        return self._require_success(result, fallback)

    def request_module_uninstall(self, serial: str, provider_id: str, module_id: str) -> str:
        serial = self._serial(serial)
        provider_id = self._provider_id(provider_id)
        module_id = self._module_id(module_id)
        self._root(serial)
        provider = self._require_provider(serial, provider_id)
        base = self._require_module(serial, module_id)
        if provider_id == "magisk":
            command = f"touch {shlex.quote(base + '/remove')}"
        else:
            command = f"{shlex.quote(provider.executable)} module uninstall {shlex.quote(module_id)}"
        result = self._root_command(serial, command, timeout=30)
        return self._require_success(result, "Odebrání modulu bylo předáno root správci.")

    def undo_module_uninstall(self, serial: str, provider_id: str, module_id: str) -> str:
        serial = self._serial(serial)
        provider_id = self._provider_id(provider_id)
        module_id = self._module_id(module_id)
        self._root(serial)
        provider = self._require_provider(serial, provider_id)
        base = self._require_module(serial, module_id)
        if provider_id == "magisk":
            command = f"rm -f {shlex.quote(base + '/remove')}"
        else:
            command = f"{shlex.quote(provider.executable)} module undo-uninstall {shlex.quote(module_id)}"
        result = self._root_command(serial, command, timeout=30)
        return self._require_success(result, "Požadavek na zrušení odebrání byl předán root správci.")
