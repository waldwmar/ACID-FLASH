"""Read-only inspection of public AndroidManifest.xml declarations.

For an APK this uses Android SDK's apkanalyzer to print the manifest. It does
not decompile DEX, inspect private methods, invoke components, or run the app.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


ANDROID_NS = "http://schemas.android.com/apk/res/android"
ANDROID = f"{{{ANDROID_NS}}}"


class APKComponentInspectorError(RuntimeError):
    pass


@dataclass(frozen=True)
class APKComponentRecord:
    kind: str
    name: str
    exported: bool | None
    permission: str
    process: str
    authorities: str
    actions: tuple[str, ...]
    categories: tuple[str, ...]
    data_schemes: tuple[str, ...]
    data_hosts: tuple[str, ...]


@dataclass(frozen=True)
class APKManifestReport:
    source: str
    package: str
    version_name: str
    version_code: str
    min_sdk: str
    target_sdk: str
    permissions: tuple[str, ...]
    custom_permissions: tuple[str, ...]
    components: tuple[APKComponentRecord, ...]
    warnings: tuple[str, ...]


class APKComponentInspector:
    MAX_MANIFEST_TEXT = 4 * 1024 * 1024
    MAX_APK_SIZE = 2 * 1024 * 1024 * 1024
    COMPONENT_TAGS = {
        "activity": "Activity",
        "activity-alias": "Activity alias",
        "service": "Service",
        "receiver": "Broadcast receiver",
        "provider": "Content provider",
    }
    SENSITIVE_PERMISSION_HINTS = (
        "READ_SMS", "RECEIVE_SMS", "SEND_SMS", "READ_CONTACTS", "WRITE_CONTACTS",
        "READ_CALL_LOG", "WRITE_CALL_LOG", "RECORD_AUDIO", "CAMERA",
        "ACCESS_FINE_LOCATION", "ACCESS_BACKGROUND_LOCATION", "READ_PHONE_STATE",
        "REQUEST_INSTALL_PACKAGES", "SYSTEM_ALERT_WINDOW", "MANAGE_EXTERNAL_STORAGE",
        "QUERY_ALL_PACKAGES", "BIND_ACCESSIBILITY_SERVICE",
    )

    def __init__(self, runner: Callable | None = None, which: Callable | None = None):
        self._runner = runner or subprocess.run
        self._which = which or shutil.which

    def find_apkanalyzer(self, sdk_root: str | Path | None = None) -> str | None:
        found = self._which("apkanalyzer")
        if found:
            return str(found)
        if sdk_root:
            root = Path(sdk_root).expanduser()
            bin_dirs: list[Path] = []
            latest = root / "cmdline-tools" / "latest" / "bin"
            if latest.is_dir():
                bin_dirs.append(latest)
            cmdline = root / "cmdline-tools"
            if cmdline.is_dir():
                bin_dirs.extend(sorted((p / "bin" for p in cmdline.iterdir() if p.is_dir()), reverse=True))
            names = ("apkanalyzer.bat", "apkanalyzer.cmd", "apkanalyzer.exe", "apkanalyzer") if os.name == "nt" else ("apkanalyzer",)
            for directory in bin_dirs:
                for name in names:
                    candidate = directory / name
                    if candidate.is_file():
                        return str(candidate.resolve())
        return None

    @staticmethod
    def _command(executable: str, apk_path: Path) -> list[str]:
        args = [str(executable), "manifest", "print", str(apk_path)]
        if os.name == "nt" and Path(executable).suffix.casefold() in {".bat", ".cmd"}:
            command_line = subprocess.list2cmdline(args)
            return [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/s", "/c", command_line]
        return args

    def _read_apk_manifest(self, apk_path: Path, apkanalyzer_path: str | None) -> str:
        executable = apkanalyzer_path or self.find_apkanalyzer()
        if not executable:
            raise APKComponentInspectorError(
                "Pro APK je potřeba Android SDK apkanalyzer. Nainstaluj Android SDK Command-line Tools "
                "nebo otevři samostatný AndroidManifest.xml."
            )
        try:
            proc = self._runner(
                self._command(executable, apk_path), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=40,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise APKComponentInspectorError("Čtení manifestu APK překročilo 40 sekund.") from exc
        except OSError as exc:
            raise APKComponentInspectorError(f"apkanalyzer nelze spustit: {exc}") from exc
        output = (proc.stdout or "").strip()
        if proc.returncode != 0:
            error = (proc.stderr or output or "apkanalyzer skončil chybou.").strip()
            raise APKComponentInspectorError(error[:4000])
        if not output or len(output.encode("utf-8", errors="replace")) > self.MAX_MANIFEST_TEXT:
            raise APKComponentInspectorError("Výstup manifestu je prázdný nebo překračuje 4 MiB.")
        return output

    @classmethod
    def inspect(cls, source_path: str | Path, apkanalyzer_path: str | None = None,
                runner: Callable | None = None, which: Callable | None = None) -> APKManifestReport:
        instance = cls(runner=runner, which=which)
        path = Path(source_path).expanduser().resolve()
        if not path.is_file():
            raise APKComponentInspectorError("Vybraný soubor neexistuje.")
        if path.suffix.casefold() == ".apk":
            size = path.stat().st_size
            if size <= 0 or size > cls.MAX_APK_SIZE:
                raise APKComponentInspectorError("APK je prázdné nebo překračuje limit 2 GiB.")
            manifest_text = instance._read_apk_manifest(path, apkanalyzer_path)
        elif path.suffix.casefold() == ".xml":
            try:
                if path.stat().st_size > cls.MAX_MANIFEST_TEXT:
                    raise APKComponentInspectorError("AndroidManifest.xml překračuje limit 4 MiB.")
                manifest_text = path.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError as exc:
                raise APKComponentInspectorError("XML manifest není platný text UTF-8. Pro APK použij apkanalyzer.") from exc
            except OSError as exc:
                raise APKComponentInspectorError(f"Manifest nelze přečíst: {exc}") from exc
        else:
            raise APKComponentInspectorError("Vyber APK soubor nebo samostatný AndroidManifest.xml.")
        return cls.parse_manifest(manifest_text, source=str(path))

    @classmethod
    def parse_manifest(cls, manifest_text: str, source: str = "AndroidManifest.xml") -> APKManifestReport:
        if not manifest_text or len(manifest_text.encode("utf-8", errors="replace")) > cls.MAX_MANIFEST_TEXT:
            raise APKComponentInspectorError("Manifest je prázdný nebo překračuje limit 4 MiB.")
        try:
            root = ET.fromstring(manifest_text)
        except ET.ParseError as exc:
            raise APKComponentInspectorError(f"AndroidManifest.xml není platné XML: {exc}") from exc
        if root.tag != "manifest":
            raise APKComponentInspectorError("Kořenový element XML není <manifest>.")
        package = root.attrib.get("package", "Neznámý")
        version_name = root.attrib.get(ANDROID + "versionName", "Neuvedeno")
        version_code = root.attrib.get(ANDROID + "versionCode", "Neuvedeno")
        uses_sdk = root.find("uses-sdk")
        min_sdk = uses_sdk.attrib.get(ANDROID + "minSdkVersion", "Neuvedeno") if uses_sdk is not None else "Neuvedeno"
        target_sdk = uses_sdk.attrib.get(ANDROID + "targetSdkVersion", "Neuvedeno") if uses_sdk is not None else "Neuvedeno"
        permissions: list[str] = []
        for child in list(root):
            if child.tag in {"uses-permission", "uses-permission-sdk-23", "uses-permission-sdk-m"}:
                name = child.attrib.get(ANDROID + "name", "")
                if name and name not in permissions:
                    permissions.append(name)
        custom_permissions = tuple(
            child.attrib.get(ANDROID + "name", "")
            for child in list(root)
            if child.tag == "permission" and child.attrib.get(ANDROID + "name")
        )
        app = root.find("application")
        components: list[APKComponentRecord] = []
        warnings: list[str] = []
        if app is None:
            warnings.append("Manifest neobsahuje element application.")
        else:
            for child in list(app):
                kind = cls.COMPONENT_TAGS.get(child.tag)
                if not kind:
                    continue
                raw_exported = child.attrib.get(ANDROID + "exported")
                exported = None if raw_exported is None else raw_exported.casefold() == "true"
                actions: list[str] = []
                categories: list[str] = []
                schemes: list[str] = []
                hosts: list[str] = []
                has_filter = False
                for intent_filter in child.findall("intent-filter"):
                    has_filter = True
                    for node in intent_filter.findall("action"):
                        value = node.attrib.get(ANDROID + "name", "")
                        if value and value not in actions:
                            actions.append(value)
                    for node in intent_filter.findall("category"):
                        value = node.attrib.get(ANDROID + "name", "")
                        if value and value not in categories:
                            categories.append(value)
                    for node in intent_filter.findall("data"):
                        scheme = node.attrib.get(ANDROID + "scheme", "")
                        host = node.attrib.get(ANDROID + "host", "")
                        if scheme and scheme not in schemes:
                            schemes.append(scheme)
                        if host and host not in hosts:
                            hosts.append(host)
                name = child.attrib.get(ANDROID + "name", "Neznámý komponent")
                permission = child.attrib.get(ANDROID + "permission", "")
                authorities = child.attrib.get(ANDROID + "authorities", "")
                if raw_exported is None and has_filter:
                    warnings.append(
                        f"{kind} {name}: má intent-filter, ale chybí android:exported. "
                        "U targetSdk 31+ může instalace vyžadovat explicitní hodnotu."
                    )
                if exported is True and not permission:
                    warnings.append(
                        f"{kind} {name}: komponent je exportovaný bez komponentového permission. "
                        "Ověř, zda je veřejný vstup záměrný a zda kontroluje volajícího."
                    )
                if child.tag == "provider" and exported is True and not permission:
                    warnings.append(
                        f"Content provider {name}: zkontroluj readPermission/writePermission a authorities; "
                        "exportovaný provider může zveřejnit data."
                    )
                components.append(APKComponentRecord(
                    kind=kind,
                    name=name,
                    exported=exported,
                    permission=permission,
                    process=child.attrib.get(ANDROID + "process", ""),
                    authorities=authorities,
                    actions=tuple(actions),
                    categories=tuple(categories),
                    data_schemes=tuple(schemes),
                    data_hosts=tuple(hosts),
                ))
        for permission in permissions:
            tail = permission.rsplit(".", 1)[-1]
            if tail in cls.SENSITIVE_PERMISSION_HINTS:
                warnings.append(f"Deklarované oprávnění {permission}: zkontroluj, zda odpovídá účelu aplikace.")
        if package == "Neznámý":
            warnings.append("Chybí package identifikátor.")
        if not components:
            warnings.append("Manifest neobsahuje rozpoznané activity/service/receiver/provider komponenty.")
        return APKManifestReport(
            source=source,
            package=package,
            version_name=version_name,
            version_code=version_code,
            min_sdk=min_sdk,
            target_sdk=target_sdk,
            permissions=tuple(permissions),
            custom_permissions=custom_permissions,
            components=tuple(components),
            warnings=tuple(warnings),
        )
