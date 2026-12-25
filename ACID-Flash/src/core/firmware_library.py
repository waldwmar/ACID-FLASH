"""Read-only local firmware catalogue with streaming SHA-256 fingerprints."""
from __future__ import annotations

import csv
import hashlib
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path


class FirmwareLibraryError(RuntimeError):
    pass


@dataclass(frozen=True)
class FirmwareRecord:
    name: str
    path: str
    file_type: str
    size: int
    modified_utc: str
    sha256: str


class FirmwareLibrary:
    """Indexes firmware files in a chosen local folder without moving or modifying them."""

    MAX_FILES = 5000
    HASH_CHUNK_SIZE = 4 * 1024 * 1024
    EXCLUDED_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules"}

    @staticmethod
    def _type(path: Path) -> str | None:
        name = path.name.casefold()
        suffix = path.suffix.casefold()
        if name == "payload.bin":
            return "OTA payload"
        if name.endswith(".tar.gz") or suffix == ".tgz":
            return "TAR.GZ firmware archive"
        return {
            ".zip": "ZIP firmware archive",
            ".7z": "7Z firmware archive",
            ".tar": "TAR firmware archive",
            ".img": "Android partition image",
        }.get(suffix)

    def scan(self, folder: str | Path) -> tuple[list[FirmwareRecord], int]:
        root = Path(folder).expanduser()
        if not root.is_dir():
            raise FirmwareLibraryError("Vybraná složka neexistuje nebo není adresář.")
        root = root.resolve()
        records: list[FirmwareRecord] = []
        skipped = 0
        for current, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = [name for name in dirs if name.casefold() not in self.EXCLUDED_DIRS
                       and not (Path(current) / name).is_symlink()]
            for name in files:
                path = Path(current) / name
                file_type = self._type(path)
                if not file_type:
                    continue
                if len(records) >= self.MAX_FILES:
                    raise FirmwareLibraryError(f"Katalog překročil limit {self.MAX_FILES} souborů.")
                try:
                    if path.is_symlink() or not path.is_file():
                        skipped += 1
                        continue
                    stat = path.stat()
                    digest = hashlib.sha256()
                    with path.open("rb") as handle:
                        for chunk in iter(lambda: handle.read(self.HASH_CHUNK_SIZE), b""):
                            digest.update(chunk)
                    modified = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(timespec="seconds")
                    records.append(FirmwareRecord(
                        name=path.name, path=str(path.resolve()), file_type=file_type,
                        size=stat.st_size, modified_utc=modified, sha256=digest.hexdigest(),
                    ))
                except OSError:
                    skipped += 1
        records.sort(key=lambda item: (item.file_type.casefold(), item.name.casefold(), item.path.casefold()))
        return records, skipped

    @staticmethod
    def _csv_safe(value: str) -> str:
        # Avoid spreadsheet formula execution when a catalogue is opened in office software.
        stripped = value.lstrip(" \t\r\n")
        return "'" + value if stripped.startswith(("=", "+", "-", "@", "\t", "\r")) else value

    @staticmethod
    def export_csv(records: list[FirmwareRecord], target: str | Path) -> str:
        path = Path(target).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["name", "path", "file_type", "size", "modified_utc", "sha256"])
            writer.writeheader()
            for record in records:
                row = asdict(record)
                for key in ("name", "path", "file_type", "modified_utc"):
                    row[key] = FirmwareLibrary._csv_safe(str(row[key]))
                writer.writerow(row)
        return str(path.resolve())
