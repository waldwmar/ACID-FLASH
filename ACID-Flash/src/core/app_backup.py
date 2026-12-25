"""Export installed Android package lists and back up readable APK files via ADB."""
from __future__ import annotations

import csv
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from src.core.adb_file_manager import ADBFileError, ADBFileManager

_PACKAGE_RE = re.compile(r"^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$")


class AppBackupError(RuntimeError):
    pass


@dataclass(frozen=True)
class BackupItem:
    package: str
    remote_path: str
    local_path: str
    status: str
    detail: str = ""


class AppBackupManager:
    def __init__(self, adb_path: str | None = None) -> None:
        self.adb_path = adb_path

    def _adb(self) -> str:
        import shutil
        candidate = Path(self.adb_path).expanduser() if self.adb_path else None
        if candidate and candidate.is_file():
            return str(candidate.resolve())
        found = shutil.which("adb")
        if found:
            return str(Path(found).resolve())
        raise AppBackupError("ADB nebylo nalezeno. Nastav Platform Tools v Nastavení.")

    @staticmethod
    def _run(args: list[str], timeout: int = 60) -> tuple[str, str, int | None]:
        try:
            proc = subprocess.run(
                args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return proc.stdout or "", proc.stderr or "", proc.returncode
        except subprocess.TimeoutExpired:
            return "", f"Příkaz překročil časový limit ({timeout} s).", None
        except OSError as exc:
            return "", str(exc), None

    @staticmethod
    def _validate(serial: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", serial or ""):
            raise AppBackupError("Neplatné sériové číslo zařízení.")

    def list_packages(self, serial: str, third_party_only: bool = True) -> list[str]:
        self._validate(serial)
        args = [self._adb(), "-s", serial, "shell", "pm", "list", "packages"]
        if third_party_only:
            args.append("-3")
        out, err, code = self._run(args, timeout=90)
        if code != 0:
            raise AppBackupError((out + "\n" + err).strip() or f"pm list packages selhalo (kód {code}).")
        packages = set()
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("package:"):
                package = line.partition(":")[2].strip()
                if _PACKAGE_RE.fullmatch(package):
                    packages.add(package)
        return sorted(packages, key=str.casefold)

    def export_package_list(self, serial: str, output_file: str | Path, third_party_only: bool = False) -> list[str]:
        packages = self.list_packages(serial, third_party_only=third_party_only)
        target = Path(output_file).expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["serial", "package", "category"])
            for package in packages:
                writer.writerow([serial, package, "third-party" if third_party_only else "all"])
        return packages

    def backup_apks(self, serial: str, output_directory: str | Path, third_party_only: bool = True) -> list[BackupItem]:
        self._validate(serial)
        root = Path(output_directory).expanduser()
        root.mkdir(parents=True, exist_ok=True)
        packages = self.list_packages(serial, third_party_only=third_party_only)
        if not packages:
            return []
        results: list[BackupItem] = []
        for package in packages:
            out, err, code = self._run(
                [self._adb(), "-s", serial, "shell", "pm", "path", package], timeout=60
            )
            if code != 0:
                results.append(BackupItem(package, "", "", "failed", (out + err).strip()))
                continue
            remote_paths = [line.partition(":")[2].strip() for line in out.splitlines() if line.startswith("package:")]
            remote_paths = [path for path in remote_paths if path.startswith("/") and ".." not in Path(path).parts]
            if not remote_paths:
                results.append(BackupItem(package, "", "", "unavailable", "pm path nevrátil čitelnou APK cestu."))
                continue
            package_dir = root / package
            package_dir.mkdir(parents=True, exist_ok=True)
            for index, remote in enumerate(remote_paths):
                base = Path(remote).name or f"split-{index}.apk"
                destination = package_dir / base
                if destination.exists():
                    destination = package_dir / f"{destination.stem}-{index}{destination.suffix}"
                pull_out, pull_err, pull_code = self._run(
                    [self._adb(), "-s", serial, "pull", remote, str(destination.resolve())], timeout=1800
                )
                success = pull_code == 0 and destination.is_file()
                results.append(BackupItem(
                    package, remote, str(destination) if success else "",
                    "ok" if success else "failed", (pull_out + "\n" + pull_err).strip(),
                ))
        manifest = root / "backup-manifest.csv"
        with manifest.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["package", "remote_apk", "local_file", "status", "detail"])
            for item in results:
                writer.writerow([item.package, item.remote_path, item.local_path, item.status, item.detail])
        return results
