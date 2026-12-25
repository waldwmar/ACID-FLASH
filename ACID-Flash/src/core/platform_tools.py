"""Local Android SDK Platform-Tools archive manager.

Downloads are deliberately user-initiated in a browser so the user can review
Google's license terms. This module imports a locally downloaded official ZIP.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


OFFICIAL_RELEASES_URL = "https://developer.android.com/tools/releases/platform-tools"
MAX_ARCHIVE_BYTES = 250 * 1024 * 1024
MAX_FILE_BYTES = 100 * 1024 * 1024


@dataclass
class PlatformToolsStatus:
    directory: str
    adb_path: str | None
    fastboot_path: str | None
    adb_version: str
    fastboot_version: str
    ready: bool
    message: str


class PlatformToolsManager:
    """Validate and safely install a downloaded platform-tools ZIP locally."""

    def __init__(self, install_dir: str | Path | None = None) -> None:
        if install_dir is None:
            base = os.environ.get("LOCALAPPDATA")
            root = Path(base) if base else Path.home() / ".local" / "share"
            install_dir = root / "ACIDFlash" / "platform-tools"
        self.install_dir = Path(install_dir).expanduser()

    @staticmethod
    def _run_version(executable: Path, args: list[str]) -> str:
        try:
            proc = subprocess.run(
                [str(executable), *args], capture_output=True, text=True,
                errors="replace", timeout=8,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            combined = "\n".join(x.strip() for x in (proc.stdout, proc.stderr) if x and x.strip())
            return next((line.strip() for line in combined.splitlines() if line.strip()),
                        "Dostupné" if proc.returncode == 0 else "Chyba")
        except (OSError, subprocess.TimeoutExpired) as exc:
            return f"Chyba: {exc}"

    def status(self) -> PlatformToolsStatus:
        adb = self.install_dir / ("adb.exe" if os.name == "nt" else "adb")
        fastboot = self.install_dir / ("fastboot.exe" if os.name == "nt" else "fastboot")
        adb_path = str(adb.resolve()) if adb.is_file() else None
        fastboot_path = str(fastboot.resolve()) if fastboot.is_file() else None
        adb_version = self._run_version(adb, ["version"]) if adb_path else "Nenalezeno"
        fastboot_version = self._run_version(fastboot, ["--version"]) if fastboot_path else "Nenalezeno"
        ready = bool(adb_path and fastboot_path)
        if ready:
            message = "ADB i Fastboot jsou nainstalované."
        elif adb_path or fastboot_path:
            message = "Instalace je neúplná: chybí ADB nebo Fastboot."
        else:
            message = "Platform Tools zatím nejsou v instalační složce."
        return PlatformToolsStatus(str(self.install_dir), adb_path, fastboot_path,
                                   adb_version, fastboot_version, ready, message)

    def import_archive(self, archive_path: str | Path) -> PlatformToolsStatus:
        """Install the platform-tools folder from a ZIP, with path/size checks."""
        archive_path = Path(archive_path).expanduser()
        if not archive_path.is_file():
            raise FileNotFoundError(f"ZIP archiv nebyl nalezen: {archive_path}")
        if not zipfile.is_zipfile(archive_path):
            raise ValueError("Vybraný soubor není platný ZIP archiv.")

        self.install_dir.parent.mkdir(parents=True, exist_ok=True)
        staging_parent = self.install_dir.parent
        backup_dir = staging_parent / (self.install_dir.name + ".previous")

        with tempfile.TemporaryDirectory(prefix="acid-platform-tools-", dir=staging_parent) as temp:
            stage_root = Path(temp)
            staged_tools = stage_root / "platform-tools"
            staged_tools.mkdir()
            total_size = 0
            found: set[str] = set()

            with zipfile.ZipFile(archive_path) as archive:
                for info in archive.infolist():
                    if info.is_dir():
                        continue
                    pure = PurePosixPath(info.filename.replace("\\", "/"))
                    if pure.is_absolute() or ".." in pure.parts or any(":" in part for part in pure.parts):
                        raise ValueError(f"Archiv obsahuje nebezpečnou cestu: {info.filename}")
                    if not pure.parts or pure.parts[0].lower() != "platform-tools":
                        continue
                    if len(pure.parts) < 2:
                        continue
                    if info.file_size > MAX_FILE_BYTES:
                        raise ValueError(f"Soubor v archivu překračuje limit 100 MB: {info.filename}")
                    total_size += info.file_size
                    if total_size > MAX_ARCHIVE_BYTES:
                        raise ValueError("Rozbalený archiv překračuje limit 250 MB.")
                    # No symlinks or special files from an untrusted archive.
                    unix_mode = (info.external_attr >> 16) & 0xFFFF
                    if unix_mode and (unix_mode & 0o170000) not in (0, 0o100000, 0o040000):
                        raise ValueError(f"Archiv obsahuje nepovolený speciální soubor: {info.filename}")
                    relative = Path(*pure.parts[1:])
                    destination = staged_tools / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(info, "r") as source, destination.open("wb") as target:
                        shutil.copyfileobj(source, target)
                    if relative.name.lower() in ("adb.exe", "fastboot.exe", "adb", "fastboot") and len(relative.parts) == 1:
                        found.add(relative.name.lower())

            adb_name = "adb.exe" if os.name == "nt" else "adb"
            fastboot_name = "fastboot.exe" if os.name == "nt" else "fastboot"
            if adb_name.lower() not in found or fastboot_name.lower() not in found:
                raise ValueError("ZIP neobsahuje adb a fastboot v kořenové složce platform-tools.")

            # Test that both extracted executables can actually start before replacing.
            if os.name == "nt":
                for executable, args in ((staged_tools / adb_name, ["version"]),
                                         (staged_tools / fastboot_name, ["--version"])):
                    try:
                        subprocess.run([str(executable), *args], capture_output=True,
                                       timeout=8, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    except (OSError, subprocess.TimeoutExpired) as exc:
                        raise ValueError(f"Nástroj nelze spustit ({executable.name}): {exc}") from exc

            if backup_dir.exists():
                shutil.rmtree(backup_dir)
            had_install = self.install_dir.exists()
            if had_install:
                self.install_dir.rename(backup_dir)
            try:
                staged_tools.rename(self.install_dir)
            except OSError:
                if had_install and backup_dir.exists() and not self.install_dir.exists():
                    backup_dir.rename(self.install_dir)
                raise
            if backup_dir.exists():
                shutil.rmtree(backup_dir)

        return self.status()
