"""ADB Android package management for APK, split, XAPK and bundletool APK-set packages."""
from __future__ import annotations

import hashlib
import re
import struct
import subprocess
import zipfile
import tempfile
import uuid
from pathlib import PurePosixPath
from dataclasses import dataclass
from pathlib import Path


_SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
_PACKAGE_RE = re.compile(r"^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$")
MAX_APK_SIZE = 8 * 1024 * 1024 * 1024
MAX_APK_UNCOMPRESSED_SIZE = 16 * 1024 * 1024 * 1024
MAX_SPLIT_APK_COUNT = 32
MAX_SPLIT_APK_TOTAL_SIZE = 8 * 1024 * 1024 * 1024
MAX_MANIFEST_SIZE = 4 * 1024 * 1024


class APKManagerError(RuntimeError):
    pass


@dataclass(frozen=True)
class APKInspection:
    path: str
    size: int
    sha256: str
    archive_entries: int
    has_manifest: bool


@dataclass(frozen=True)
class APKManifestInfo:
    package: str
    split: str | None = None


@dataclass(frozen=True)
class APKSetInspection:
    files: tuple[str, ...]
    package: str
    split_names: tuple[str, ...]
    total_size: int


@dataclass(frozen=True)
class BatchInstallResult:
    serial: str
    success: bool
    message: str


@dataclass(frozen=True)
class PackageInfo:
    package: str
    version_name: str = "Unknown"
    version_code: str = "Unknown"
    first_install_time: str = "Unknown"
    last_update_time: str = "Unknown"
    installer: str = "Unknown"
    code_path: str = "Unknown"


