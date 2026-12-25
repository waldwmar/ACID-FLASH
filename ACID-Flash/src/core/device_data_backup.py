"""Safe backup and restore for Android shared user storage via authorized ADB.

This module deliberately does not access app-private data, account databases,
credentials, protected partitions, deleted files, or device security controls.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from typing import Iterable

from src.core.adb_file_manager import ADBFileError, ADBFileManager


MANIFEST_NAME = "acid-flash-data-backup.json"
MANIFEST_FORMAT = "acid-flash-shared-storage-backup"
MANIFEST_VERSION = 1

# Fixed allow-list only. Do not accept arbitrary device paths from a manifest/UI.
BACKUP_FOLDERS: dict[str, str] = {
    "DCIM": "/sdcard/DCIM",
    "Pictures": "/sdcard/Pictures",
    "Movies": "/sdcard/Movies",
    "Music": "/sdcard/Music",
    "Download": "/sdcard/Download",
    "Documents": "/sdcard/Documents",
    "Recordings": "/sdcard/Recordings",
    "Ringtones": "/sdcard/Ringtones",
    # Public user-shared media only. These profiles never touch the app's private databases.
    "WhatsApp média (novější Android)": "/sdcard/Android/media/com.whatsapp/WhatsApp/Media",
    "WhatsApp média (starší Android)": "/sdcard/WhatsApp/Media",
    "WhatsApp Business média (novější Android)": "/sdcard/Android/media/com.whatsapp.w4b/WhatsApp Business/Media",
    "WhatsApp Business média (starší Android)": "/sdcard/WhatsApp Business/Media",
}
_SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")


class DeviceDataBackupError(RuntimeError):
    """Raised when a shared-storage backup or restore cannot be safely run."""


@dataclass(frozen=True)
class FolderBackupResult:
    name: str
    remote_path: str
    status: str
    files: int = 0
    bytes: int = 0
    detail: str = ""


@dataclass(frozen=True)
class DataBackupReport:
    backup_directory: str
    manifest_path: str
    folders: tuple[FolderBackupResult, ...]
    files: int
    bytes: int


@dataclass(frozen=True)
class FileRestoreResult:
    remote_path: str
    status: str
    detail: str = ""


@dataclass(frozen=True)
class DataRestoreReport:
    manifest_path: str
    original_serial: str
    target_serial: str
    results: tuple[FileRestoreResult, ...]

    @property
    def restored(self) -> int:
        return sum(item.status == "restored" for item in self.results)

    @property
    def skipped(self) -> int:
        return sum(item.status == "skipped" for item in self.results)

    @property
    def failed(self) -> int:
        return sum(item.status == "failed" for item in self.results)


@dataclass(frozen=True)
class DeviceTransferReport:
    source_serial: str
    target_serial: str
    backup: DataBackupReport
    restore: DataRestoreReport

    @property
    def transferred(self) -> int:
        return self.restore.restored

    @property
    def skipped(self) -> int:
        return self.restore.skipped

    @property
    def failed(self) -> int:
        return self.restore.failed




@dataclass(frozen=True)
class EncryptedDataBackupReport:
    vault_file: str
    source_serial: str
    files: int
    bytes: int
    folders: tuple[FolderBackupResult, ...] = ()


@dataclass(frozen=True)
class EncryptedDataRestoreReport:
    vault_file: str
    original_serial: str
    target_serial: str
    results: tuple[FileRestoreResult, ...]

    @property
    def restored(self) -> int:
        return sum(item.status == "restored" for item in self.results)

    @property
    def skipped(self) -> int:
        return sum(item.status == "skipped" for item in self.results)

    @property
    def failed(self) -> int:
        return sum(item.status == "failed" for item in self.results)


@dataclass(frozen=True)
class EncryptedDeviceTransferReport:
    source_serial: str
    target_serial: str
    vault_file: str
    files: int
    bytes: int
    results: tuple[FileRestoreResult, ...]

    @property
    def transferred(self) -> int:
        return sum(item.status == "restored" for item in self.results)

    @property
    def skipped(self) -> int:
        return sum(item.status == "skipped" for item in self.results)

    @property
    def failed(self) -> int:
        return sum(item.status == "failed" for item in self.results)


class DeviceDataBackupManager:
    """Copy user-accessible shared Android folders to/from a manifest backup."""

    def __init__(self, adb_path: str | None = None, file_manager: ADBFileManager | None = None) -> None:
        self.file_manager = file_manager or ADBFileManager(adb_path)
        if file_manager is not None and adb_path:
            self.file_manager.adb_path = adb_path

    @staticmethod
    def _validate_serial(serial: str) -> str:
        if not _SERIAL_RE.fullmatch(serial or ""):
            raise DeviceDataBackupError("Neplatné sériové číslo zařízení.")
        return serial

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    @staticmethod
    def _safe_folder_names(folder_names: Iterable[str]) -> list[str]:
        selected = list(dict.fromkeys(folder_names))
        if not selected:
            raise DeviceDataBackupError("Vyber alespoň jednu složku k záloze.")
        unknown = [name for name in selected if name not in BACKUP_FOLDERS]
        if unknown:
            raise DeviceDataBackupError(f"Nepodporované složky: {', '.join(unknown)}")
        return selected

    @staticmethod
    def inspect_manifest(manifest_path: str | Path) -> dict:
        path = Path(manifest_path).expanduser().resolve()
        if not path.is_file() or path.name != MANIFEST_NAME:
            raise DeviceDataBackupError(f"Soubor zálohy musí být {MANIFEST_NAME}.")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise DeviceDataBackupError(f"Manifest nelze načíst: {exc}") from exc
        if not isinstance(data, dict) or data.get("format") != MANIFEST_FORMAT or data.get("version") != MANIFEST_VERSION:
            raise DeviceDataBackupError("Neznámý nebo nepodporovaný formát zálohy.")
        if not isinstance(data.get("entries"), list) or not isinstance(data.get("folders"), list):
            raise DeviceDataBackupError("Manifest neobsahuje platný seznam souborů a složek.")
        return data

    def backup_shared_data(
        self,
        serial: str,
        destination_directory: str | Path,
        folder_names: Iterable[str],
    ) -> DataBackupReport:
        serial = self._validate_serial(serial)
        selected = self._safe_folder_names(folder_names)
        destination = Path(destination_directory).expanduser().resolve()
        if not destination.is_dir():
            raise DeviceDataBackupError("Cílová složka v počítači neexistuje.")

        safe_serial = re.sub(r"[^A-Za-z0-9._-]+", "_", serial)[:64] or "device"
        timestamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
        backup_root = destination / f"ACID-FLASH-backup_{safe_serial}_{timestamp}"
        suffix = 1
        while backup_root.exists():
            backup_root = destination / f"ACID-FLASH-backup_{safe_serial}_{timestamp}_{suffix}"
            suffix += 1
        backup_root.mkdir(parents=False, exist_ok=False)

        results: list[FolderBackupResult] = []
        for name in selected:
            remote = BACKUP_FOLDERS[name]
            local_folder = backup_root / name
            try:
                # Probe through the same shared-storage path guard as the file manager.
                self.file_manager.list_directory(serial, remote)
            except ADBFileError as exc:
                results.append(FolderBackupResult(name, remote, "unavailable", detail=str(exc)))
                continue
            try:
                local_folder.mkdir(parents=True, exist_ok=True)
                self.file_manager.pull(serial, remote, backup_root, timeout=3600)
                # ADB pull creates the named remote directory below backup_root.
                copied_folder = backup_root / Path(remote).name
                if copied_folder != local_folder and copied_folder.exists():
                    # Media profile paths all end in "Media"; rename the pulled folder to
                    # its stable manifest category before processing the next profile.
                    if local_folder.exists() and not any(local_folder.iterdir()):
                        local_folder.rmdir()
                    if local_folder.exists():
                        raise ADBFileError(f"Lokální cílová složka už existuje: {local_folder}")
                    copied_folder.rename(local_folder)
                elif not copied_folder.exists():
                    # Some ADB versions copy contents directly when the target exists.
                    copied_folder = local_folder
                file_entries = self._folder_inventory(backup_root, name)
                folder_bytes = sum(item["size"] for item in file_entries)
                results.append(FolderBackupResult(name, remote, "ok" if file_entries else "empty",
                                                   len(file_entries), folder_bytes))
            except (ADBFileError, OSError) as exc:
                results.append(FolderBackupResult(name, remote, "failed", detail=str(exc)))

        entries: list[dict] = []
        for name in selected:
            entries.extend(self._folder_inventory(backup_root, name))
        manifest = {
            "format": MANIFEST_FORMAT,
            "version": MANIFEST_VERSION,
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "device": {"serial": serial},
            "scope": "Android shared user storage only",
            "private_app_data_included": False,
            "accounts_or_credentials_included": False,
            "deleted_file_recovery": False,
            "folders": [
                {"name": item.name, "remote_path": item.remote_path, "status": item.status,
                 "files": item.files, "bytes": item.bytes, "detail": item.detail}
                for item in results
            ],
            "entries": entries,
        }
        manifest_path = backup_root / MANIFEST_NAME
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        return DataBackupReport(
            str(backup_root), str(manifest_path), tuple(results), len(entries),
            sum(item["size"] for item in entries),
        )

    @staticmethod
    def _folder_inventory(backup_root: Path, folder_name: str) -> list[dict]:
        folder = backup_root / folder_name
        if not folder.exists() or not folder.is_dir():
            return []
        root = backup_root.resolve()
        entries: list[dict] = []
        for path in sorted(folder.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            resolved = path.resolve()
            if not resolved.is_relative_to(root):
                continue
            relative = path.relative_to(folder).as_posix()
            if not relative or relative.startswith("/") or ".." in PurePosixPath(relative).parts:
                continue
            entries.append({
                "category": folder_name,
                "relative_path": relative,
                "size": path.stat().st_size,
                "sha256": DeviceDataBackupManager._sha256(path),
            })
        return entries

    def _ensure_remote_directory(self, serial: str, remote_path: str) -> None:
        normalized = self.file_manager.normalize_remote_path(remote_path)
        from pathlib import PurePosixPath
        parts = PurePosixPath(normalized).parts
        current = PurePosixPath("/")
        for part in parts:
            if part == "/":
                continue
            current = current / part
            current_text = str(current)
            out, err, code = self.file_manager._shell(serial, "test", "-d", current_text)
            if code == 0:
                continue
            if code != 1:
                raise DeviceDataBackupError((out + "\n" + err).strip() or f"Nelze ověřit složku {current_text}.")
            self.file_manager.make_directory(serial, current_text)

    def transfer_shared_data(
        self,
        source_serial: str,
        target_serial: str,
        staging_directory: str | Path,
        folder_names: Iterable[str],
    ) -> DeviceTransferReport:
        """Copy allow-listed shared folders between two authorized ADB devices.

        The computer is used as a staging point: the source is backed up into a
        normal ACID FLASH manifest, then that manifest is restored to the target.
        The complete intermediate backup is retained for audit/retry purposes.
        """
        source = self._validate_serial(source_serial)
        target = self._validate_serial(target_serial)
        if source == target:
            raise DeviceDataBackupError("Zdrojové a cílové zařízení musí být různá.")
        staging = Path(staging_directory).expanduser().resolve()
        if not staging.is_dir():
            raise DeviceDataBackupError("Mezisložka v počítači neexistuje.")
        selected = self._safe_folder_names(folder_names)
        backup = self.backup_shared_data(source, staging, selected)
        restore = self.restore_shared_data(target, backup.manifest_path)
        return DeviceTransferReport(source, target, backup, restore)

    def backup_shared_data_encrypted(
        self, serial: str, output_file: str | Path, folder_names: Iterable[str], password: str
    ) -> EncryptedDataBackupReport:
        """Create a password-protected backup without retaining plaintext on disk."""
        from src.core.encrypted_data import SecureVaultManager

        SecureVaultManager.validate_password(password)
        serial = self._validate_serial(serial)
        selected = self._safe_folder_names(folder_names)
        target = Path(output_file).expanduser().absolute()
        if target.suffix.lower() != ".acidvault":
            raise DeviceDataBackupError("Šifrovaná záloha musí mít příponu .acidvault.")
        if target.exists() or target.is_symlink():
            raise DeviceDataBackupError("Cílový ACID VAULT již existuje. Přepsání je zablokováno.")
        if not target.parent.is_dir():
            raise DeviceDataBackupError("Cílová složka ACID VAULT neexistuje.")
        with TemporaryDirectory(prefix="acid-device-backup-") as temporary:
            backup = self.backup_shared_data(serial, temporary, selected)
            SecureVaultManager().create_vault(backup.backup_directory, target, password)
            return EncryptedDataBackupReport(
                vault_file=str(target), source_serial=serial, files=backup.files, bytes=backup.bytes,
                folders=backup.folders,
            )

    def restore_shared_data_encrypted(
        self, serial: str, vault_file: str | Path, password: str
    ) -> EncryptedDataRestoreReport:
        """Restore an encrypted shared-storage backup after authenticated decryption."""
        from src.core.encrypted_data import SecureVaultManager

        serial = self._validate_serial(serial)
        vault_path = Path(vault_file).expanduser().resolve()
        if not vault_path.is_file() or vault_path.suffix.lower() != ".acidvault":
            raise DeviceDataBackupError("Vybraný soubor není platný ACID VAULT.")
        with TemporaryDirectory(prefix="acid-device-restore-") as temporary:
            extracted = Path(temporary) / "decrypted-backup"
            SecureVaultManager().extract_vault(vault_path, extracted, password)
            manifest_path = extracted / MANIFEST_NAME
            data = self.inspect_manifest(manifest_path)
            original_serial = str((data.get("device") or {}).get("serial") or "Neznámé")
            report = self.restore_shared_data(serial, manifest_path)
            return EncryptedDataRestoreReport(
                vault_file=str(vault_path), original_serial=original_serial,
                target_serial=serial, results=report.results,
            )

    def transfer_shared_data_encrypted(
        self, source_serial: str, target_serial: str, output_file: str | Path,
        folder_names: Iterable[str], password: str,
    ) -> EncryptedDeviceTransferReport:
        """Transfer shared data through an encrypted on-disk staging vault."""
        from src.core.encrypted_data import SecureVaultManager

        SecureVaultManager.validate_password(password)
        source = self._validate_serial(source_serial)
        target = self._validate_serial(target_serial)
        if source == target:
            raise DeviceDataBackupError("Zdrojové a cílové zařízení musí být různá.")
        selected = self._safe_folder_names(folder_names)
        vault_path = Path(output_file).expanduser().absolute()
        if vault_path.suffix.lower() != ".acidvault":
            raise DeviceDataBackupError("Šifrovaná mezizáloha musí mít příponu .acidvault.")
        if vault_path.exists() or vault_path.is_symlink():
            raise DeviceDataBackupError("Cílový ACID VAULT již existuje. Přepsání je zablokováno.")
        if not vault_path.parent.is_dir():
            raise DeviceDataBackupError("Cílová složka ACID VAULT neexistuje.")

        vault_manager = SecureVaultManager()
        with TemporaryDirectory(prefix="acid-device-transfer-source-") as source_temp:
            backup = self.backup_shared_data(source, source_temp, selected)
            vault_manager.create_vault(backup.backup_directory, vault_path, password)
        # Decrypt only into a separate temporary working folder for the restore.
        # The retained staging artifact remains encrypted at rest.
        with TemporaryDirectory(prefix="acid-device-transfer-target-") as target_temp:
            extracted = Path(target_temp) / "decrypted-backup"
            vault_manager.extract_vault(vault_path, extracted, password)
            manifest_path = extracted / MANIFEST_NAME
            self.inspect_manifest(manifest_path)
            restore = self.restore_shared_data(target, manifest_path)
            return EncryptedDeviceTransferReport(
                source_serial=source, target_serial=target, vault_file=str(vault_path),
                files=backup.files, bytes=backup.bytes, results=restore.results,
            )

    def restore_shared_data(self, serial: str, manifest_path: str | Path) -> DataRestoreReport:
        serial = self._validate_serial(serial)
        manifest_file = Path(manifest_path).expanduser().resolve()
        manifest = self.inspect_manifest(manifest_file)
        backup_root = manifest_file.parent.resolve()
        original_serial = str((manifest.get("device") or {}).get("serial") or "Neznámé")
        results: list[FileRestoreResult] = []
        seen: set[str] = set()

        for entry in manifest["entries"]:
            try:
                if not isinstance(entry, dict):
                    raise DeviceDataBackupError("Neplatná položka manifestu.")
                category = entry.get("category")
                relative = entry.get("relative_path")
                expected_hash = entry.get("sha256")
                if category not in BACKUP_FOLDERS or not isinstance(relative, str):
                    raise DeviceDataBackupError("Neplatná kategorie nebo cesta.")
                rel_path = PurePosixPath(relative)
                invalid_windows_chars = set('<>:"|?*')
                reserved_windows_names = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
                if (
                    rel_path.is_absolute()
                    or not rel_path.parts
                    or relative != rel_path.as_posix()
                    or any(
                        part in ("", ".", "..")
                        or "\\" in part
                        or "\x00" in part
                        or any(char in invalid_windows_chars for char in part)
                        or part.endswith((".", " "))
                        or part.split(".", 1)[0].upper() in reserved_windows_names
                        for part in rel_path.parts
                    )
                ):
                    raise DeviceDataBackupError("Relativní cesta v manifestu není bezpečná pro Windows / Android sdílené úložiště.")
                if not isinstance(expected_hash, str) or not _HASH_RE.fullmatch(expected_hash):
                    raise DeviceDataBackupError("Neplatný SHA-256 v manifestu.")
                key = f"{category}/{relative}"
                if key in seen:
                    raise DeviceDataBackupError("Duplicitní položka v manifestu.")
                seen.add(key)
                local_file = (backup_root / category).joinpath(*rel_path.parts)
                resolved = local_file.resolve(strict=True)
                if not resolved.is_relative_to(backup_root) or not resolved.is_file() or local_file.is_symlink():
                    raise DeviceDataBackupError("Zdrojový soubor chybí nebo vede mimo složku zálohy.")
                actual_hash = self._sha256(resolved)
                if actual_hash != expected_hash:
                    raise DeviceDataBackupError("Kontrola SHA-256 selhala. Soubor nebyl obnoven.")
                remote_folder = PurePosixPath(BACKUP_FOLDERS[category]).joinpath(*rel_path.parts[:-1])
                remote_file = str(remote_folder / rel_path.name)
                self._ensure_remote_directory(serial, str(remote_folder))
                self.file_manager.push(serial, resolved, str(remote_folder), timeout=1800)
                results.append(FileRestoreResult(remote_file, "restored"))
            except FileExistsError:
                label = str(entry.get("relative_path", "")) if isinstance(entry, dict) else "neplatná položka"
                results.append(FileRestoreResult(label, "failed", "Zdrojový soubor chybí."))
            except (DeviceDataBackupError, ADBFileError, OSError) as exc:
                text = str(exc)
                status = "skipped" if "existuje" in text.casefold() or "overwrite" in text.casefold() else "failed"
                label = str(entry.get("relative_path", "")) if isinstance(entry, dict) else "neplatná položka"
                results.append(FileRestoreResult(label, status, text))

        return DataRestoreReport(str(manifest_file), original_serial, serial, tuple(results))
