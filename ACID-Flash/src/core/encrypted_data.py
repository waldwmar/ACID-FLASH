"""Password-protected archives and authenticated ACID VAULT backups.

The vault format uses scrypt + AES-256-GCM. Passwords are never persisted.
Extraction is fail-closed: untrusted paths, links, special files, oversized
archives and overwrites are rejected before files are made visible.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import stat
import struct
import tarfile
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO


MAGIC = b"ACIDVAULT\x01"
HEADER_LIMIT = 4096
CHUNK_SIZE = 1024 * 1024
MAX_FILES = 100_000
MAX_UNPACKED_BYTES = 20 * 1024 * 1024 * 1024
SCRYPT_N = 1 << 15
SCRYPT_R = 8
SCRYPT_P = 1


class EncryptedDataError(RuntimeError):
    """Invalid archive, missing dependency, password or unsafe destination."""


@dataclass(frozen=True)
class EncryptedArchiveReport:
    path: str
    entries: int
    encrypted_entries: int
    total_uncompressed_bytes: int
    format: str


@dataclass(frozen=True)
class VaultReport:
    path: str
    files: int
    total_bytes: int
    encrypted: bool = True
    cipher: str = "AES-256-GCM"
    kdf: str = "scrypt"


def _crypto_modules():
    try:
        from cryptography.exceptions import InvalidTag
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    except ImportError as exc:  # pragma: no cover - depends on deployment
        raise EncryptedDataError(
            "Chybí knihovna cryptography. Nainstaluj závislost z requirements.txt."
        ) from exc
    return InvalidTag, Cipher, algorithms, modes


def _password_bytes(password: str) -> bytes:
    if not isinstance(password, str) or not password:
        raise EncryptedDataError("Heslo nesmí být prázdné.")
    try:
        encoded = password.encode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise EncryptedDataError("Heslo obsahuje nepodporované znaky.") from exc
    if len(encoded) < 10:
        raise EncryptedDataError("Pro nový ACID VAULT použij alespoň 10 znaků hesla.")
    if len(encoded) > 1024:
        raise EncryptedDataError("Heslo je příliš dlouhé.")
    return encoded


def _derive_key(password: bytes, salt: bytes) -> bytes:
    try:
        return hashlib.scrypt(
            password, salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P,
            dklen=32, maxmem=128 * 1024 * 1024,
        )
    except (ValueError, MemoryError) as exc:
        raise EncryptedDataError(f"Odvození šifrovacího klíče selhalo: {exc}") from exc


def _safe_relative_path(name: str) -> PurePosixPath:
    if not isinstance(name, str) or not name or "\x00" in name:
        raise EncryptedDataError("Archiv obsahuje prázdnou nebo neplatnou cestu.")
    normalized = name.replace("\\", "/")
    if normalized.startswith("/") or normalized.startswith("//"):
        raise EncryptedDataError(f"Absolutní cesta v archivu je zakázána: {name!r}")
    parts = normalized.rstrip("/").split("/")
    if not parts or any(part in ("", ".", "..") for part in parts):
        raise EncryptedDataError(f"Nebezpečná cesta v archivu: {name!r}")
    reserved = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
    for part in parts:
        if ":" in part or part.endswith((".", " ")) or part.split(".", 1)[0].upper() in reserved:
            raise EncryptedDataError(f"Cesta obsahuje neplatný název pro Windows: {name!r}")
    if parts[0].startswith("~"):
        raise EncryptedDataError(f"Cesta s domovským kořenem je zakázána: {name!r}")
    return PurePosixPath(*parts)


def _within(root: Path, candidate: Path) -> bool:
    try:
        candidate.resolve(strict=False).relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False


class _EncryptingWriter:
    def __init__(self, output: BinaryIO, encryptor):
        self.output = output
        self.encryptor = encryptor

    def write(self, data: bytes) -> int:
        encrypted = self.encryptor.update(data)
        if encrypted:
            self.output.write(encrypted)
        return len(data)

    def flush(self) -> None:
        self.output.flush()


class SecureVaultManager:
    """Create and restore single-file, authenticated encrypted backup vaults."""

    @staticmethod
    def validate_password(password: str) -> None:
        """Validate a new ACID VAULT passphrase before starting a long backup."""
        _password_bytes(password)

    def create_vault(
        self,
        source_directory: str | Path,
        output_file: str | Path,
        password: str,
    ) -> VaultReport:
        _InvalidTag, Cipher, algorithms, modes = _crypto_modules()
        secret = _password_bytes(password)
        source = Path(source_directory).expanduser().resolve()
        target = Path(output_file).expanduser().absolute()
        if not source.is_dir() or source.is_symlink():
            raise EncryptedDataError("Zdroj musí být existující složka bez odkazu na jinou cestu.")
        if target.exists() or target.is_symlink():
            raise EncryptedDataError("Cílový soubor již existuje. Přepsání je zablokováno.")
        if not target.parent.is_dir():
            raise EncryptedDataError("Cílová složka neexistuje.")

        salt = secrets.token_bytes(16)
        nonce = secrets.token_bytes(12)
        header = {
            "version": 1,
            "cipher": "AES-256-GCM",
            "kdf": "scrypt",
            "n": SCRYPT_N,
            "r": SCRYPT_R,
            "p": SCRYPT_P,
            "salt": salt.hex(),
            "nonce": nonce.hex(),
        }
        header_bytes = json.dumps(header, sort_keys=True, separators=(",", ":")).encode("utf-8")
        key = _derive_key(secret, salt)
        encryptor = Cipher(algorithms.AES(key), modes.GCM(nonce)).encryptor()
        encryptor.authenticate_additional_data(MAGIC + struct.pack(">I", len(header_bytes)) + header_bytes)

        fd, temporary_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".part", dir=target.parent)
        total_bytes = 0
        file_count = 0
        try:
            with os.fdopen(fd, "wb") as raw:
                raw.write(MAGIC)
                raw.write(struct.pack(">I", len(header_bytes)))
                raw.write(header_bytes)
                writer = _EncryptingWriter(raw, encryptor)
                with tarfile.open(fileobj=writer, mode="w|") as archive:
                    for current, dirs, files in os.walk(source, followlinks=False):
                        current_path = Path(current)
                        dirs[:] = sorted(
                            name for name in dirs
                            if not (current_path / name).is_symlink()
                        )
                        for name in sorted(files):
                            file_path = current_path / name
                            if file_path.is_symlink() or not file_path.is_file():
                                continue
                            resolved = file_path.resolve(strict=True)
                            if not _within(source, resolved):
                                continue
                            size = file_path.stat().st_size
                            file_count += 1
                            total_bytes += size
                            if file_count > MAX_FILES:
                                raise EncryptedDataError(f"Zdroj překračuje limit {MAX_FILES} souborů.")
                            if total_bytes > MAX_UNPACKED_BYTES:
                                raise EncryptedDataError("Zdroj překračuje limit 20 GiB.")
                            relative_name = file_path.relative_to(source).as_posix()
                            _safe_relative_path(relative_name)
                            archive.add(file_path, arcname=relative_name, recursive=False)
                final = encryptor.finalize()
                if final:
                    raw.write(final)
                raw.write(encryptor.tag)
                raw.flush()
                os.fsync(raw.fileno())
            os.replace(temporary_name, target)
        except Exception:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
            raise
        return VaultReport(str(target), file_count, total_bytes)

    @staticmethod
    def inspect_vault(vault_file: str | Path) -> dict:
        path = Path(vault_file).expanduser().resolve()
        try:
            with path.open("rb") as stream:
                if stream.read(len(MAGIC)) != MAGIC:
                    raise EncryptedDataError("Soubor není platný ACID VAULT.")
                raw_len = stream.read(4)
                if len(raw_len) != 4:
                    raise EncryptedDataError("Hlavička ACID VAULT je poškozená.")
                header_len = struct.unpack(">I", raw_len)[0]
                if not 1 <= header_len <= HEADER_LIMIT:
                    raise EncryptedDataError("Délka hlavičky ACID VAULT je neplatná.")
                header_bytes = stream.read(header_len)
                header = json.loads(header_bytes.decode("utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise EncryptedDataError(f"ACID VAULT nelze přečíst: {exc}") from exc
        if (
            header.get("version") != 1 or header.get("cipher") != "AES-256-GCM"
            or header.get("kdf") != "scrypt" or header.get("n") != SCRYPT_N
            or header.get("r") != SCRYPT_R or header.get("p") != SCRYPT_P
        ):
            raise EncryptedDataError("Nepodporovaná nebo neplatná hlavička ACID VAULT.")
        try:
            salt, nonce = bytes.fromhex(header["salt"]), bytes.fromhex(header["nonce"])
        except (KeyError, ValueError, TypeError) as exc:
            raise EncryptedDataError("Salt nebo nonce v ACID VAULT je neplatná.") from exc
        if len(salt) != 16 or len(nonce) != 12:
            raise EncryptedDataError("Délka salt/nonce v ACID VAULT je neplatná.")
        if path.stat().st_size < len(MAGIC) + 4 + header_len + 16:
            raise EncryptedDataError("ACID VAULT je neúplný.")
        return {"path": str(path), "header": header, "header_bytes": header_bytes, "salt": salt, "nonce": nonce}

    def extract_vault(
        self,
        vault_file: str | Path,
        destination_directory: str | Path,
        password: str,
    ) -> VaultReport:
        InvalidTag, Cipher, algorithms, modes = _crypto_modules()
        secret = _password_bytes(password)
        info = self.inspect_vault(vault_file)
        source = Path(info["path"])
        target = Path(destination_directory).expanduser().absolute()
        if target.exists() or target.is_symlink():
            raise EncryptedDataError("Cílová složka již existuje. Obnova nepřepisuje soubory.")
        if not target.parent.is_dir():
            raise EncryptedDataError("Nadřazená cílová složka neexistuje.")

        key = _derive_key(secret, info["salt"])
        file_size = source.stat().st_size
        data_offset = len(MAGIC) + 4 + len(info["header_bytes"])
        encrypted_length = file_size - data_offset - 16
        if encrypted_length < 0:
            raise EncryptedDataError("ACID VAULT má neplatnou délku dat.")
        with source.open("rb") as encrypted_stream:
            encrypted_stream.seek(file_size - 16)
            tag = encrypted_stream.read(16)
            encrypted_stream.seek(data_offset)
            decryptor = Cipher(algorithms.AES(key), modes.GCM(info["nonce"], tag)).decryptor()
            aad = MAGIC + struct.pack(">I", len(info["header_bytes"])) + info["header_bytes"]
            decryptor.authenticate_additional_data(aad)

            # Decrypted tar is kept in a private temporary directory and removed
            # automatically after authenticated extraction. Full-disk encryption
            # on the PC is recommended for sensitive service backups.
            with tempfile.TemporaryDirectory(prefix="acid-vault-") as temp_dir:
                tar_path = Path(temp_dir) / "payload.tar"
                remaining = encrypted_length
                try:
                    with tar_path.open("wb") as plain:
                        while remaining:
                            chunk = encrypted_stream.read(min(CHUNK_SIZE, remaining))
                            if not chunk:
                                raise EncryptedDataError("Šifrovaný soubor je zkrácený.")
                            remaining -= len(chunk)
                            plain.write(decryptor.update(chunk))
                        tail = decryptor.finalize()
                        if tail:
                            plain.write(tail)
                except InvalidTag as exc:
                    raise EncryptedDataError("Heslo je nesprávné nebo byl ACID VAULT změněn.") from exc

                return self._extract_authenticated_tar(tar_path, target)

    def _extract_authenticated_tar(self, tar_path: Path, target: Path) -> VaultReport:
        target_created = False
        try:
            with tarfile.open(tar_path, mode="r:") as archive:
                members = archive.getmembers()
                if len(members) > MAX_FILES:
                    raise EncryptedDataError(f"Archiv překračuje limit {MAX_FILES} položek.")
                total = 0
                validated: list[tuple[tarfile.TarInfo, PurePosixPath]] = []
                for member in members:
                    relative = _safe_relative_path(member.name)
                    if member.issym() or member.islnk() or member.isdev() or not (member.isfile() or member.isdir()):
                        raise EncryptedDataError(f"Nepodporovaný typ položky v archivu: {member.name}")
                    if member.isfile():
                        if member.size < 0:
                            raise EncryptedDataError("Archiv obsahuje zápornou velikost souboru.")
                        total += member.size
                        if total > MAX_UNPACKED_BYTES:
                            raise EncryptedDataError("Archiv překračuje limit 20 GiB po rozbalení.")
                    validated.append((member, relative))
                target.mkdir(parents=False, exist_ok=False)
                target_created = True
                for member, relative in validated:
                    output = target.joinpath(*relative.parts)
                    if not _within(target, output):
                        raise EncryptedDataError(f"Cesta opouští cílovou složku: {member.name}")
                    if member.isdir():
                        output.mkdir(parents=True, exist_ok=True)
                        continue
                    output.parent.mkdir(parents=True, exist_ok=True)
                    if output.exists() or output.is_symlink():
                        raise EncryptedDataError(f"Soubor již existuje: {output}")
                    source = archive.extractfile(member)
                    if source is None:
                        raise EncryptedDataError(f"Soubor nelze z archivu načíst: {member.name}")
                    with source, output.open("xb") as destination:
                        shutil.copyfileobj(source, destination, length=CHUNK_SIZE)
                return VaultReport(str(target), sum(1 for member, _ in validated if member.isfile()), total)
        except Exception as exc:
            if target_created:
                shutil.rmtree(target, ignore_errors=True)
            if isinstance(exc, EncryptedDataError):
                raise
            if isinstance(exc, (tarfile.TarError, OSError)):
                raise EncryptedDataError(f"Obsah ACID VAULT nelze bezpečně obnovit: {exc}") from exc
            raise


class EncryptedArchiveManager:
    """Inspect and safely extract ZIP / WinZip AES archives with a password."""

    @staticmethod
    def _has_aes_extra(info) -> bool:
        extra = getattr(info, "extra", b"") or b""
        offset = 0
        while offset + 4 <= len(extra):
            field_id, field_size = struct.unpack_from("<HH", extra, offset)
            offset += 4
            if offset + field_size > len(extra):
                return False
            if field_id == 0x9901 and field_size >= 7:
                return True
            offset += field_size
        return False

    @classmethod
    def _is_encrypted(cls, info) -> bool:
        return bool(info.flag_bits & 0x1 or getattr(info, "wz_aes_version", None) or cls._has_aes_extra(info))

    @classmethod
    def _open_zip(cls, path: Path, password: str | None):
        try:
            probe = zipfile.ZipFile(path, "r")
            infos = probe.infolist()
            uses_aes = any(cls._has_aes_extra(item) or getattr(item, "wz_aes_version", None) for item in infos)
            probe.close()
        except (OSError, zipfile.BadZipFile) as exc:
            raise EncryptedDataError(f"ZIP archiv nelze otevřít: {exc}") from exc
        if uses_aes:
            try:
                import pyzipper
            except ImportError as exc:
                raise EncryptedDataError("Pro AES ZIP je nutná knihovna pyzipper. Nainstaluj requirements.txt.") from exc
            archive = pyzipper.AESZipFile(path, "r")
            if password is None:
                archive.close()
                raise EncryptedDataError("Tento ZIP používá AES. Zadej heslo archivu.")
            archive.setpassword(password.encode("utf-8"))
            return archive, archive.infolist(), "WinZip AES"
        archive = zipfile.ZipFile(path, "r")
        if any(item.flag_bits & 0x1 for item in infos) and password is None:
            archive.close()
            raise EncryptedDataError("ZIP je chráněný heslem. Zadej heslo archivu.")
        if password is not None:
            archive.setpassword(password.encode("utf-8"))
        return archive, infos, "ZIP/ZipCrypto" if any(item.flag_bits & 0x1 for item in infos) else "ZIP"

    def inspect_zip(self, archive_file: str | Path, password: str | None = None) -> EncryptedArchiveReport:
        path = Path(archive_file).expanduser().resolve()
        archive, infos, archive_format = self._open_zip(path, password)
        try:
            encrypted = 0
            total = 0
            for item in infos:
                _safe_relative_path(item.filename)
                encrypted += int(self._is_encrypted(item))
                total += item.file_size
                if item.file_size < 0 or item.file_size > MAX_UNPACKED_BYTES or total > MAX_UNPACKED_BYTES:
                    raise EncryptedDataError("ZIP překračuje limit 20 GiB po rozbalení.")
                mode = (item.external_attr >> 16) & 0xFFFF
                if stat.S_ISLNK(mode):
                    raise EncryptedDataError(f"Symbolický odkaz v ZIP archivu je zakázán: {item.filename}")
            if len(infos) > MAX_FILES:
                raise EncryptedDataError(f"ZIP překračuje limit {MAX_FILES} položek.")
            return EncryptedArchiveReport(str(path), len(infos), encrypted, total, archive_format)
        finally:
            archive.close()

    def extract_zip(
        self,
        archive_file: str | Path,
        destination_directory: str | Path,
        password: str | None = None,
    ) -> EncryptedArchiveReport:
        path = Path(archive_file).expanduser().resolve()
        target = Path(destination_directory).expanduser().absolute()
        if target.exists() or target.is_symlink():
            raise EncryptedDataError("Cílová složka již existuje. Přepsání je zablokováno.")
        if not target.parent.is_dir():
            raise EncryptedDataError("Nadřazená cílová složka neexistuje.")
        archive, infos, archive_format = self._open_zip(path, password)
        temporary = Path(tempfile.mkdtemp(prefix=f".{target.name}.", dir=target.parent))
        try:
            total = 0
            if len(infos) > MAX_FILES:
                raise EncryptedDataError(f"ZIP překračuje limit {MAX_FILES} položek.")
            for item in infos:
                relative = _safe_relative_path(item.filename)
                mode = (item.external_attr >> 16) & 0xFFFF
                if stat.S_ISLNK(mode):
                    raise EncryptedDataError(f"Symbolický odkaz v ZIP archivu je zakázán: {item.filename}")
                total += item.file_size
                if item.file_size < 0 or total > MAX_UNPACKED_BYTES:
                    raise EncryptedDataError("ZIP překračuje limit 20 GiB po rozbalení.")
                output = temporary.joinpath(*relative.parts)
                if not _within(temporary, output):
                    raise EncryptedDataError(f"Cesta opouští cílovou složku: {item.filename}")
                if item.is_dir():
                    output.mkdir(parents=True, exist_ok=True)
                    continue
                output.parent.mkdir(parents=True, exist_ok=True)
                if output.exists() or output.is_symlink():
                    raise EncryptedDataError(f"Duplicitní cílová cesta v ZIP: {item.filename}")
                with archive.open(item, "r") as source, output.open("xb") as destination:
                    shutil.copyfileobj(source, destination, length=CHUNK_SIZE)
            os.replace(temporary, target)
            return EncryptedArchiveReport(str(path), len(infos),
                                          sum(self._is_encrypted(item) for item in infos),
                                          total, archive_format)
        except Exception as exc:
            shutil.rmtree(temporary, ignore_errors=True)
            if isinstance(exc, EncryptedDataError):
                raise
            if isinstance(exc, (RuntimeError, zipfile.BadZipFile, NotImplementedError)):
                raise EncryptedDataError("Heslo je nesprávné nebo je ZIP poškozený.") from exc
            raise
        finally:
            archive.close()
    def create_7z(
        self, source_directory: str | Path, output_file: str | Path, password: str
    ) -> EncryptedArchiveReport:
        _password_bytes(password)
        try:
            import py7zr
        except ImportError as exc:
            raise EncryptedDataError("Pro vytváření šifrovaných 7z archivů je nutná knihovna py7zr.") from exc
        source = Path(source_directory).expanduser().resolve()
        target = Path(output_file).expanduser().absolute()
        if not source.is_dir() or source.is_symlink():
            raise EncryptedDataError("Zdroj musí být existující složka bez symbolického odkazu.")
        if target.exists() or target.is_symlink():
            raise EncryptedDataError("Cílový archiv již existuje. Přepsání je zablokováno.")
        if not target.parent.is_dir():
            raise EncryptedDataError("Cílová složka neexistuje.")
        if _within(source, target):
            raise EncryptedDataError("Výstupní archiv nesmí být uložen uvnitř zdrojové složky.")
        prefix = _safe_relative_path(source.name).as_posix()
        temporary = None
        file_count = 0
        total_bytes = 0
        try:
            fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".part", dir=target.parent)
            os.close(fd)
            temporary = Path(temp_name)
            with py7zr.SevenZipFile(
                temporary, mode="w", password=password, header_encryption=True, dereference=False
            ) as archive:
                for current, dirs, files in os.walk(source, followlinks=False):
                    current_path = Path(current)
                    dirs[:] = sorted(name for name in dirs if not (current_path / name).is_symlink())
                    for name in sorted(files):
                        file_path = current_path / name
                        if file_path.is_symlink() or not file_path.is_file():
                            continue
                        if not _within(source, file_path.resolve(strict=True)):
                            continue
                        relative = file_path.relative_to(source).as_posix()
                        arcname = _safe_relative_path(f"{prefix}/{relative}").as_posix()
                        size = file_path.stat().st_size
                        file_count += 1
                        total_bytes += size
                        if file_count > MAX_FILES or total_bytes > MAX_UNPACKED_BYTES:
                            raise EncryptedDataError("Zdroj překračuje limity 100 000 souborů nebo 20 GiB.")
                        archive.write(file_path, arcname=arcname, dereference=False)
            os.replace(temporary, target)
            return EncryptedArchiveReport(str(target), file_count, file_count, total_bytes, "7z AES")
        except Exception as exc:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass
            if isinstance(exc, EncryptedDataError):
                raise
            raise EncryptedDataError(f"Vytvoření šifrovaného 7z archivu selhalo: {exc}") from exc

    @staticmethod
    def _open_7z(path: Path, password: str | None):
        try:
            import py7zr
        except ImportError as exc:
            raise EncryptedDataError("Pro 7z AES je nutná knihovna py7zr. Nainstaluj závislosti z requirements.txt.") from exc
        try:
            archive = py7zr.SevenZipFile(
                path, mode="r", password=password, max_extract_size=MAX_UNPACKED_BYTES
            )
            return archive, py7zr
        except Exception as exc:
            required = getattr(getattr(py7zr, "exceptions", None), "PasswordRequired", ())
            if required and isinstance(exc, required):
                raise EncryptedDataError("7z archiv šifruje i hlavičku. Zadej správné heslo.") from exc
            raise EncryptedDataError(f"7z archiv nelze otevřít: {exc}") from exc

    def inspect_7z(self, archive_file: str | Path, password: str | None = None) -> EncryptedArchiveReport:
        path = Path(archive_file).expanduser().resolve()
        if not path.is_file():
            raise EncryptedDataError("Vybraný 7z archiv neexistuje.")
        archive, _py7zr = self._open_7z(path, password)
        try:
            needs_password = bool(archive.needs_password())
            if needs_password and not password:
                raise EncryptedDataError("7z archiv je šifrovaný. Zadej jeho heslo.")
            infos = archive.list()
            if len(infos) > MAX_FILES:
                raise EncryptedDataError(f"7z archiv překračuje limit {MAX_FILES} položek.")
            total = 0
            seen: set[str] = set()
            encrypted_count = 0
            for item in infos:
                relative = _safe_relative_path(item.filename)
                key = "/".join(relative.parts).casefold()
                if key in seen:
                    raise EncryptedDataError(f"Duplicitní cesta v 7z archivu: {item.filename}")
                seen.add(key)
                if getattr(item, "is_symlink", False):
                    raise EncryptedDataError(f"Symbolický odkaz v 7z archivu je zakázán: {item.filename}")
                if not getattr(item, "is_file", False) and not getattr(item, "is_directory", False):
                    raise EncryptedDataError(f"Speciální položka v 7z archivu není podporována: {item.filename}")
                size = int(getattr(item, "uncompressed", 0) or 0)
                if size < 0:
                    raise EncryptedDataError("7z archiv obsahuje neplatnou velikost položky.")
                total += size
                if total > MAX_UNPACKED_BYTES:
                    raise EncryptedDataError("7z archiv překračuje limit 20 GiB po rozbalení.")
                if needs_password and getattr(item, "is_file", False):
                    encrypted_count += 1
            return EncryptedArchiveReport(str(path), len(infos), encrypted_count, total, "7z AES" if needs_password else "7z")
        except EncryptedDataError:
            raise
        except Exception as exc:
            raise EncryptedDataError(f"Obsah 7z archivu nelze přečíst. Heslo může být nesprávné: {exc}") from exc
        finally:
            archive.close()

    def extract_7z(
        self, archive_file: str | Path, destination_directory: str | Path, password: str | None = None
    ) -> EncryptedArchiveReport:
        path = Path(archive_file).expanduser().resolve()
        target = Path(destination_directory).expanduser().absolute()
        if not path.is_file():
            raise EncryptedDataError("Vybraný 7z archiv neexistuje.")
        if target.exists() or target.is_symlink():
            raise EncryptedDataError("Cílová složka již existuje. Přepsání je zablokováno.")
        if not target.parent.is_dir():
            raise EncryptedDataError("Nadřazená cílová složka neexistuje.")
        archive, _py7zr = self._open_7z(path, password)
        temporary = Path(tempfile.mkdtemp(prefix=f".{target.name}.", dir=target.parent))
        try:
            needs_password = bool(archive.needs_password())
            if needs_password and not password:
                raise EncryptedDataError("7z archiv je šifrovaný. Zadej jeho heslo.")
            infos = archive.list()
            if len(infos) > MAX_FILES:
                raise EncryptedDataError(f"7z archiv překračuje limit {MAX_FILES} položek.")
            total = 0
            seen: set[str] = set()
            for item in infos:
                relative = _safe_relative_path(item.filename)
                key = "/".join(relative.parts).casefold()
                if key in seen:
                    raise EncryptedDataError(f"Duplicitní cesta v 7z archivu: {item.filename}")
                seen.add(key)
                if getattr(item, "is_symlink", False):
                    raise EncryptedDataError(f"Symbolický odkaz v 7z archivu je zakázán: {item.filename}")
                if not getattr(item, "is_file", False) and not getattr(item, "is_directory", False):
                    raise EncryptedDataError(f"Speciální položka v 7z archivu není podporována: {item.filename}")
                size = int(getattr(item, "uncompressed", 0) or 0)
                if size < 0:
                    raise EncryptedDataError("7z archiv obsahuje neplatnou velikost položky.")
                total += size
                if total > MAX_UNPACKED_BYTES:
                    raise EncryptedDataError("7z archiv překračuje limit 20 GiB po rozbalení.")
            archive.extractall(path=temporary, enable_symlink=False)
            actual_files = 0
            actual_bytes = 0
            for current, dirs, files in os.walk(temporary, followlinks=False):
                current_path = Path(current)
                for name in list(dirs):
                    item_path = current_path / name
                    if item_path.is_symlink():
                        raise EncryptedDataError("7z archiv vytvořil symbolický odkaz; obnova byla zrušena.")
                    _safe_relative_path(item_path.relative_to(temporary).as_posix())
                for name in files:
                    item_path = current_path / name
                    if item_path.is_symlink() or not item_path.is_file():
                        raise EncryptedDataError("7z archiv vytvořil nepodporovaný typ souboru.")
                    _safe_relative_path(item_path.relative_to(temporary).as_posix())
                    actual_files += 1
                    actual_bytes += item_path.stat().st_size
                    if actual_files > MAX_FILES or actual_bytes > MAX_UNPACKED_BYTES:
                        raise EncryptedDataError("Rozbalená data překračují bezpečnostní limit.")
            if actual_files != sum(1 for item in infos if getattr(item, "is_file", False)):
                raise EncryptedDataError("Počet rozbalených souborů neodpovídá obsahu 7z archivu.")
            os.replace(temporary, target)
            return EncryptedArchiveReport(
                str(path), len(infos), actual_files if needs_password else 0, actual_bytes,
                "7z AES" if needs_password else "7z"
            )
        except EncryptedDataError:
            shutil.rmtree(temporary, ignore_errors=True)
            raise
        except Exception as exc:
            shutil.rmtree(temporary, ignore_errors=True)
            raise EncryptedDataError("Heslo je nesprávné, archiv je poškozený nebo rozbalení selhalo.") from exc
        finally:
            archive.close()

