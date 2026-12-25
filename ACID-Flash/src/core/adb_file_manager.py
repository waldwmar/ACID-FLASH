"""ADB file manager with optional root-mediated access to device paths."""
from __future__ import annotations

import io
import posixpath
import re
import shlex
import subprocess
import tarfile
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Callable

_SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


class ADBFileError(RuntimeError):
    pass


@dataclass(frozen=True)
class RemoteEntry:
    name: str
    path: str
    is_dir: bool
    size: int | None
    modified: str
    permissions: str


class ADBFileManager:
    """Browse, pull, push, rename and delete paths visible to the device identity.

    Root mode uses `su -c` when a working su provider is already installed. It
    does not exploit, install, or unlock root access. The Android permission
    model remains authoritative and denied operations return the device error.
    """

    def __init__(self, adb_path: str | None = None, runner: Callable | None = None) -> None:
        self.adb_path = adb_path
        self._runner = runner or subprocess.run

    @staticmethod
    def normalize_remote_path(path: str) -> str:
        raw = (path or "").strip()
        if not raw or "\x00" in raw or "\n" in raw or "\r" in raw:
            raise ADBFileError("Cesta v zařízení je prázdná nebo neplatná.")
        if not raw.startswith("/"):
            raw = "/sdcard/" + raw
        normalized = posixpath.normpath(raw)
        if not normalized.startswith("/"):
            raise ADBFileError("Cesta zařízení musí být absolutní.")
        return normalized

    @staticmethod
    def _serial(serial: str) -> str:
        if not _SERIAL_RE.fullmatch(serial or ""):
            raise ADBFileError("Neplatné sériové číslo zařízení.")
        return serial

    def _adb(self) -> str:
        candidate = Path(self.adb_path).expanduser() if self.adb_path else None
        if candidate and candidate.is_file():
            return str(candidate.resolve())
        import shutil
        found = shutil.which("adb")
        if found:
            return str(Path(found).resolve())
        raise ADBFileError("ADB nebylo nalezeno. Nastav Platform Tools v Nastavení.")

    @staticmethod
    def _run(args: list[str], timeout: int = 60) -> tuple[str, str, int | None]:
        try:
            result = subprocess.run(
                args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return result.stdout or "", result.stderr or "", result.returncode
        except subprocess.TimeoutExpired:
            return "", f"Příkaz překročil časový limit ({timeout} s).", None
        except OSError as exc:
            return "", str(exc), None

    def _run_bytes(self, args: list[str], timeout: int = 1800) -> tuple[bytes, str, int | None]:
        try:
            result = self._runner(
                args, capture_output=True, text=False, timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            stdout = result.stdout or b""
            stderr = result.stderr or b""
            if isinstance(stdout, str):
                stdout = stdout.encode("utf-8", errors="replace")
            if isinstance(stderr, bytes):
                stderr = stderr.decode("utf-8", errors="replace")
            return stdout, str(stderr), result.returncode
        except subprocess.TimeoutExpired:
            return b"", f"Příkaz překročil časový limit ({timeout} s).", None
        except OSError as exc:
            return b"", str(exc), None

    def _shell(self, serial: str, *parts: str, timeout: int = 30, root: bool = False) -> tuple[str, str, int | None]:
        serial = self._serial(serial)
        command = " ".join(shlex.quote(str(part)) for part in parts)
        if root:
            command_parts = ["su", "-c", command]
        else:
            command_parts = [command]
        return self._run([self._adb(), "-s", serial, "shell", *command_parts], timeout=timeout)

    def list_directory(self, serial: str, remote_path: str = "/sdcard", root: bool = False) -> list[RemoteEntry]:
        path = self.normalize_remote_path(remote_path)
        out, err, code = self._shell(serial, "ls", "-la", path, root=root)
        if code != 0:
            raise ADBFileError((out + "\n" + err).strip() or f"Nelze načíst {path} (kód {code}).")
        entries: list[RemoteEntry] = []
        for line in out.splitlines():
            line = line.rstrip("\r")
            if not line or line.startswith("total "):
                continue
            fields = line.split(None, 7)
            if len(fields) < 8:
                continue
            permissions, _links, _owner, _group, size_text, date_text, time_text, name = fields
            name = name.split(" -> ", 1)[0]
            if name in (".", "..") or "/" in name or "\x00" in name:
                continue
            try:
                size = int(size_text)
            except ValueError:
                size = None
            entries.append(RemoteEntry(
                name=name, path=str(PurePosixPath(path) / name),
                is_dir=permissions.startswith("d"), size=size,
                modified=f"{date_text} {time_text}", permissions=permissions,
            ))
        return sorted(entries, key=lambda item: (not item.is_dir, item.name.casefold()))

    def pull(self, serial: str, remote_path: str, local_directory: str | Path,
             timeout: int = 1800, root: bool = False, overwrite: bool = False) -> str:
        remote = self.normalize_remote_path(remote_path)
        target_dir = Path(local_directory).expanduser()
        if not target_dir.exists() or not target_dir.is_dir():
            raise ADBFileError("Cílová složka v počítači neexistuje.")
        if not root:
            out, err, code = self._run([self._adb(), "-s", self._serial(serial), "pull", remote, str(target_dir.resolve())], timeout=timeout)
            if code != 0:
                raise ADBFileError((out + "\n" + err).strip() or f"ADB pull skončil s kódem {code}.")
            return (out + "\n" + err).strip() or "Přenos dokončen."

        # Root pull uses tar over exec-out, preserving binary file content and folders.
        relative = remote.lstrip("/") or "."
        command = f"tar -C / -cf - -- {shlex.quote(relative)}"
        raw, err, code = self._run_bytes(
            [self._adb(), "-s", self._serial(serial), "exec-out", "su", "-c", command], timeout=timeout
        )
        if code != 0:
            raise ADBFileError(err.strip() or "Root TAR export selhal.")
        try:
            with tarfile.open(fileobj=io.BytesIO(raw), mode="r:*") as archive:
                members = archive.getmembers()
                if not members:
                    raise ADBFileError("Root TAR export neobsahuje žádné položky.")
                extracted = 0
                for member in members:
                    member_path = PurePosixPath(member.name)
                    if member_path.is_absolute() or ".." in member_path.parts:
                        raise ADBFileError("Root TAR obsahuje nebezpečnou cestu.")
                    if not (member.isdir() or member.isfile()):
                        raise ADBFileError("Root TAR obsahuje speciální soubor nebo odkaz, který ACID FLASH neexportuje.")
                    destination = target_dir.joinpath(*member_path.parts)
                    if destination.exists() and not overwrite:
                        raise ADBFileError(f"Lokální cíl už existuje: {destination}. Pro přepis potvrď operaci v UI.")
                for member in members:
                    destination = target_dir.joinpath(*PurePosixPath(member.name).parts)
                    if member.isdir():
                        destination.mkdir(parents=True, exist_ok=True)
                    else:
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        source = archive.extractfile(member)
                        if source is None:
                            continue
                        with source, destination.open("wb") as handle:
                            while chunk := source.read(1024 * 1024):
                                handle.write(chunk)
                        extracted += 1
        except (tarfile.TarError, OSError) as exc:
            raise ADBFileError(f"Root TAR nelze bezpečně rozbalit: {exc}") from exc
        return f"Root export dokončen. Souborů: {extracted}; položek: {len(members)}."

    def push(self, serial: str, local_file: str | Path, remote_directory: str,
             timeout: int = 1800, root: bool = False, overwrite: bool = False) -> str:
        source = Path(local_file).expanduser()
        if not source.is_file():
            raise ADBFileError("Vybraný lokální soubor neexistuje.")
        remote_dir = self.normalize_remote_path(remote_directory)
        remote_target = str(PurePosixPath(remote_dir) / source.name)
        check_out, check_err, exists_code = self._shell(serial, "test", "-e", remote_target, root=root)
        check_text = (check_out + "\n" + check_err).strip()
        exists = exists_code == 0
        if exists and not overwrite:
            raise ADBFileError(f"Soubor už v zařízení existuje: {remote_target}. Přepis nebyl potvrzen.")
        if exists_code not in (0, 1) or any(token in check_text.casefold() for token in ("error", "unauthorized", "offline", "no devices", "not found")):
            raise ADBFileError("Nepodařilo se ověřit cílový soubor. Nahrání bylo zastaveno.")
        if not root:
            out, err, code = self._run([self._adb(), "-s", self._serial(serial), "push", str(source.resolve()), remote_target], timeout=timeout)
            if code != 0:
                raise ADBFileError((out + "\n" + err).strip() or f"ADB push skončil s kódem {code}.")
            return (out + "\n" + err).strip() or "Přenos dokončen."

        temporary = f"/data/local/tmp/acidflash-{uuid.uuid4().hex}.bin"
        out, err, code = self._run([self._adb(), "-s", self._serial(serial), "push", str(source.resolve()), temporary], timeout=timeout)
        if code != 0:
            raise ADBFileError((out + "\n" + err).strip() or "Nahrání do dočasného úložiště selhalo.")
        parent = str(PurePosixPath(remote_target).parent)
        command = " && ".join((
            f"mkdir -p {shlex.quote(parent)}",
            f"cp {'-f ' if overwrite else ''}{shlex.quote(temporary)} {shlex.quote(remote_target)}",
            f"rm -f {shlex.quote(temporary)}",
        ))
        try:
            out, err, code = self._shell(serial, command, root=True, timeout=timeout)
            if code != 0:
                raise ADBFileError((out + "\n" + err).strip() or "Root kopírování do cíle selhalo.")
        finally:
            self._shell(serial, "rm", "-f", temporary, root=True, timeout=20)
        return f"Soubor nahrán s root oprávněním: {remote_target}"

    def make_directory(self, serial: str, remote_path: str, root: bool = False) -> str:
        path = self.normalize_remote_path(remote_path)
        out, err, code = self._shell(serial, "mkdir", "-p", path, root=root)
        if code != 0:
            raise ADBFileError((out + "\n" + err).strip() or f"Adresář nelze vytvořit (kód {code}).")
        return f"Vytvořen adresář {path}."

    def delete(self, serial: str, remote_path: str, recursive: bool = False, root: bool = False) -> str:
        path = self.normalize_remote_path(remote_path)
        if path == "/":
            raise ADBFileError("Kořenový adresář / nelze odstranit.")
        args = ["rm", "-f"]
        if recursive:
            args = ["rm", "-rf"]
        out, err, code = self._shell(serial, *args, path, root=root, timeout=60)
        if code != 0:
            raise ADBFileError((out + "\n" + err).strip() or f"Odstranění {path} selhalo (kód {code}).")
        return f"Odstraněno: {path}"

    def rename(self, serial: str, source_path: str, target_path: str, root: bool = False, overwrite: bool = False) -> str:
        source = self.normalize_remote_path(source_path)
        target = self.normalize_remote_path(target_path)
        if source == "/" or target == "/":
            raise ADBFileError("Kořenový adresář nelze přejmenovat ani nahradit.")
        exists_out, exists_err, exists_code = self._shell(serial, "test", "-e", target, root=root)
        if exists_code == 0 and not overwrite:
            raise ADBFileError(f"Cílová cesta už existuje: {target}")
        if exists_code not in (0, 1):
            raise ADBFileError("Nepodařilo se ověřit cílovou cestu.")
        out, err, code = self._shell(serial, "mv", *( ["-f"] if overwrite else [] ), source, target, root=root)
        if code != 0:
            raise ADBFileError((out + "\n" + err).strip() or "Přejmenování / přesun selhal.")
        return f"Přesunuto: {source} → {target}"
