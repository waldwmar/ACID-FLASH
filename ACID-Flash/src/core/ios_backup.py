"""Read-only inspection and selective export of local Apple MobileSync backups.

Encrypted backups may be unpacked with an owner-supplied password through the
optional GPL-3.0 pyiosbackup package. No guessing, lock bypass or source changes
are intended.
"""
from __future__ import annotations

import csv
import hashlib
import plistlib
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote


_FILE_ID_RE = re.compile(r"^[0-9a-fA-F]{40}$")


class IOSBackupError(RuntimeError):
    pass


@dataclass(frozen=True)
class IOSBackupMetadata:
    path: str
    device_name: str
    product_type: str
    product_version: str
    last_backup_date: str
    encrypted: bool
    file_count: int | None
    message: str = ""


@dataclass(frozen=True)
class IOSBackupFileRecord:
    file_id: str
    domain: str
    relative_path: str
    flags: int
    size: int | None = None


class IOSBackupManager:
    """Inspect an Apple MobileSync backup without writing to the source backup."""

    @staticmethod
    def default_backup_locations() -> tuple[Path, ...]:
        import os
        home = Path.home()
        appdata = Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
        return (
            appdata / "Apple Computer" / "MobileSync" / "Backup",
            home / "Apple" / "MobileSync" / "Backup",
        )

    def discover_backups(self) -> list[IOSBackupMetadata]:
        """Find valid Apple MobileSync backups in common local OS locations."""
        candidates: list[tuple[float, IOSBackupMetadata]] = []
        visited: set[Path] = set()
        for location in self.default_backup_locations():
            root = Path(location).expanduser()
            if not root.is_dir() or root.is_symlink():
                continue
            try:
                children = list(root.iterdir())
            except OSError:
                continue
            for child in children:
                try:
                    resolved = child.resolve(strict=True)
                    if child.is_symlink() or not resolved.is_dir() or resolved in visited:
                        continue
                    visited.add(resolved)
                    metadata = self.inspect_backup(resolved)
                    modified = resolved.stat().st_mtime
                    candidates.append((modified, metadata))
                except (OSError, IOSBackupError):
                    # Ignore unrelated folders, incomplete copies and malformed backups.
                    continue
        candidates.sort(key=lambda item: item[0], reverse=True)
        return [metadata for _modified, metadata in candidates]

    @staticmethod
    def _read_plist(path: Path) -> dict:
        if not path.is_file():
            raise IOSBackupError(f"V záloze chybí {path.name}.")
        try:
            value = plistlib.loads(path.read_bytes())
        except (OSError, plistlib.InvalidFileException, ValueError) as exc:
            raise IOSBackupError(f"Soubor {path.name} nelze načíst: {exc}") from exc
        if not isinstance(value, dict):
            raise IOSBackupError(f"Soubor {path.name} nemá očekávaný slovníkový formát.")
        return value

    @staticmethod
    def _display(value) -> str:
        if value is None:
            return "Nezjištěno"
        if hasattr(value, "isoformat"):
            try:
                return value.astimezone().isoformat(timespec="seconds")
            except (ValueError, OSError):
                return str(value)
        if isinstance(value, bytes):
            return value.hex()
        return str(value)

    @staticmethod
    def _manifest_db_path(root: Path) -> Path:
        candidates = (root / "Manifest.db", root / "Manifest.db-wal")
        if candidates[0].is_file():
            return candidates[0]
        raise IOSBackupError("V záloze chybí Manifest.db. Starší formát Manifest.mbdb zatím není podporován.")

    @staticmethod
    def _readonly_connection(path: Path) -> sqlite3.Connection:
        uri = "file:" + quote(path.resolve().as_posix(), safe="/:") + "?mode=ro"
        try:
            connection = sqlite3.connect(uri, uri=True, timeout=10)
            connection.execute("PRAGMA query_only=ON")
            connection.enable_load_extension(False)
            return connection
        except sqlite3.Error as exc:
            raise IOSBackupError(f"Manifest.db nelze otevřít pouze pro čtení: {exc}") from exc

    @staticmethod
    def _metadata_size(blob) -> int | None:
        if not isinstance(blob, (bytes, bytearray)) or not blob:
            return None
        try:
            payload = plistlib.loads(bytes(blob))
        except (plistlib.InvalidFileException, ValueError, TypeError):
            return None

        def find_size(value, depth: int = 0) -> int | None:
            if depth > 12:
                return None
            if isinstance(value, dict):
                for key in ("Size", "size"):
                    candidate = value.get(key)
                    if isinstance(candidate, int) and candidate >= 0:
                        return candidate
                for child in value.values():
                    result = find_size(child, depth + 1)
                    if result is not None:
                        return result
            elif isinstance(value, (list, tuple)):
                for child in value:
                    result = find_size(child, depth + 1)
                    if result is not None:
                        return result
            return None

        return find_size(payload)

    def inspect_backup(self, backup_directory: str | Path) -> IOSBackupMetadata:
        root = Path(backup_directory).expanduser().resolve()
        if not root.is_dir():
            raise IOSBackupError("Vybraná cesta není složka zálohy.")
        info = self._read_plist(root / "Info.plist")
        manifest = self._read_plist(root / "Manifest.plist")
        encrypted = bool(manifest.get("IsEncrypted", False))
        product = info.get("Product Type") or info.get("ProductType")
        device_name = info.get("Device Name") or info.get("Display Name")
        version = info.get("Product Version") or info.get("ProductVersion")
        date = info.get("Last Backup Date") or manifest.get("Date")
        count: int | None = None
        message = (
            "Šifrovaná záloha: pro rozbalení je potřeba správné heslo a volitelný modul pyiosbackup."
            if encrypted else "Nešifrovaná záloha: index lze prohlížet a exportovat vybrané soubory."
        )
        if not encrypted:
            db_path = self._manifest_db_path(root)
            connection = self._readonly_connection(db_path)
            try:
                count = int(connection.execute("SELECT COUNT(*) FROM Files WHERE flags = 1").fetchone()[0])
            except sqlite3.Error as exc:
                raise IOSBackupError(f"Tabulku Files v Manifest.db nelze přečíst: {exc}") from exc
            finally:
                connection.close()
        return IOSBackupMetadata(
            path=str(root),
            device_name=self._display(device_name),
            product_type=self._display(product),
            product_version=self._display(version),
            last_backup_date=self._display(date),
            encrypted=encrypted,
            file_count=count,
            message=message,
        )

    def decrypt_encrypted_backup(
        self, backup_directory: str | Path, password: str, output_directory: str | Path
    ) -> str:
        """Decrypt an Apple MobileSync backup using its known user password.

        The optional pyiosbackup package performs the Apple backup keybag and
        per-file decryption. No password guessing, keychain extraction or
        device-lock bypass is attempted. pyiosbackup is GPL-3.0 and is therefore
        an optional external integration, not bundled by default.
        """
        import shutil

        if not isinstance(password, str) or not password:
            raise IOSBackupError("Heslo zálohy nesmí být prázdné.")
        source = Path(backup_directory).expanduser().resolve()
        metadata = self.inspect_backup(source)
        if not metadata.encrypted:
            raise IOSBackupError("Vybraná záloha není označena jako šifrovaná.")
        target = Path(output_directory).expanduser().absolute()
        if target.exists() or target.is_symlink():
            raise IOSBackupError("Cílová složka již existuje. Přepsání je zablokováno.")
        if target == source or source in target.parents:
            raise IOSBackupError("Výstupní složka nesmí být uvnitř původní zálohy.")
        if not target.parent.is_dir():
            raise IOSBackupError("Nadřazená výstupní složka neexistuje.")
        try:
            from pyiosbackup import Backup
        except ImportError as exc:
            raise IOSBackupError(
                "Pro dešifrování šifrované iTunes zálohy je potřeba volitelný modul "
                "pyiosbackup. Instalace: python -m pip install pyiosbackup. "
                "Modul má licenci GPL-3.0 a není součástí výchozí instalace ACID FLASH."
            ) from exc
        try:
            backup = Backup.from_path(str(source), password)
            backup.unback(str(target))
            if not target.is_dir():
                raise IOSBackupError("Dešifrovací knihovna nedokončila export do cílové složky.")
            return str(target)
        except IOSBackupError:
            shutil.rmtree(target, ignore_errors=True)
            raise
        except Exception as exc:
            shutil.rmtree(target, ignore_errors=True)
            message = str(exc) or exc.__class__.__name__
            raise IOSBackupError(
                "Dešifrování selhalo. Zkontroluj heslo zálohy a její úplnost. "
                f"Detail: {message}"
            ) from exc

    def list_files(self, backup_directory: str | Path, limit: int = 50000) -> list[IOSBackupFileRecord]:
        if not 1 <= limit <= 200000:
            raise IOSBackupError("Limit záznamů musí být v rozsahu 1 až 200 000.")
        root = Path(backup_directory).expanduser().resolve()
        metadata = self.inspect_backup(root)
        if metadata.encrypted:
            raise IOSBackupError("Tato záloha je šifrovaná. ACID FLASH ji neumí bez platného dešifrovacího postupu prohlížet.")
        connection = self._readonly_connection(self._manifest_db_path(root))
        try:
            rows = connection.execute(
                "SELECT fileID, domain, relativePath, flags, file FROM Files "
                "WHERE flags = 1 ORDER BY domain, relativePath LIMIT ?",
                (limit,),
            ).fetchall()
        except sqlite3.Error as exc:
            raise IOSBackupError(f"Index souborů nelze načíst: {exc}") from exc
        finally:
            connection.close()

        records: list[IOSBackupFileRecord] = []
        for file_id, domain, relative_path, flags, file_blob in rows:
            file_id = str(file_id or "")
            relative_path = str(relative_path or "")
            domain = str(domain or "")
            if not _FILE_ID_RE.fullmatch(file_id):
                continue
            if not relative_path or relative_path.startswith(("/", "\\")) or "\x00" in relative_path:
                continue
            parts = relative_path.replace("\\", "/").split("/")
            if any(part in ("", ".", "..") for part in parts):
                continue
            # Newer Apple backups key payload files by SHA-1(domain-relativePath).
            expected_id = hashlib.sha1(f"{domain}-{relative_path}".encode("utf-8")).hexdigest()
            if expected_id.casefold() != file_id.casefold():
                continue
            records.append(IOSBackupFileRecord(
                file_id=file_id,
                domain=domain,
                relative_path=relative_path,
                flags=int(flags or 0),
                size=self._metadata_size(file_blob),
            ))
        return records

    def export_index_csv(
        self,
        backup_directory: str | Path,
        output_file: str | Path,
        records: list[IOSBackupFileRecord] | None = None,
    ) -> int:
        selected = records if records is not None else self.list_files(backup_directory)
        target = Path(output_file).expanduser()
        if target.exists() or target.is_symlink():
            raise IOSBackupError("Cílový CSV soubor již existuje. Přepsání je zablokováno.")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("x", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["file_id", "domain", "relative_path", "flags", "size"])
            for item in selected:
                writer.writerow([item.file_id, item.domain, item.relative_path, item.flags,
                                 "" if item.size is None else item.size])
        return len(selected)

    def export_file(
        self,
        backup_directory: str | Path,
        record: IOSBackupFileRecord,
        output_file: str | Path,
    ) -> tuple[str, int, str]:
        root = Path(backup_directory).expanduser().resolve()
        metadata = self.inspect_backup(root)
        if metadata.encrypted:
            raise IOSBackupError("Ze šifrované zálohy nelze bez hesla exportovat obsah.")
        if not _FILE_ID_RE.fullmatch(record.file_id or ""):
            raise IOSBackupError("Neplatný identifikátor souboru v indexu.")
        # Re-check the record against the read-only database to prevent caller-supplied paths.
        valid = self.list_files(root)
        trusted = next((item for item in valid if item.file_id == record.file_id), None)
        if trusted is None or trusted.domain != record.domain or trusted.relative_path != record.relative_path:
            raise IOSBackupError("Vybraný záznam neodpovídá indexu této zálohy.")

        source_candidates = (root / trusted.file_id[:2] / trusted.file_id, root / trusted.file_id)
        source = next((path for path in source_candidates if path.is_file()), None)
        if source is None:
            raise IOSBackupError("Datový soubor v záloze nebyl nalezen. Záloha může být neúplná.")
        if source.is_symlink() or not source.resolve().is_relative_to(root):
            raise IOSBackupError("Datový soubor vede přes symbolický odkaz mimo složku zálohy.")
        target = Path(output_file).expanduser()
        if target.exists() or target.is_symlink():
            raise IOSBackupError("Cílový soubor již existuje. Přepsání je zablokováno.")
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256()
        total = 0
        try:
            with source.open("rb") as src, target.open("xb") as dst:
                for block in iter(lambda: src.read(1024 * 1024), b""):
                    dst.write(block)
                    digest.update(block)
                    total += len(block)
        except OSError as exc:
            try:
                target.unlink(missing_ok=True)
            except OSError:
                pass
            raise IOSBackupError(f"Export souboru selhal: {exc}") from exc
        return str(target), total, digest.hexdigest()
