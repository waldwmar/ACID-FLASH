"""Guarded Android Recovery ADB Sideload package inspection and execution."""
from __future__ import annotations

import re
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path


_SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
MAX_ARCHIVE_ENTRIES = 20_000
MAX_METADATA_BYTES = 2 * 1024 * 1024


class SideloadError(ValueError):
    """Invalid package or unsafe sideload precondition."""


@dataclass(frozen=True)
class SideloadReport:
    path: str
    size: int
    entries: int
    has_payload: bool
    has_recovery_installer: bool
    has_android_metadata: bool
    package_type: str
    notes: tuple[str, ...]


@dataclass(frozen=True)
class SideloadResult:
    returncode: int | None
    output: str
    timed_out: bool = False


class SideloadManager:
    """Inspects OTA/update ZIPs without extracting them, then invokes fixed ADB sideload."""

    INSTALLER_MARKERS = {
        "meta-inf/com/google/android/update-binary",
        "meta-inf/com/google/android/updater-script",
        "meta-inf/com/android/metadata",
    }

    def inspect(self, source: str | Path) -> SideloadReport:
        path = Path(source).expanduser()
        if not path.is_file():
            raise SideloadError("Vybraný ZIP soubor neexistuje.")
        if path.suffix.casefold() != ".zip":
            raise SideloadError("ADB Sideload přijímá ZIP balíčky, nikoli IMG, 7Z ani TAR.")
        size = path.stat().st_size
        if size <= 0:
            raise SideloadError("ZIP balíček je prázdný.")

        try:
            with zipfile.ZipFile(path, "r") as archive:
                infos = archive.infolist()
                if not infos:
                    raise SideloadError("ZIP archiv neobsahuje žádné položky.")
                if len(infos) > MAX_ARCHIVE_ENTRIES:
                    raise SideloadError(f"Archiv překračuje limit {MAX_ARCHIVE_ENTRIES} položek.")
                if any(info.flag_bits & 0x1 for info in infos):
                    raise SideloadError("Šifrované ZIP položky nejsou podporovány.")

                names = [info.filename.replace("\\", "/").casefold() for info in infos if not info.is_dir()]
                payload_names = [name for name in names if name == "payload.bin" or name.endswith("/payload.bin")]
                if len(payload_names) > 1:
                    raise SideloadError("Archiv obsahuje více payload.bin; cílový payload není jednoznačný.")

                metadata_present = any(name.endswith("meta-inf/com/android/metadata") for name in names)
                installer_present = any(
                    name.endswith("meta-inf/com/google/android/update-binary")
                    or name.endswith("meta-inf/com/google/android/updater-script")
                    for name in names
                )
                payload_present = bool(payload_names)
                if not (payload_present or metadata_present or installer_present):
                    raise SideloadError(
                        "Nebyly nalezeny známé OTA/Recovery značky (payload.bin, Android metadata nebo recovery installer)."
                    )

                # Read only small known metadata to validate their CRC and expose useful package hints.
                notes: list[str] = []
                metadata_entries = [
                    info for info in infos
                    if not info.is_dir() and (
                        info.filename.casefold().endswith("meta-inf/com/android/metadata")
                        or info.filename.casefold().endswith("android-info.txt")
                    )
                ]
                for info in metadata_entries:
                    if info.file_size > MAX_METADATA_BYTES:
                        notes.append(f"Metadata {info.filename} přesahují limit pro náhled; obsah nebyl načten.")
                        continue
                    try:
                        data = archive.read(info)
                    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
                        raise SideloadError(f"Metadata {info.filename} jsou poškozená: {exc}") from exc
                    if info.filename.casefold().endswith("meta-inf/com/android/metadata"):
                        for line in data.decode("utf-8", errors="replace").splitlines():
                            if line.startswith(("ota-type=", "pre-device=", "post-build=", "post-build-incremental=")):
                                notes.append(line[:240])

                if payload_present:
                    package_type = "OTA ZIP s payload.bin"
                elif installer_present:
                    package_type = "Recovery update ZIP"
                else:
                    package_type = "Android OTA ZIP s metadata"
                notes.append("Kontrola přečetla ZIP katalog a vybraná metadata; úplný obsah ani kryptografický podpis nebyly ověřeny.")
                return SideloadReport(
                    path=str(path.resolve()), size=size, entries=len(infos),
                    has_payload=payload_present, has_recovery_installer=installer_present,
                    has_android_metadata=metadata_present, package_type=package_type,
                    notes=tuple(notes),
                )
        except zipfile.BadZipFile as exc:
            raise SideloadError(f"Soubor není platný ZIP archiv: {exc}") from exc
        except OSError as exc:
            raise SideloadError(f"ZIP archiv nelze přečíst: {exc}") from exc

    def sideload(
        self,
        adb_path: str | Path,
        serial: str,
        package: str | Path,
        timeout: int = 1800,
    ) -> SideloadResult:
        adb = Path(adb_path).expanduser()
        if not adb.is_file():
            raise SideloadError("ADB executable nebyl nalezen.")
        if not _SERIAL_RE.fullmatch(serial or ""):
            raise SideloadError("Neplatné sériové číslo zařízení.")
        report = self.inspect(package)
        command = [str(adb.resolve()), "-s", serial, "sideload", report.path]
        try:
            proc = subprocess.Popen(
                command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            try:
                output, _ = proc.communicate(timeout=timeout)
                return SideloadResult(proc.returncode, output or "")
            except subprocess.TimeoutExpired:
                proc.kill()
                output, _ = proc.communicate()
                return SideloadResult(None, output or "", timed_out=True)
        except OSError as exc:
            raise SideloadError(f"ADB Sideload se nepodařilo spustit: {exc}") from exc
