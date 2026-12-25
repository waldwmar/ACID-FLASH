"""Read-only Android package inventory and metadata inspection."""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from typing import Callable


class PackageInspectorError(RuntimeError):
    pass


@dataclass(frozen=True)
class PackageRecord:
    package: str
    apk_path: str = "Nezjištěno"
    uid: str = "Nezjištěno"
    package_type: str = "Neurčeno"
    version_name: str = "Nezjištěno"
    version_code: str = "Nezjištěno"
    min_sdk: str = "Nezjištěno"
    target_sdk: str = "Nezjištěno"
    installer: str = "Nezjištěno"
    enabled_state: str = "Nezjištěno"
    installed: str = "Nezjištěno"
    requested_permissions: tuple[str, ...] = ()
    granted_permissions: tuple[str, ...] = ()
    data_dir: str = "Nezjištěno"


class AndroidPackageInspector:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    PACKAGE_RE = re.compile(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+\Z")
    PACKAGE_LINE_RE = re.compile(
        r"^package:(?P<path>.*?)=(?P<package>[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+)(?:\s+uid:(?P<uid>\d+))?\s*$"
    )
    ENABLED_STATES = {
        "0": "Výchozí stav (default)",
        "1": "Povoleno",
        "2": "Zakázáno",
        "3": "Zakázáno uživatelem",
        "4": "Zakázáno do prvního použití",
    }

    def __init__(self, adb_path: str | None, runner: Callable | None = None) -> None:
        self.adb_path = adb_path
        self._runner = runner or subprocess.run

    def _run(self, serial: str, suffix: list[str], timeout: int = 45) -> str:
        if not self.adb_path:
            raise PackageInspectorError("ADB nebylo nalezeno.")
        if not self.SERIAL_RE.fullmatch(serial or ""):
            raise PackageInspectorError("Neplatné sériové číslo zařízení.")
        try:
            proc = self._runner(
                [self.adb_path, "-s", serial, *suffix], capture_output=True,
                text=True, errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise PackageInspectorError(f"Příkaz překročil časový limit ({timeout} s).") from exc
        except OSError as exc:
            raise PackageInspectorError(f"ADB nelze spustit: {exc}") from exc
        output = "\n".join(part for part in (proc.stdout or "", proc.stderr or "") if part).strip()
        if proc.returncode != 0:
            raise PackageInspectorError(output or f"ADB skončilo s kódem {proc.returncode}.")
        return output

    @classmethod
    def parse_inventory(
        cls, package_output: str, third_party_output: str = "", system_output: str = ""
    ) -> list[PackageRecord]:
        third_party = {
            line.strip().partition(":")[2].strip()
            for line in (third_party_output or "").splitlines()
            if line.strip().startswith("package:")
        }
        system = {
            line.strip().partition(":")[2].strip()
            for line in (system_output or "").splitlines()
            if line.strip().startswith("package:")
        }
        found: dict[str, PackageRecord] = {}
        for raw in (package_output or "").splitlines():
            line = raw.strip()
            if not line.startswith("package:"):
                continue
            match = cls.PACKAGE_LINE_RE.fullmatch(line)
            if match:
                package = match.group("package")
                path = match.group("path") or "Nezjištěno"
                uid = match.group("uid") or "Nezjištěno"
            else:
                package = line.partition(":")[2].strip()
                if not cls.PACKAGE_RE.fullmatch(package):
                    continue
                path = uid = "Nezjištěno"
            category = "Uživatelská aplikace" if package in third_party else (
                "Systémová aplikace" if package in system else "Neurčeno"
            )
            found[package] = PackageRecord(package, path, uid, category)
        return sorted(found.values(), key=lambda item: item.package.casefold())[:2000]

    def inventory(self, serial: str) -> list[PackageRecord]:
        # Android package-manager listing is read-only. Prefer APK paths and UIDs,
        # then fall back for older / OEM Package Manager implementations.
        try:
            package_output = self._run(serial, ["shell", "pm", "list", "packages", "-f", "-U"], timeout=90)
        except PackageInspectorError:
            try:
                package_output = self._run(serial, ["shell", "pm", "list", "packages", "-f"], timeout=90)
            except PackageInspectorError:
                package_output = self._run(serial, ["shell", "pm", "list", "packages"], timeout=90)
        try:
            third_party_output = self._run(serial, ["shell", "pm", "list", "packages", "-3"], timeout=60)
        except PackageInspectorError:
            third_party_output = ""
        try:
            system_output = self._run(serial, ["shell", "pm", "list", "packages", "-s"], timeout=60)
        except PackageInspectorError:
            system_output = ""
        records = self.parse_inventory(package_output, third_party_output, system_output)
        if not records:
            raise PackageInspectorError("Android nevrátil rozpoznatelný seznam balíčků.")
        return records

    @staticmethod
    def _first(pattern: str, text: str, default: str = "Nezjištěno") -> str:
        match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
        return match.group(1).strip() if match else default

    @classmethod
    def parse_details(cls, package: str, dumpsys: str, paths_output: str = "") -> PackageRecord:
        requested: list[str] = []
        granted: list[str] = []
        in_requested = False
        for raw in (dumpsys or "").splitlines():
            line = raw.rstrip()
            stripped = line.strip()
            if stripped.casefold() == "requested permissions:":
                in_requested = True
                continue
            if in_requested:
                permission_match = re.search(r"(android\.permission\.[A-Z0-9_]+)", stripped)
                if permission_match:
                    requested.append(permission_match.group(1))
                    continue
                if stripped and (stripped.endswith(":") or not line.startswith((" ", "\t"))):
                    in_requested = False
            grant_match = re.search(
                r"(android\.permission\.[A-Z0-9_]+)\s*:\s*granted=(true|false)", stripped, re.IGNORECASE
            )
            if grant_match and grant_match.group(2).casefold() == "true":
                granted.append(grant_match.group(1))

        apk_paths = [line.strip().partition(":")[2].strip() for line in (paths_output or "").splitlines()
                     if line.strip().startswith("package:")]
        code_path = cls._first(r"(?:^|\s)codePath=([^\s]+)", dumpsys)
        user_line = next((line for line in (dumpsys or "").splitlines() if re.search(r"\bUser\s+0:", line)), "")
        enabled = cls._first(r"\benabled=(\d+)", user_line)
        installed = cls._first(r"\binstalled=(true|false)", user_line)
        version_code = cls._first(r"\bversionCode=([^\s]+)", dumpsys)
        version_name = cls._first(r"\bversionName=([^\s]+)", dumpsys)
        min_sdk = cls._first(r"\bminSdk(?:Version)?=(\d+)", dumpsys)
        target_sdk = cls._first(r"\btargetSdk(?:Version)?=(\d+)", dumpsys)
        installer = cls._first(r"\binstallerPackageName=([^\s]+)", dumpsys)
        data_dir = cls._first(r"\bdataDir=([^\s]+)", dumpsys)
        uid = cls._first(r"\buserId=(\d+)", dumpsys)
        pkg_flags = cls._first(r"\bpkgFlags=\[([^\]]+)\]", dumpsys, "")
        category = "Systémová aplikace" if "SYSTEM" in pkg_flags.upper() else "Neurčeno"
        return PackageRecord(
            package=package,
            apk_path="; ".join(apk_paths) if apk_paths else code_path,
            uid=uid,
            package_type=category,
            version_name=version_name,
            version_code=version_code,
            min_sdk=min_sdk,
            target_sdk=target_sdk,
            installer=installer,
            enabled_state=cls.ENABLED_STATES.get(enabled, f"Neznámá hodnota ({enabled})"),
            installed=installed,
            requested_permissions=tuple(sorted(set(requested), key=str.casefold))[:500],
            granted_permissions=tuple(sorted(set(granted), key=str.casefold))[:500],
            data_dir=data_dir,
        )

    def inspect(self, serial: str, package: str) -> PackageRecord:
        if not self.PACKAGE_RE.fullmatch(package or ""):
            raise PackageInspectorError("Neplatný identifikátor balíčku.")
        # Validate serial and package existence before requesting detailed metadata.
        all_packages = self._run(serial, ["shell", "pm", "list", "packages"], timeout=60)
        installed = {
            line.strip().partition(":")[2].strip()
            for line in all_packages.splitlines() if line.strip().startswith("package:")
        }
        if package not in installed:
            raise PackageInspectorError(f"Balíček {package} není v zařízení nainstalovaný.")
        dumpsys = self._run(serial, ["shell", "dumpsys", "package", package], timeout=45)
        try:
            paths = self._run(serial, ["shell", "pm", "path", package], timeout=25)
        except PackageInspectorError:
            paths = ""
        return self.parse_details(package, dumpsys, paths)
