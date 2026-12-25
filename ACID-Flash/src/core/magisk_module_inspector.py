"""Read-only inspector and ADB staging helper for Magisk module ZIPs.

Module scripts are never extracted or executed by this class. The operator
installs a reviewed ZIP from the Magisk app on the phone.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Callable


class MagiskModuleError(RuntimeError):
    pass


@dataclass(frozen=True)
class MagiskModuleReport:
    path: str
    sha256: str
    size: int
    module_id: str
    name: str
    version: str
    version_code: str
    author: str
    description: str
    min_magisk_version: str
    scripts: tuple[str, ...]
    warnings: tuple[str, ...]
    entries: int


class MagiskModuleInspector:
    MAX_ARCHIVE_SIZE = 2 * 1024 * 1024 * 1024
    MAX_UNCOMPRESSED_SIZE = 4 * 1024 * 1024 * 1024
    MAX_ENTRIES = 3000
    MAX_PROP_SIZE = 32 * 1024
    MAX_SCRIPT_SIZE = 512 * 1024
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    ID_RE = re.compile(r"[A-Za-z0-9._-]{1,128}\Z")
    MODULE_SCRIPT_NAMES = (
        "customize.sh", "install.sh", "post-fs-data.sh", "service.sh",
        "uninstall.sh", "action.sh", "boot-completed.sh",
    )
    RISK_PATTERNS = (
        ("síťové stahování", re.compile(r"\b(curl|wget|busybox\s+wget)\b", re.I)),
        ("zápis surových blokových zařízení", re.compile(r"\bdd\s+if=|\b(flash_image|nandwrite|mtd\s+write)\b", re.I)),
        ("formátování / mazání dat", re.compile(r"\b(mkfs\.|newfs\b|wipefs\b|format\s+userdata|rm\s+-rf\s+/data)\b", re.I)),
        ("změny oddílů / boot image", re.compile(r"\b(fastboot\s+flash|lpunpack|lpmake|avbctl|vbmeta)\b", re.I)),
        ("změny systémových vlastností / SELinux", re.compile(r"\b(resetprop|setprop|magiskpolicy|sepolicy-inject)\b", re.I)),
        ("připojování systémových cest", re.compile(r"\b(mount|umount|overlayfs)\b", re.I)),
        ("úprava síťových pravidel", re.compile(r"\b(iptables|ip6tables|nft)\b", re.I)),
        ("příkazové spouštění jako root", re.compile(r"\bsu\s+-c\b|\bmagisk\s+--daemon\b", re.I)),
    )

    def __init__(self, adb_path: str | None = None, runner: Callable | None = None):
        self.adb_path = adb_path
        self._runner = runner or subprocess.run

    @staticmethod
    def sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    @staticmethod
    def _safe_member(name: str) -> bool:
        normalized = name.replace("\\", "/")
        path = PurePosixPath(normalized)
        return not (
            normalized.startswith("/")
            or re.match(r"^[A-Za-z]:", normalized)
            or any(part in {"..", ""} for part in path.parts if part != ".")
        )

    @staticmethod
    def _parse_prop(text: str) -> dict[str, str]:
        result: dict[str, str] = {}
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", key):
                result[key] = value.strip()
        return result

    @classmethod
    def inspect(cls, archive_path: str | Path) -> MagiskModuleReport:
        path = Path(archive_path).expanduser().resolve()
        if not path.is_file() or path.suffix.casefold() != ".zip":
            raise MagiskModuleError("Vyber existující Magisk modul ve formátu ZIP.")
        size = path.stat().st_size
        if size <= 0 or size > cls.MAX_ARCHIVE_SIZE:
            raise MagiskModuleError("ZIP je prázdný nebo překračuje bezpečný limit 2 GiB.")
        try:
            with zipfile.ZipFile(path, "r") as archive:
                infos = archive.infolist()
                if not infos or len(infos) > cls.MAX_ENTRIES:
                    raise MagiskModuleError(f"ZIP obsahuje neplatný počet položek: {len(infos)}.")
                total = sum(info.file_size for info in infos)
                if total > cls.MAX_UNCOMPRESSED_SIZE:
                    raise MagiskModuleError("Rozbalený obsah ZIPu překračuje limit 4 GiB.")
                for info in infos:
                    if not cls._safe_member(info.filename):
                        raise MagiskModuleError(f"Nebezpečná cesta v ZIPu: {info.filename}")
                    # Reject symlinks. Magisk modules should not need archive-level links.
                    mode = (info.external_attr >> 16) & 0xFFFF
                    if (mode & 0o170000) == 0o120000:
                        raise MagiskModuleError(f"ZIP obsahuje symbolický odkaz: {info.filename}")
                prop_info = next((i for i in infos if i.filename == "module.prop"), None)
                if prop_info is None:
                    raise MagiskModuleError("V kořeni ZIPu chybí povinný soubor module.prop.")
                if prop_info.file_size > cls.MAX_PROP_SIZE:
                    raise MagiskModuleError("module.prop je neobvykle velký.")
                props = cls._parse_prop(archive.read(prop_info).decode("utf-8-sig", "replace"))
                module_id = props.get("id", "")
                if not cls.ID_RE.fullmatch(module_id):
                    raise MagiskModuleError("module.prop neobsahuje platné ID modulu.")
                script_infos = [
                    info for info in infos
                    if PurePosixPath(info.filename).parent == PurePosixPath(".")
                    and PurePosixPath(info.filename).name in cls.MODULE_SCRIPT_NAMES
                    and not info.is_dir()
                ]
                warnings: list[str] = []
                for info in script_infos:
                    if info.file_size > cls.MAX_SCRIPT_SIZE:
                        warnings.append(f"{info.filename}: obsah skriptu přesahuje 512 KiB; automatická analýza přeskočena.")
                        continue
                    content = archive.read(info).decode("utf-8", "replace")
                    for label, pattern in cls.RISK_PATTERNS:
                        if pattern.search(content):
                            warnings.append(f"{info.filename}: nalezen vzor pro {label}; ručně zkontroluj kontext.")
                if not script_infos:
                    warnings.append("ZIP neobsahuje žádný standardní instalační skript. Ověř kompatibilitu modulu s Magiskem.")
                if not props.get("name") or not props.get("version"):
                    warnings.append("module.prop neobsahuje name nebo version.")
                if any("META-INF/com/google/android/update-binary" in i.filename for i in infos):
                    warnings.append("ZIP obsahuje legacy update-binary. Kompatibilita s aktuálním Magiskem není zaručena.")
                return MagiskModuleReport(
                    path=str(path), sha256=cls.sha256(path), size=size,
                    module_id=module_id,
                    name=props.get("name", "Neznámý modul"),
                    version=props.get("version", "Neznámá"),
                    version_code=props.get("versionCode", "Neznámý"),
                    author=props.get("author", "Neznámý"),
                    description=props.get("description", ""),
                    min_magisk_version=props.get("minMagiskVersion", "Neuvedeno"),
                    scripts=tuple(info.filename for info in script_infos),
                    warnings=tuple(warnings),
                    entries=len(infos),
                )
        except zipfile.BadZipFile as exc:
            raise MagiskModuleError("Soubor není platný ZIP archiv.") from exc
        except OSError as exc:
            raise MagiskModuleError(f"ZIP nelze přečíst: {exc}") from exc

    @classmethod
    def stage_to_device(cls, adb_path: str | None, serial: str, archive_path: str | Path,
                        runner: Callable | None = None) -> str:
        serial = str(serial or "").strip()
        if not cls.SERIAL_RE.fullmatch(serial):
            raise MagiskModuleError("Neplatné sériové číslo zařízení.")
        if not adb_path:
            raise MagiskModuleError("ADB nebylo nalezeno.")
        report = cls.inspect(archive_path)
        path = Path(report.path)
        safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", path.name)[:120]
        if not safe_name.casefold().endswith(".zip"):
            safe_name += ".zip"
        remote_dir = "/sdcard/Download/ACID-FLASH-Magisk"
        remote_path = f"{remote_dir}/{safe_name}"
        call = runner or subprocess.run
        commands = [
            [adb_path, "-s", serial, "get-state"],
            [adb_path, "-s", serial, "shell", "mkdir", "-p", remote_dir],
            [adb_path, "-s", serial, "push", str(path), remote_path],
        ]
        for command in commands:
            try:
                proc = call(command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                            timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except subprocess.TimeoutExpired as exc:
                raise MagiskModuleError("Přenos modulu překročil časový limit.") from exc
            except OSError as exc:
                raise MagiskModuleError(f"ADB nelze spustit: {exc}") from exc
            output = "\n".join(x.strip() for x in (proc.stdout or "", proc.stderr or "") if x and x.strip())
            if proc.returncode != 0:
                if command[-1] == "get-state" and any(token in output.casefold() for token in ("unauthorized", "offline", "no devices")):
                    raise MagiskModuleError("Zařízení není autorizováno nebo není online v ADB.")
                raise MagiskModuleError(output or "ADB odmítlo připravení modulu.")
            if command[-1] == "get-state" and (proc.stdout or "").strip().casefold() != "device":
                raise MagiskModuleError("Zařízení není autorizováno nebo není online v ADB.")
        return remote_path