class APKManager:
    """List, inspect, install and uninstall packages through explicit ADB calls.

    Package administration supports user and preloaded packages. The Android
    Package Manager remains responsible for deciding whether a protected
    system package can be changed for the selected user.
    """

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
        raise APKManagerError("ADB nebylo nalezeno. Nastav Android Platform Tools v Nastavení.")

    @staticmethod
    def _run(args: list[str], timeout: int = 120) -> tuple[str, str, int | None]:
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
    def _validate_serial(serial: str) -> None:
        if not _SERIAL_RE.fullmatch(serial or ""):
            raise APKManagerError("Neplatné sériové číslo zařízení.")

    @staticmethod
    def _validate_package(package: str) -> None:
        if not _PACKAGE_RE.fullmatch(package or ""):
            raise APKManagerError("Neplatný název Android balíčku.")

    def _require_device(self, serial: str) -> None:
        self._validate_serial(serial)
        out, err, code = self._run([self._adb(), "-s", serial, "get-state"], timeout=15)
        if code != 0 or out.strip() != "device":
            detail = (out + "\n" + err).strip()
            raise APKManagerError(detail or "Zařízení není autorizované nebo online přes ADB.")

    def list_packages(self, serial: str, third_party_only: bool = True) -> list[str]:
        self._require_device(serial)
        args = [self._adb(), "-s", serial, "shell", "pm", "list", "packages"]
        if third_party_only:
            args.append("-3")
        out, err, code = self._run(args, timeout=90)
        if code != 0:
            raise APKManagerError((out + "\n" + err).strip() or f"Seznam aplikací selhal (kód {code}).")
        packages = {
            line.strip().partition(":")[2].strip()
            for line in out.splitlines()
            if line.strip().startswith("package:")
        }
        return sorted((name for name in packages if _PACKAGE_RE.fullmatch(name)), key=str.casefold)

    def inspect_apk(self, source: str | Path) -> APKInspection:
        path = Path(source).expanduser()
        if not path.is_file() or path.suffix.casefold() != ".apk":
            raise APKManagerError("Vyber existující soubor s příponou .apk.")
        size = path.stat().st_size
        if size <= 0:
            raise APKManagerError("APK soubor je prázdný.")
        if size > MAX_APK_SIZE:
            raise APKManagerError("APK překračuje bezpečnostní limit 8 GiB.")
        try:
            with zipfile.ZipFile(path, "r") as archive:
                infos = archive.infolist()
                if len(infos) > 100_000:
                    raise APKManagerError("APK obsahuje neobvykle mnoho položek.")
                if sum(item.file_size for item in infos) > MAX_APK_UNCOMPRESSED_SIZE:
                    raise APKManagerError("Deklarovaná rozbalená velikost APK překračuje limit 16 GiB.")
                manifest = any(item.filename == "AndroidManifest.xml" for item in infos)
                if not manifest:
                    raise APKManagerError("Soubor neobsahuje AndroidManifest.xml; nejde o běžný APK balíček.")
                # Test ZIP directory/CRC without extracting files to disk.
                bad_member = archive.testzip()
                if bad_member:
                    raise APKManagerError(f"APK obsahuje poškozenou položku: {bad_member}")
        except zipfile.BadZipFile as exc:
            raise APKManagerError("APK není platný ZIP archiv.") from exc
        except (OSError, RuntimeError, NotImplementedError) as exc:
            raise APKManagerError(f"APK archiv nelze bezpečně přečíst: {exc}") from exc
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(4 * 1024 * 1024), b""):
                digest.update(chunk)
        return APKInspection(str(path.resolve()), size, digest.hexdigest(), len(infos), manifest)

    @staticmethod
    def _length8(data: bytes, offset: int) -> tuple[int, int]:
        if offset >= len(data):
            raise APKManagerError("AndroidManifest.xml obsahuje neplatný řetězec.")
        first = data[offset]
        if first & 0x80:
            if offset + 1 >= len(data):
                raise APKManagerError("AndroidManifest.xml obsahuje zkrácený řetězec.")
            return ((first & 0x7F) << 8) | data[offset + 1], offset + 2
        return first, offset + 1

    @staticmethod
    def _length16(data: bytes, offset: int) -> tuple[int, int]:
        if offset + 2 > len(data):
            raise APKManagerError("AndroidManifest.xml obsahuje neplatný UTF-16 řetězec.")
        first = struct.unpack_from("<H", data, offset)[0]
        if first & 0x8000:
            if offset + 4 > len(data):
                raise APKManagerError("AndroidManifest.xml obsahuje zkrácený UTF-16 řetězec.")
            second = struct.unpack_from("<H", data, offset + 2)[0]
            return ((first & 0x7FFF) << 16) | second, offset + 4
        return first, offset + 2

    @classmethod
    def _parse_string_pool(cls, data: bytes, chunk_offset: int, chunk_size: int) -> list[str]:
        if chunk_size < 28 or chunk_offset + chunk_size > len(data):
            raise APKManagerError("AndroidManifest.xml obsahuje poškozený string pool.")
        string_count, style_count, flags, strings_start, _styles_start = struct.unpack_from(
            "<IIIII", data, chunk_offset + 8
        )
        header_size = struct.unpack_from("<H", data, chunk_offset + 2)[0]
        if string_count > 100_000 or header_size < 28:
            raise APKManagerError("AndroidManifest.xml obsahuje nepřiměřený string pool.")
        offsets_start = chunk_offset + header_size
        if offsets_start + string_count * 4 > chunk_offset + chunk_size:
            raise APKManagerError("AndroidManifest.xml obsahuje neplatné offsety string poolu.")
        strings_base = chunk_offset + strings_start
        strings: list[str] = []
        utf8 = bool(flags & 0x100)
        for index in range(string_count):
            relative = struct.unpack_from("<I", data, offsets_start + index * 4)[0]
            cursor = strings_base + relative
            if cursor < chunk_offset or cursor >= chunk_offset + chunk_size:
                raise APKManagerError("AndroidManifest.xml obsahuje neplatný offset řetězce.")
            if utf8:
                _utf16_length, cursor = cls._length8(data, cursor)
                byte_length, cursor = cls._length8(data, cursor)
                end = cursor + byte_length
                if end >= chunk_offset + chunk_size:
                    raise APKManagerError("AndroidManifest.xml obsahuje zkrácený UTF-8 řetězec.")
                strings.append(data[cursor:end].decode("utf-8", errors="strict"))
            else:
                char_length, cursor = cls._length16(data, cursor)
                end = cursor + char_length * 2
                if end > chunk_offset + chunk_size:
                    raise APKManagerError("AndroidManifest.xml obsahuje zkrácený UTF-16 řetězec.")
                strings.append(data[cursor:end].decode("utf-16le", errors="strict"))
        return strings

    @classmethod
    def _parse_binary_manifest(cls, data: bytes) -> APKManifestInfo:
        if len(data) < 8:
            raise APKManagerError("AndroidManifest.xml je příliš krátký.")
        xml_type, xml_header_size, xml_size = struct.unpack_from("<HHI", data, 0)
        if xml_type != 0x0003 or xml_header_size < 8 or xml_size > len(data) or xml_size < xml_header_size:
            raise APKManagerError("AndroidManifest.xml nemá platnou Android binary XML hlavičku.")
        strings: list[str] = []
        offset = xml_header_size
        while offset + 8 <= xml_size:
            chunk_type, _header_size, chunk_size = struct.unpack_from("<HHI", data, offset)
            if chunk_size < 8 or offset + chunk_size > xml_size:
                raise APKManagerError("AndroidManifest.xml obsahuje poškozený XML chunk.")
            if chunk_type == 0x0001:
                strings = cls._parse_string_pool(data, offset, chunk_size)
            elif chunk_type == 0x0102 and strings:
                if chunk_size < 36:
                    raise APKManagerError("AndroidManifest.xml obsahuje neplatný element.")
                element_name_index = struct.unpack_from("<I", data, offset + 20)[0]
                element_name = strings[element_name_index] if element_name_index < len(strings) else ""
                if element_name == "manifest":
                    attribute_start, attribute_size, attribute_count = struct.unpack_from(
                        "<HHH", data, offset + 24
                    )
                    if attribute_size < 20 or attribute_count > 256:
                        raise APKManagerError("AndroidManifest.xml obsahuje neplatné atributy manifestu.")
                    attributes_offset = offset + 16 + attribute_start
                    if attributes_offset + attribute_count * attribute_size > offset + chunk_size:
                        raise APKManagerError("AndroidManifest.xml obsahuje atributy mimo element.")
                    values: dict[str, str] = {}
                    for index in range(attribute_count):
                        attr_offset = attributes_offset + index * attribute_size
                        _ns, name_index, raw_value, _value_size, _res0, value_type, value_data = struct.unpack_from(
                            "<IIIHBBI", data, attr_offset
                        )
                        name = strings[name_index] if name_index < len(strings) else ""
                        if raw_value != 0xFFFFFFFF and raw_value < len(strings):
                            value = strings[raw_value]
                        elif value_type == 0x03 and value_data < len(strings):
                            value = strings[value_data]
                        else:
                            continue
                        if name in {"package", "split"}:
                            values[name] = value
                    package = values.get("package", "")
                    split = values.get("split") or None
                    if not _PACKAGE_RE.fullmatch(package):
                        raise APKManagerError("V manifestu APK se nepodařilo ověřit platný název balíčku.")
                    if split is not None and (len(split) > 256 or not re.fullmatch(r"[A-Za-z0-9_.-]+", split)):
                        raise APKManagerError("Manifest obsahuje neplatný název split části.")
                    return APKManifestInfo(package=package, split=split)
            offset += chunk_size
        raise APKManagerError("V AndroidManifest.xml nebyl nalezen kořenový element manifest.")

    def read_apk_manifest(self, source: str | Path) -> APKManifestInfo:
        path = Path(source).expanduser()
        if not path.is_file() or path.suffix.casefold() != ".apk":
            raise APKManagerError("Vyber existující soubor s příponou .apk.")
        self.inspect_apk(path)
        try:
            with zipfile.ZipFile(path, "r") as archive:
                info = archive.getinfo("AndroidManifest.xml")
                if info.file_size > MAX_MANIFEST_SIZE:
                    raise APKManagerError("AndroidManifest.xml překračuje limit 4 MiB.")
                manifest = archive.read(info)
        except (KeyError, OSError, RuntimeError, zipfile.BadZipFile) as exc:
            raise APKManagerError(f"Manifest APK nelze přečíst: {exc}") from exc
        if manifest.lstrip().startswith(b"<"):
            try:
                import xml.etree.ElementTree as ET
                root = ET.fromstring(manifest)
                package = root.attrib.get("package", "")
                split = root.attrib.get("split") or None
            except (ET.ParseError, ValueError) as exc:
                raise APKManagerError("Textový AndroidManifest.xml není platný XML.") from exc
            if not _PACKAGE_RE.fullmatch(package):
                raise APKManagerError("V manifestu APK se nepodařilo ověřit platný název balíčku.")
            return APKManifestInfo(package=package, split=split)
        return self._parse_binary_manifest(manifest)

    def inspect_apk_set(self, sources: list[str] | tuple[str, ...]) -> APKSetInspection:
        if not isinstance(sources, (list, tuple)) or not 2 <= len(sources) <= MAX_SPLIT_APK_COUNT:
            raise APKManagerError(f"Vyber 2 až {MAX_SPLIT_APK_COUNT} APK souborů (base + split části).")
        paths: list[Path] = []
        seen: set[str] = set()
        total_size = 0
        for source in sources:
            path = Path(source).expanduser()
            if not path.is_file() or path.suffix.casefold() != ".apk":
                raise APKManagerError("V sadě jsou povoleny pouze existující soubory .apk.")
            resolved = str(path.resolve())
            if resolved.casefold() in seen:
                raise APKManagerError("Stejný APK soubor byl vybrán vícekrát.")
            seen.add(resolved.casefold())
            total_size += path.stat().st_size
            if total_size > MAX_SPLIT_APK_TOTAL_SIZE:
                raise APKManagerError("Celková velikost sady APK překračuje limit 8 GiB.")
            paths.append(path)
        manifests = [self.read_apk_manifest(path) for path in paths]
        packages = {item.package for item in manifests}
        if len(packages) != 1:
            raise APKManagerError("Vybrané APK soubory patří do různých balíčků. Instalace byla zablokována.")
        base_count = sum(item.split is None for item in manifests)
        if base_count != 1:
            raise APKManagerError("Sada musí obsahovat přesně jeden základní APK (base) a alespoň jednu split část.")
        split_names = [item.split for item in manifests if item.split is not None]
        if len(split_names) != len(set(split_names)):
            raise APKManagerError("Sada obsahuje duplicitní název split části.")
        base_path = next(path for path, item in zip(paths, manifests) if item.split is None)
        split_paths = [path for path, item in zip(paths, manifests) if item.split is not None]
        return APKSetInspection(
            files=tuple(str(path.resolve()) for path in [base_path, *split_paths]),
            package=next(iter(packages)),
            split_names=tuple(sorted(split_names, key=str.casefold)),
            total_size=total_size,
        )

    def install_apk_set(self, serial: str, sources: list[str] | tuple[str, ...], timeout: int = 1200) -> str:
        inspection = self.inspect_apk_set(sources)
        self._require_device(serial)
        args = [self._adb(), "-s", serial, "install-multiple", "-r", *inspection.files]
        out, err, code = self._run(args, timeout=timeout)
        result = (out + "\n" + err).strip()
        if code != 0 or "success" not in result.casefold():
            raise APKManagerError(result or f"Instalace split APK sady selhala (kód {code}).")
        return f"{result}\nBalíček: {inspection.package}; split části: {len(inspection.split_names)}"

    @staticmethod
    def _safe_xapk_member(info: zipfile.ZipInfo) -> PurePosixPath:
        name = info.filename
        path = PurePosixPath(name)
        mode = (info.external_attr >> 16) & 0xFFFF
        is_symlink = (mode & 0o170000) == 0o120000
        if (not name or "\\" in name or path.is_absolute()
                or any(part in {"", ".", ".."} for part in path.parts)
                or any(":" in part for part in path.parts)
                or is_symlink):
            raise APKManagerError(f"XAPK obsahuje nebezpečnou cestu nebo typ položky: {name!r}")
        return path

    @classmethod
    def _validate_batch_serials(cls, serials: list[str] | tuple[str, ...]) -> tuple[str, ...]:
        if not isinstance(serials, (list, tuple)) or not serials:
            raise APKManagerError("Vyber alespoň jedno ADB zařízení.")
        if len(serials) > 16:
            raise APKManagerError("Hromadná instalace je omezena na maximálně 16 zařízení.")
        clean: list[str] = []
        seen: set[str] = set()
        for serial in serials:
            cls._validate_serial(serial)
            if serial in seen:
                raise APKManagerError(f"Zařízení {serial} je vybrané vícekrát.")
            seen.add(serial)
            clean.append(serial)
        return tuple(clean)

    def install_apk_batch(
        self, serials: list[str] | tuple[str, ...], source: str | Path, timeout: int = 900,
        user_id: str | int | None = None, allow_downgrade: bool = False,
        grant_permissions: bool = False, allow_test: bool = False, replace: bool = True,
    ) -> tuple[BatchInstallResult, ...]:
        """Install one validated APK on a bounded set of selected ADB devices.

        Every target is checked before the first installation starts. Device-specific
        failures are recorded independently so one disconnected phone does not hide
        the result from the remaining targets.
        """
        targets = self._validate_batch_serials(serials)
        inspection = self.inspect_apk(source)
        # Validate per-user targeting before touching any connected device.
        if user_id is not None and str(user_id).strip().casefold() not in {"", "all", "all-users"}:
            try:
                user = int(str(user_id).strip())
            except (TypeError, ValueError) as exc:
                raise APKManagerError("Android user ID musí být nezáporné celé číslo nebo 'all'.") from exc
            if isinstance(user_id, bool) or user < 0 or user > 999999:
                raise APKManagerError("Android user ID musí být nezáporné celé číslo do 999999.")
        # Preflight all devices first: no target is modified if any target is already offline/unauthorized.
        for serial in targets:
            self._require_device(serial)
        results: list[BatchInstallResult] = []
        for serial in targets:
            try:
                output = self.install_apk(
                    serial, inspection.path, timeout=timeout, user_id=user_id,
                    allow_downgrade=allow_downgrade, grant_permissions=grant_permissions,
                    allow_test=allow_test, replace=replace,
                )
                results.append(BatchInstallResult(serial, True, output))
            except Exception as exc:
                results.append(BatchInstallResult(serial, False, str(exc)))
        return tuple(results)

    def install_apk_set_batch(
        self, serials: list[str] | tuple[str, ...], sources: list[str] | tuple[str, ...],
        timeout: int = 1200,
    ) -> tuple[BatchInstallResult, ...]:
        """Install one validated split APK set on multiple explicitly selected devices."""
        targets = self._validate_batch_serials(serials)
        inspection = self.inspect_apk_set(sources)
        for serial in targets:
            self._require_device(serial)
        results: list[BatchInstallResult] = []
        for serial in targets:
            try:
                output = self.install_apk_set(serial, list(inspection.files), timeout=timeout)
                results.append(BatchInstallResult(serial, True, output))
            except Exception as exc:
                results.append(BatchInstallResult(serial, False, str(exc)))
        return tuple(results)

    def install_xapk(self, serial: str, source: str | Path, timeout: int = 1500) -> str:
        """Install an XAPK: validate embedded APK manifests, then copy OBB payloads."""
        self._require_device(serial)
        archive_path = Path(source).expanduser()
        if not archive_path.is_file() or archive_path.suffix.casefold() != ".xapk":
            raise APKManagerError("Vyber existující soubor s příponou .xapk.")
        if archive_path.stat().st_size <= 0 or archive_path.stat().st_size > MAX_APK_SIZE:
            raise APKManagerError("XAPK je prázdný nebo překračuje limit 8 GiB.")

        with tempfile.TemporaryDirectory(prefix="acid-xapk-") as temporary:
            root = Path(temporary).resolve()
            apk_paths: list[Path] = []
            obb_paths: list[Path] = []
            total_uncompressed = 0
            try:
                with zipfile.ZipFile(archive_path, "r") as bundle:
                    infos = bundle.infolist()
                    if len(infos) > 100_000:
                        raise APKManagerError("XAPK obsahuje příliš mnoho položek.")
                    if (sum(item.file_size for item in infos) > MAX_APK_UNCOMPRESSED_SIZE):
                        raise APKManagerError("Deklarovaná rozbalená velikost XAPK překračuje limit 16 GiB.")
                    bad = bundle.testzip()
                    if bad:
                        raise APKManagerError(f"XAPK obsahuje poškozenou položku: {bad}")
                    names_seen: set[str] = set()
                    for info in infos:
                        if info.is_dir():
                            self._safe_xapk_member(info)
                            continue
                        relative = self._safe_xapk_member(info)
                        suffix = relative.suffix.casefold()
                        if suffix not in {".apk", ".obb"}:
                            continue
                        if relative.name.casefold() in names_seen:
                            raise APKManagerError(f"XAPK obsahuje duplicitní soubor: {relative.name}")
                        names_seen.add(relative.name.casefold())
                        total_uncompressed += info.file_size
                        if total_uncompressed > MAX_APK_UNCOMPRESSED_SIZE:
                            raise APKManagerError("Rozbalená data XAPK překračují limit 16 GiB.")
                        destination = (root / Path(*relative.parts)).resolve()
                        if not destination.is_relative_to(root):
                            raise APKManagerError("XAPK se pokusil zapsat mimo dočasnou složku.")
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        with bundle.open(info, "r") as src, destination.open("wb") as dst:
                            while True:
                                chunk = src.read(4 * 1024 * 1024)
                                if not chunk:
                                    break
                                dst.write(chunk)
                        if destination.stat().st_size != info.file_size:
                            raise APKManagerError(f"XAPK položka se nerozbalila úplně: {relative.name}")
                        if suffix == ".apk":
                            apk_paths.append(destination)
                        else:
                            obb_paths.append(destination)
            except zipfile.BadZipFile as exc:
                raise APKManagerError("XAPK není platný ZIP archiv.") from exc
            except (OSError, RuntimeError, NotImplementedError) as exc:
                raise APKManagerError(f"XAPK nelze přečíst nebo rozbalit: {exc}") from exc

            if not apk_paths:
                raise APKManagerError("XAPK neobsahuje žádný APK soubor.")
            if len(apk_paths) > MAX_SPLIT_APK_COUNT:
                raise APKManagerError(f"XAPK obsahuje více než {MAX_SPLIT_APK_COUNT} APK souborů.")
            manifests = [self.read_apk_manifest(path) for path in apk_paths]
            packages = {item.package for item in manifests}
            if len(packages) != 1:
                raise APKManagerError("APK soubory uvnitř XAPK patří do různých balíčků.")
            package = next(iter(packages))
            if len(apk_paths) == 1:
                apk_result = self.install_apk(serial, apk_paths[0], timeout=timeout)
            else:
                apk_result = self.install_apk_set(serial, [str(item) for item in apk_paths], timeout=timeout)

            obb_results: list[str] = []
            if obb_paths:
                remote_directory = f"/sdcard/Android/obb/{package}"
                out, err, code = self._run(
                    [self._adb(), "-s", serial, "shell", "mkdir", "-p", remote_directory], timeout=30
                )
                if code != 0:
                    raise APKManagerError(
                        "Aplikace byla nainstalována, ale Android odmítl vytvořit OBB složku: "
                        + ((out + "\n" + err).strip() or remote_directory)
                    )
                for obb in obb_paths:
                    out, err, code = self._run(
                        [self._adb(), "-s", serial, "push", str(obb), f"{remote_directory}/{obb.name}"],
                        timeout=timeout,
                    )
                    result = (out + "\n" + err).strip()
                    if code != 0 or "failed" in result.casefold() or "error" in result.casefold():
                        raise APKManagerError(
                            f"Aplikace {package} byla nainstalována, ale OBB {obb.name} se nepodařilo přenést: "
                            + (result or "ADB push selhal.")
                        )
                    obb_results.append(obb.name)
            details = [apk_result, f"XAPK balíček: {package}"]
            if obb_results:
                details.append(f"OBB přeneseno: {', '.join(obb_results)}")
            return "\n".join(details)

    def inspect_apks_archive(self, source: str | Path) -> dict[str, int | str]:
        """Validate a bundletool APK-set archive without extracting its contents."""
        archive_path = Path(source).expanduser()
        if not archive_path.is_file() or archive_path.suffix.casefold() != ".apks":
            raise APKManagerError("Vyber existující soubor s příponou .apks.")
        size = archive_path.stat().st_size
        if size <= 0 or size > MAX_APK_SIZE:
            raise APKManagerError("APK set je prázdný nebo překračuje limit 8 GiB.")
        try:
            with zipfile.ZipFile(archive_path, "r") as archive:
                infos = archive.infolist()
                if len(infos) > 100_000:
                    raise APKManagerError("APK set obsahuje příliš mnoho položek.")
                if sum(item.file_size for item in infos) > MAX_APK_UNCOMPRESSED_SIZE:
                    raise APKManagerError("Deklarovaná rozbalená velikost APK setu překračuje 16 GiB.")
                names = {item.filename for item in infos}
                if "toc.pb" not in names:
                    raise APKManagerError("Soubor .apks neobsahuje toc.pb; nejde o standardní APK set z bundletool.")
                apk_entries = 0
                for info in infos:
                    name = info.filename
                    path = PurePosixPath(name)
                    mode = (info.external_attr >> 16) & 0xFFFF
                    is_symlink = (mode & 0o170000) == 0o120000
                    if (not name or "\\" in name or path.is_absolute()
                            or any(part in {"", ".", ".."} for part in path.parts)
                            or any(":" in part for part in path.parts) or is_symlink):
                        raise APKManagerError(f"APK set obsahuje nebezpečnou cestu nebo typ položky: {name!r}")
                    if not info.is_dir() and path.suffix.casefold() == ".apk":
                        apk_entries += 1
                if apk_entries < 1:
                    raise APKManagerError("APK set neobsahuje žádný APK soubor.")
                bad_member = archive.testzip()
                if bad_member:
                    raise APKManagerError(f"APK set obsahuje poškozenou položku: {bad_member}")
        except zipfile.BadZipFile as exc:
            raise APKManagerError("Soubor .apks není platný ZIP archiv.") from exc
        except (OSError, RuntimeError, NotImplementedError) as exc:
            raise APKManagerError(f"APK set nelze přečíst: {exc}") from exc
        return {"path": str(archive_path.resolve()), "size": size, "apk_entries": apk_entries}

    def install_apks_archive(
        self, serial: str, source: str | Path, bundletool_jar: str | Path,
        java_path: str | None = None, timeout: int = 1800, allow_downgrade: bool = False,
    ) -> str:
        """Install the device-compatible APK selection from a bundletool .apks archive."""
        import shutil

        self._validate_serial(serial)
        inspection = self.inspect_apks_archive(source)
        jar = Path(bundletool_jar).expanduser()
        if not jar.is_file() or jar.suffix.casefold() != ".jar":
            raise APKManagerError("Vyber existující bundletool-all.jar.")
        if jar.stat().st_size <= 0 or jar.stat().st_size > 256 * 1024 * 1024:
            raise APKManagerError("Soubor bundletool JAR je prázdný nebo neobvykle velký.")
        try:
            with zipfile.ZipFile(jar, "r") as jar_archive:
                if "META-INF/MANIFEST.MF" not in set(jar_archive.namelist()):
                    raise APKManagerError("Vybraný JAR nemá manifest; nejde o spustitelný bundletool JAR.")
        except (zipfile.BadZipFile, OSError) as exc:
            raise APKManagerError("Vybraný bundletool JAR není platný Java archiv.") from exc
        java = str(Path(java_path).expanduser().resolve()) if java_path else shutil.which("java")
        if not java or (java_path and not Path(java).is_file()):
            raise APKManagerError("Java runtime nebyla nalezena. Nainstaluj kompatibilní JRE/JDK nebo vyber java.exe (JDK 17+ doporučeno).")
        self._require_device(serial)
        args = [
            java, "-jar", str(jar.resolve()), "install-apks",
            f"--apks={inspection['path']}", f"--device-id={serial}",
            f"--adb={self._adb()}",
        ]
        if allow_downgrade:
            args.append("--allow-downgrade")
        out, err, code = self._run(args, timeout=timeout)
        result = (out + "\n" + err).strip()
        if code != 0:
            raise APKManagerError(result or f"Instalace APK setu přes bundletool selhala (kód {code}).")
        result = result or "bundletool skončil bez chyby."
        return (
            f"{result}\nAPK set: {Path(str(inspection['path'])).name}; "
            f"APK položek: {inspection['apk_entries']}; zařízení: {serial}"
        )

    def package_info(self, serial: str, package: str) -> PackageInfo:
        self._validate_package(package)
        packages = self.list_packages(serial, third_party_only=False)
        if package not in packages:
            raise APKManagerError(f"Balíček {package} není v zařízení nainstalovaný.")
        out, err, code = self._run(
            [self._adb(), "-s", serial, "shell", "dumpsys", "package", package], timeout=45
        )
        if code != 0:
            raise APKManagerError((out + "\n" + err).strip() or "dumpsys package selhal.")
        values: dict[str, str] = {}
        for line in out.splitlines():
            line = line.strip()
            for key in ("versionName", "versionCode", "firstInstallTime", "lastUpdateTime", "installerPackageName", "codePath"):
                marker = key + "="
                if marker in line and key not in values:
                    values[key] = line.split(marker, 1)[1].split()[0].strip() if line.split(marker, 1)[1].split() else "Unknown"
        return PackageInfo(
            package=package,
            version_name=values.get("versionName", "Unknown"),
            version_code=values.get("versionCode", "Unknown"),
            first_install_time=values.get("firstInstallTime", "Unknown"),
            last_update_time=values.get("lastUpdateTime", "Unknown"),
            installer=values.get("installerPackageName", "Unknown"),
            code_path=values.get("codePath", "Unknown"),
        )

    def install_apk(
        self, serial: str, source: str | Path, timeout: int = 900,
        user_id: str | int | None = None, allow_downgrade: bool = False,
        grant_permissions: bool = False, allow_test: bool = False,
        replace: bool = True,
    ) -> str:
        """Install an APK globally or for one Android user with explicit PM flags."""
        self._require_device(serial)
        inspection = self.inspect_apk(source)
        options: list[str] = []
        if replace:
            options.append("-r")
        if allow_test:
            options.append("-t")
        if grant_permissions:
            options.append("-g")
        if allow_downgrade:
            options.append("-d")

        if user_id is None or str(user_id).strip().casefold() in {"", "all", "all-users"}:
            args = [self._adb(), "-s", serial, "install", *options, inspection.path]
            out, err, code = self._run(args, timeout=timeout)
            result = (out + "\n" + err).strip()
            if code != 0 or "success" not in result.casefold():
                raise APKManagerError(result or f"Instalace APK selhala (kód {code}).")
            return result

        try:
            user = int(str(user_id).strip())
        except (TypeError, ValueError) as exc:
            raise APKManagerError("Android user ID musí být nezáporné celé číslo nebo 'all'.") from exc
        if isinstance(user_id, bool) or user < 0 or user > 999999:
            raise APKManagerError("Android user ID musí být nezáporné celé číslo do 999999.")

        # adb install has no portable --user option across all bundled platform-tools.
        # Push to a unique temporary path and invoke PackageManager's documented --user flag.
        remote_path = f"/data/local/tmp/acid-flash-{uuid.uuid4().hex}.apk"
        adb_prefix = [self._adb(), "-s", serial]
        push_out, push_err, push_code = self._run([*adb_prefix, "push", inspection.path, remote_path], timeout=timeout)
        push_result = (push_out + "\n" + push_err).strip()
        if push_code != 0:
            raise APKManagerError(push_result or f"Přenos APK do zařízení selhal (kód {push_code}).")
        try:
            install_args = [*adb_prefix, "shell", "pm", "install", *options, "--user", str(user), remote_path]
            out, err, code = self._run(install_args, timeout=timeout)
            result = (out + "\n" + err).strip()
            if code != 0 or "success" not in result.casefold():
                raise APKManagerError(result or f"Instalace APK pro Android user {user} selhala (kód {code}).")
            return f"{result}\nCílový Android user: {user}"
        finally:
            self._run([*adb_prefix, "shell", "rm", "-f", remote_path], timeout=30)

    def launch_app(self, serial: str, package: str, timeout: int = 45) -> str:
        """Launch an installed app through Android's standard launcher category."""
        self._validate_package(package)
        # list_packages performs the serial validation and live-device check.
        packages = self.list_packages(serial, third_party_only=False)
        if package not in packages:
            raise APKManagerError(f"Balíček {package} není v zařízení nainstalovaný.")
        out, err, code = self._run(
            [self._adb(), "-s", serial, "shell", "monkey", "-p", package,
             "-c", "android.intent.category.LAUNCHER", "1"],
            timeout=timeout,
        )
        result = (out + "\n" + err).strip()
        if code != 0 or "no activities found" in result.casefold() or "monkey aborted" in result.casefold():
            raise APKManagerError(result or f"Spuštění aplikace selhalo (kód {code}).")
        return result or f"Požadavek na spuštění aplikace {package} byl předán Androidu."

    def uninstall_package(self, serial: str, package: str, user_id: int = 0,
                          keep_data: bool = False, timeout: int = 180) -> str:
        """Remove a package for a selected Android user, including preloaded apps.

        For a preloaded/system package Android may remove it only for the chosen
        user; the read-only system image remains intact. Android may refuse
        uninstall of essential or policy-protected packages.
        """
        self._validate_package(package)
        self._require_device(serial)
        if isinstance(user_id, bool) or not isinstance(user_id, int) or not 0 <= user_id <= 999999:
            raise APKManagerError("Neplatné Android user ID.")
        args = [self._adb(), "-s", serial, "shell", "pm", "uninstall", "--user", str(user_id)]
        if keep_data:
            args.append("-k")
        args.append(package)
        out, err, code = self._run(args, timeout=timeout)
        result = (out + "\n" + err).strip()
        if code != 0 or "success" not in result.casefold():
            raise APKManagerError(result or f"Odinstalace pro user {user_id} selhala (kód {code}).")
        return result

    def uninstall_user_app(self, serial: str, package: str, timeout: int = 180) -> str:
        """Backward-compatible entry point; now supports preloaded packages too."""
        return self.uninstall_package(serial, package, user_id=0, keep_data=False, timeout=timeout)
