"""Read-only static inspection of APK, ZIP, PE, RAR, 7z and script artifacts.

This module never extracts archives, executes binaries, installs packages, or
contacts a remote service. Findings are indicators for manual review, not a
malware verdict or a guarantee that a signature is valid.
"""
from __future__ import annotations

import hashlib
import os
import re
import json
import shutil
import subprocess
import stat
import struct
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Iterable
import xml.etree.ElementTree as ET


ANDROID_NS = "http://schemas.android.com/apk/res/android"
ANDROID = f"{{{ANDROID_NS}}}"


class ArtifactInspectionError(RuntimeError):
    """The selected artifact could not be inspected safely."""


@dataclass(frozen=True)
class ArtifactFinding:
    code: str
    severity: str
    message: str


@dataclass(frozen=True)
class ArtifactReport:
    path: str
    filename: str
    kind: str
    size: int
    sha256: str
    package: str = ""
    version_name: str = ""
    version_code: str = ""
    min_sdk: str = ""
    target_sdk: str = ""
    permissions: tuple[str, ...] = ()
    payload_files: tuple[str, ...] = ()
    code_markers: tuple[str, ...] = ()
    findings: tuple[ArtifactFinding, ...] = ()
    architecture: str = ""
    signature_metadata_present: bool = False
    signature_status: str = "Not checked"
    signer_subject: str = ""
    signature_message: str = ""
    archive_entry_count: int = 0
    inspection_notes: tuple[str, ...] = ()


class ArtifactInspector:
    MAX_FILE_SIZE = 2 * 1024 * 1024 * 1024
    MAX_ARCHIVE_ENTRIES = 25000
    MAX_ARCHIVE_UNCOMPRESSED = 1024 * 1024 * 1024
    MAX_MANIFEST_SIZE = 4 * 1024 * 1024
    MAX_SCRIPT_SCAN_SIZE = 1024 * 1024
    MAX_CODE_MARKERS = 30

    SENSITIVE_PERMISSIONS = {
        "android.permission.MANAGE_EXTERNAL_STORAGE": "Široký přístup ke sdílenému úložišti.",
        "android.permission.WRITE_SECURE_SETTINGS": "Změny chráněných systémových nastavení.",
        "android.permission.READ_LOGS": "Čtení systémových logů.",
        "android.permission.DUMP": "Přístup k systémovým diagnostickým výpisům.",
        "android.permission.SYSTEM_ALERT_WINDOW": "Zobrazování překryvných oken.",
        "android.permission.REQUEST_INSTALL_PACKAGES": "Možnost vyžádat instalaci APK.",
        "android.permission.QUERY_ALL_PACKAGES": "Široká viditelnost nainstalovaných balíčků.",
        "android.permission.READ_PHONE_STATE": "Přístup k identifikátorům/stavu telefonu podle verze Androidu.",
        "android.permission.RECORD_AUDIO": "Přístup k mikrofonu.",
        "android.permission.CAMERA": "Přístup ke kameře.",
        "android.permission.ACCESS_FINE_LOCATION": "Přesná poloha.",
        "android.permission.READ_SMS": "Čtení SMS.",
        "android.permission.SEND_SMS": "Odesílání SMS.",
    }
    PAYLOAD_SUFFIXES = {
        ".exe", ".msi", ".dll", ".sys", ".cat", ".inf", ".bat", ".cmd",
        ".ps1", ".sh", ".apk", ".jar", ".so", ".bin", ".img",
    }
    SCRIPT_MARKERS = (
        ("SCRIPT_NETWORK_DOWNLOAD", re.compile(r"(?:invoke-webrequest|invoke-restmethod|curl\s|wget\s)", re.I), "Skript obsahuje příkaz pro síťové stažení."),
        ("SCRIPT_REMOTE_PIPE", re.compile(r"(?:curl|wget)[^\n|]*\|\s*(?:bash|sh|pwsh|powershell)", re.I), "Skript může předávat stažený obsah přímo interpreteru."),
        ("SCRIPT_DESTRUCTIVE_DISK", re.compile(r"(?:fastboot\s+(?:erase|flash)|\bdd\s+if=|\bmkfs\.|\bdiskpart\b|\bformat\s+[a-z]:)", re.I), "Skript obsahuje příkaz, který může měnit nebo mazat disk/oddíl."),
        ("SCRIPT_DEVICE_RESET", re.compile(r"(?:adb\s+shell\s+(?:recovery\s+--wipe_data|pm\s+clear)|fastboot\s+-s\s+\S+\s+erase\s+userdata|wipe_data)", re.I), "Skript obsahuje příkaz pro reset nebo odstranění dat zařízení."),
        ("SCRIPT_SECURITY_POLICY", re.compile(r"(?:bcdedit|reg\s+add|set-executionpolicy|disable-defender|add-mppreference)", re.I), "Skript může měnit bezpečnostní nastavení Windows."),
    )

    def __init__(self, *, max_file_size: int | None = None, platform_name: str | None = None,
                 powershell_path: str | None = None, runner=None):
        self.max_file_size = int(max_file_size or self.MAX_FILE_SIZE)
        self.platform_name = platform_name or os.name
        self.powershell_path = powershell_path or shutil.which("powershell.exe") or shutil.which("pwsh")
        self._runner = runner or subprocess.run

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(4 * 1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _safe_member_name(name: str) -> bool:
        normalized = name.replace("\\", "/")
        path = PurePosixPath(normalized)
        return not (normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized)
                    or ".." in path.parts or "\x00" in normalized)

    @staticmethod
    def _read_len8(data: bytes, pos: int) -> tuple[int, int]:
        if pos >= len(data):
            raise ValueError("Truncated UTF-8 length")
        value = data[pos]
        if value & 0x80:
            if pos + 1 >= len(data):
                raise ValueError("Truncated UTF-8 length")
            return ((value & 0x7F) << 8) | data[pos + 1], pos + 2
        return value, pos + 1

    @staticmethod
    def _read_len16(data: bytes, pos: int) -> tuple[int, int]:
        if pos + 2 > len(data):
            raise ValueError("Truncated UTF-16 length")
        value = struct.unpack_from("<H", data, pos)[0]
        if value & 0x8000:
            if pos + 4 > len(data):
                raise ValueError("Truncated UTF-16 length")
            second = struct.unpack_from("<H", data, pos + 2)[0]
            return ((value & 0x7FFF) << 16) | second, pos + 4
        return value, pos + 2

    @classmethod
    def _parse_binary_xml(cls, data: bytes) -> str:
        """Decode Android binary XML into text while preserving element nesting."""
        if len(data) < 8 or struct.unpack_from("<H", data, 0)[0] != 0x0003:
            raise ValueError("Not Android binary XML")
        strings: list[str] = []
        root: ET.Element | None = None
        stack: list[ET.Element] = []
        off = 8
        while off + 8 <= len(data):
            chunk_type, header_size, chunk_size = struct.unpack_from("<HHI", data, off)
            if chunk_size < 8 or off + chunk_size > len(data):
                raise ValueError("Invalid Android XML chunk bounds")
            if chunk_type == 0x0001:
                if header_size < 28:
                    raise ValueError("Invalid string pool header")
                string_count = struct.unpack_from("<I", data, off + 8)[0]
                flags = struct.unpack_from("<I", data, off + 16)[0]
                strings_start = struct.unpack_from("<I", data, off + 20)[0]
                if string_count > 100000 or header_size + string_count * 4 > chunk_size:
                    raise ValueError("Invalid string pool size")
                base = off + strings_start
                for index in range(string_count):
                    rel = struct.unpack_from("<I", data, off + header_size + index * 4)[0]
                    pos = base + rel
                    if pos >= off + chunk_size:
                        raise ValueError("String offset outside pool")
                    if flags & 0x100:
                        _, pos = cls._read_len8(data, pos)
                        length, pos = cls._read_len8(data, pos)
                        if pos + length > off + chunk_size:
                            raise ValueError("UTF-8 string outside string pool")
                        value = data[pos:pos + length].decode("utf-8", "replace")
                    else:
                        length, pos = cls._read_len16(data, pos)
                        if pos + length * 2 > off + chunk_size:
                            raise ValueError("UTF-16 string outside string pool")
                        value = data[pos:pos + length * 2].decode("utf-16le", "replace")
                    strings.append(value)
            elif chunk_type == 0x0102:
                if chunk_size < 36:
                    raise ValueError("Invalid start-element chunk")
                name_index = struct.unpack_from("<I", data, off + 20)[0]
                attr_start = struct.unpack_from("<H", data, off + 24)[0]
                attr_size = struct.unpack_from("<H", data, off + 26)[0]
                attr_count = struct.unpack_from("<H", data, off + 28)[0]
                if name_index >= len(strings) or attr_size < 20 or attr_count > 2048:
                    raise ValueError("Invalid element attributes")
                tag = strings[name_index]
                attrs: dict[str, str] = {}
                attr_pos = off + 16 + attr_start
                for _ in range(attr_count):
                    if attr_pos + 20 > off + chunk_size:
                        raise ValueError("Attribute outside XML chunk")
                    name_idx = struct.unpack_from("<I", data, attr_pos + 4)[0]
                    raw_idx = struct.unpack_from("<I", data, attr_pos + 8)[0]
                    value_type = data[attr_pos + 15]
                    value_data = struct.unpack_from("<I", data, attr_pos + 16)[0]
                    if name_idx >= len(strings):
                        raise ValueError("Invalid attribute name")
                    attr_name = strings[name_idx]
                    if raw_idx != 0xFFFFFFFF and raw_idx < len(strings):
                        value = strings[raw_idx]
                    elif value_type == 0x03 and value_data < len(strings):
                        value = strings[value_data]
                    elif value_type == 0x12:
                        value = "true" if value_data else "false"
                    elif value_type in (0x10, 0x11):
                        value = str(value_data)
                    else:
                        value = ""
                    attrs[attr_name] = value
                    attr_pos += attr_size
                element_attrs = {
                    key if key == "package" else ANDROID + key: value
                    for key, value in attrs.items()
                }
                element = ET.Element(tag, element_attrs)
                if stack:
                    stack[-1].append(element)
                elif root is None:
                    root = element
                else:
                    raise ValueError("Android XML contains multiple root elements")
                stack.append(element)
            elif chunk_type == 0x0103:
                if stack:
                    stack.pop()
            off += chunk_size
        if root is None or root.tag != "manifest":
            raise ValueError("Android XML has no manifest root")
        ET.register_namespace("android", ANDROID_NS)
        return ET.tostring(root, encoding="unicode")

    @classmethod
    def _manifest_text(cls, data: bytes) -> str:
        if len(data) > cls.MAX_MANIFEST_SIZE:
            raise ValueError("AndroidManifest.xml překračuje limit 4 MiB.")
        if data.lstrip().startswith(b"<"):
            return data.decode("utf-8-sig", "strict")
        return cls._parse_binary_xml(data)

    @classmethod
    def _parse_manifest(cls, text: str) -> dict:
        root = ET.fromstring(text)
        if root.tag != "manifest":
            raise ValueError("Kořenový element není manifest")
        sdk = root.find("uses-sdk")
        app = root.find("application")
        permissions = tuple(dict.fromkeys(
            child.attrib.get(ANDROID + "name", "") for child in list(root)
            if child.tag in {"uses-permission", "uses-permission-sdk-23", "uses-permission-sdk-m"}
            and child.attrib.get(ANDROID + "name")
        ))
        components = []
        if app is not None:
            for child in list(app):
                if child.tag not in {"activity", "activity-alias", "service", "receiver", "provider"}:
                    continue
                components.append({
                    "name": child.attrib.get(ANDROID + "name", "Neznámý komponent"),
                    "exported": child.attrib.get(ANDROID + "exported", "").casefold() == "true",
                    "exported_present": ANDROID + "exported" in child.attrib,
                    "permission": child.attrib.get(ANDROID + "permission", ""),
                    "has_intent_filter": child.find("intent-filter") is not None,
                    "kind": child.tag,
                })
        return {
            "package": root.attrib.get("package", ""),
            "version_name": root.attrib.get(ANDROID + "versionName", ""),
            "version_code": root.attrib.get(ANDROID + "versionCode", ""),
            "min_sdk": sdk.attrib.get(ANDROID + "minSdkVersion", "") if sdk is not None else "",
            "target_sdk": sdk.attrib.get(ANDROID + "targetSdkVersion", "") if sdk is not None else "",
            "permissions": permissions,
            "shared_user_id": root.attrib.get(ANDROID + "sharedUserId", ""),
            "components": tuple(components),
        }

    @staticmethod
    def _dex_strings(data: bytes) -> list[str]:
        if not data.startswith(b"dex\n") or len(data) < 0x70:
            return []
        try:
            count, offset = struct.unpack_from("<II", data, 0x38)
            if count > 250000 or offset + count * 4 > len(data):
                return []
            values = []
            for index in range(count):
                pos = struct.unpack_from("<I", data, offset + index * 4)[0]
                if pos >= len(data):
                    continue
                # Skip UTF-16 length ULEB128. The decoded UTF-8 payload is NUL terminated.
                shift = 0
                while pos < len(data):
                    byte = data[pos]
                    pos += 1
                    if not byte & 0x80:
                        break
                    shift += 7
                    if shift > 28:
                        raise ValueError("Invalid DEX ULEB128")
                end = data.find(b"\0", pos)
                if end >= pos:
                    values.append(data[pos:end].decode("utf-8", "replace"))
            return values
        except (ValueError, struct.error):
            return []

    @classmethod
    def _inspect_apk(cls, archive: zipfile.ZipFile, filename: str, findings: list[ArtifactFinding]) -> dict:
        try:
            info = archive.getinfo("AndroidManifest.xml")
            if info.file_size > cls.MAX_MANIFEST_SIZE:
                raise ValueError("AndroidManifest.xml překračuje limit 4 MiB.")
            manifest = cls._parse_manifest(cls._manifest_text(archive.read(info)))
        except (KeyError, ValueError, UnicodeDecodeError, ET.ParseError, zipfile.BadZipFile) as exc:
            findings.append(ArtifactFinding("APK_MANIFEST_UNREADABLE", "warning", f"Manifest APK nelze spolehlivě přečíst: {exc}"))
            manifest = {}

        for permission in manifest.get("permissions", ()):
            if permission in cls.SENSITIVE_PERMISSIONS:
                findings.append(ArtifactFinding(
                    "APK_SENSITIVE_PERMISSION", "warning",
                    f"{permission}: {cls.SENSITIVE_PERMISSIONS[permission]} Oprávnění samo o sobě nedokazuje škodlivé chování.",
                ))
        target = manifest.get("target_sdk", "")
        try:
            if target and int(target) < 26:
                findings.append(ArtifactFinding("APK_LEGACY_TARGET", "warning", f"APK cílí na starší Android API {target}; může používat zastaralé bezpečnostní modely."))
        except ValueError:
            pass
        if manifest.get("shared_user_id"):
            findings.append(ArtifactFinding("APK_SHARED_UID", "warning", "Manifest deklaruje sharedUserId; instalace může vyžadovat odpovídající systémový podpis / privilegia."))
        for component in manifest.get("components", ()):
            if component["exported"] and not component["permission"]:
                findings.append(ArtifactFinding("APK_EXPORTED_COMPONENT", "warning", f"Exportovaný komponent bez vlastního permission: {component['name']}. Zkontroluj veřejné vstupy."))
            if component["kind"] == "service" and component["permission"] == "android.permission.BIND_ACCESSIBILITY_SERVICE":
                findings.append(ArtifactFinding("APK_ACCESSIBILITY_SERVICE", "warning", f"APK deklaruje Accessibility Service: {component['name']}. Přístupnost může umožnit čtení/ovládání UI podle konfigurace služby."))

        dex_values: list[str] = []
        dex_bytes_scanned = 0
        for member in archive.infolist():
            if (re.fullmatch(r"classes\d*\.dex", member.filename)
                    and member.file_size <= 100 * 1024 * 1024
                    and dex_bytes_scanned + member.file_size <= 150 * 1024 * 1024):
                try:
                    dex_values.extend(cls._dex_strings(archive.read(member)))
                    dex_bytes_scanned += member.file_size
                except (OSError, RuntimeError, zipfile.BadZipFile):
                    pass
        all_text = "\n".join(dex_values).casefold()
        markers = []
        marker_groups = {
            "FRP / activation wording": ("frp", "factory reset protection", "google account"),
            "token / IMEI service wording": ("imei", "token_generated", "cmd_unlock"),
            "account credential wording": ("password", "auth_token", "account recovery"),
        }
        for label, terms in marker_groups.items():
            if sum(term in all_text for term in terms) >= 2:
                markers.append(label)
        if "token / IMEI service wording" in markers:
            findings.append(ArtifactFinding("APK_SERVICE_TOKEN_MARKERS", "warning", "Statické DEX řetězce obsahují kombinaci IMEI/token/unlock výrazů. Jde o indicii, nikoli důkaz funkčního odemykání."))
        if "FRP / activation wording" in markers:
            findings.append(ArtifactFinding("APK_FRP_MARKERS", "warning", "Statické DEX řetězce obsahují FRP/účetní výrazy. Inspektor neprovádí ani nedoporučuje obcházení ochrany."))

        v1_signature = any(name.upper().startswith("META-INF/") and name.upper().endswith((".RSA", ".DSA", ".EC")) for name in archive.namelist())
        if not v1_signature:
            findings.append(ArtifactFinding("APK_SIGNATURE_NOT_ASSESSED", "info", "Nenašel se v1 META-INF podpisový soubor. APK může používat v2/v3 podpisový blok; kryptografická platnost zde není ověřena."))
        return {**manifest, "code_markers": tuple(markers), "signature_metadata_present": v1_signature}

    @classmethod
    def _inspect_zip(cls, path: Path, findings: list[ArtifactFinding]) -> dict:
        payload_files: list[str] = []
        notes: list[str] = []
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if len(infos) > cls.MAX_ARCHIVE_ENTRIES:
                raise ArtifactInspectionError(f"Archiv překračuje limit {cls.MAX_ARCHIVE_ENTRIES} položek.")
            total_uncompressed = sum(max(0, item.file_size) for item in infos)
            if total_uncompressed > cls.MAX_ARCHIVE_UNCOMPRESSED:
                findings.append(ArtifactFinding("ARCHIVE_SIZE_LIMIT", "high", "Součet rozbalených velikostí překračuje bezpečný limit; CRC a obsahové skeny nebyly spuštěny."))
                return {"archive_entry_count": len(infos), "payload_files": (), "inspection_notes": ("Obsah archivu nebyl dekomprimován kvůli limitu velikosti.",)}
            seen: set[str] = set()
            skip_crc = False
            for item in infos:
                name = item.filename
                if not cls._safe_member_name(name):
                    skip_crc = True
                    findings.append(ArtifactFinding("ARCHIVE_PATH_TRAVERSAL", "high", f"Nebezpečná cesta v archivu: {name[:180]}"))
                normalized = name.replace("\\", "/").casefold()
                if normalized in seen:
                    findings.append(ArtifactFinding("ARCHIVE_DUPLICATE_PATH", "warning", f"Duplicitní cesta v archivu: {name[:180]}"))
                seen.add(normalized)
                mode = (item.external_attr >> 16) & 0xFFFF
                if stat.S_ISLNK(mode):
                    findings.append(ArtifactFinding("ARCHIVE_SYMLINK", "warning", f"Archiv obsahuje symbolický odkaz: {name[:180]}"))
                if Path(name).suffix.casefold() in cls.PAYLOAD_SUFFIXES and not name.endswith("/"):
                    payload_files.append(name)
                if item.file_size and item.compress_size == 0:
                    findings.append(ArtifactFinding("ARCHIVE_SUSPICIOUS_RATIO", "warning", f"Neobvyklý kompresní poměr u {name[:180]}."))
                elif item.compress_size and item.file_size / item.compress_size > 500:
                    skip_crc = True
                    findings.append(ArtifactFinding("ARCHIVE_SUSPICIOUS_RATIO", "warning", f"Velmi vysoký kompresní poměr u {name[:180]}. CRC kontrola byla kvůli bezpečnostnímu limitu přeskočena."))
            if not skip_crc:
                try:
                    bad = archive.testzip()
                    if bad:
                        findings.append(ArtifactFinding("ARCHIVE_CRC_ERROR", "high", f"CRC kontrola selhala u položky {bad[:180]}."))
                except (RuntimeError, NotImplementedError, zipfile.BadZipFile, OSError) as exc:
                    findings.append(ArtifactFinding("ARCHIVE_CONTENT_UNREADABLE", "warning", f"CRC/obsahová kontrola nebyla dokončena: {exc}"))
            # Static script scan only. No member is extracted or executed.
            for item in infos:
                suffix = PurePosixPath(item.filename.replace("\\", "/")).suffix.casefold()
                if suffix not in {".sh", ".bat", ".cmd", ".ps1", ".py"} or item.file_size > cls.MAX_SCRIPT_SCAN_SIZE:
                    continue
                try:
                    content = archive.read(item).decode("utf-8", "replace")
                except (OSError, RuntimeError, zipfile.BadZipFile):
                    continue
                for code, pattern, message in cls.SCRIPT_MARKERS:
                    if pattern.search(content):
                        findings.append(ArtifactFinding(code, "warning", f"{item.filename}: {message}"))
            return {"archive_entry_count": len(infos), "payload_files": tuple(payload_files), "inspection_notes": tuple(notes)}

    @staticmethod
    def _inspect_pe(data: bytes, findings: list[ArtifactFinding], file_size: int | None = None) -> dict:
        if len(data) < 0x40:
            raise ArtifactInspectionError("PE soubor je příliš krátký.")
        pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
        if pe_offset + 24 > len(data) or data[pe_offset:pe_offset + 4] != b"PE\0\0":
            raise ArtifactInspectionError("Soubor má MZ hlavičku, ale platná PE hlavička nebyla nalezena.")
        machine = struct.unpack_from("<H", data, pe_offset + 4)[0]
        optional_size = struct.unpack_from("<H", data, pe_offset + 20)[0]
        optional = pe_offset + 24
        if optional + optional_size > len(data) or optional_size < 96:
            raise ArtifactInspectionError("PE optional header je neúplná.")
        magic = struct.unpack_from("<H", data, optional)[0]
        architecture = {0x014C: "x86", 0x8664: "x86-64", 0xAA64: "ARM64", 0x01C4: "ARM"}.get(machine, f"unknown ({machine:#x})")
        directory_offset = optional + (96 if magic == 0x10B else 112 if magic == 0x20B else optional_size)
        cert_offset = cert_size = 0
        if magic in (0x10B, 0x20B) and directory_offset + 8 * 5 <= optional + optional_size:
            cert_offset, cert_size = struct.unpack_from("<II", data, directory_offset + 8 * 4)
        present = bool(cert_offset and cert_size and cert_offset + cert_size <= (file_size if file_size is not None else len(data)))
        if present:
            findings.append(ArtifactFinding("PE_SIGNATURE_METADATA_PRESENT", "info", "PE obsahuje Authenticode certifikační tabulku; její platnost se ověřuje samostatně přes Windows trust APIs."))
        else:
            findings.append(ArtifactFinding("PE_SIGNATURE_METADATA_ABSENT", "warning", "PE certifikační tabulka nebyla nalezena; ověř podpis u vydavatele nebo použij ověřený distribuční zdroj."))
        return {"architecture": architecture, "signature_metadata_present": present}

    def _verify_authenticode(self, path: Path) -> tuple[str, str, str]:
        """Verify a PE signature using Windows trust APIs via PowerShell, if available.

        The target executable is passed only as a path to Get-AuthenticodeSignature;
        it is never launched. Non-Windows systems report that verification is unavailable.
        """
        if self.platform_name != "nt":
            return "Not checked (Windows only)", "", "Kryptografické ověření Authenticode je dostupné pouze ve Windows."
        if not self.powershell_path:
            return "Unavailable", "", "PowerShell nebyl nalezen; podpis nebyl ověřen."
        literal_path = str(path).replace("'", "''")
        script = (
            f"$s = Get-AuthenticodeSignature -LiteralPath '{literal_path}'; "
            "$subject = ''; $thumb = ''; "
            "if ($s.SignerCertificate) { $subject = $s.SignerCertificate.Subject; $thumb = $s.SignerCertificate.Thumbprint }; "
            "[pscustomobject]@{Status=[string]$s.Status; Message=[string]$s.StatusMessage; "
            "SignerSubject=$subject; Thumbprint=$thumb} | ConvertTo-Json -Compress"
        )
        try:
            result = self._runner(
                [self.powershell_path, "-NoProfile", "-NonInteractive", "-Command", script],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return "Unavailable", "", f"Ověření Authenticode selhalo: {exc}"
        if result.returncode != 0:
            return "Unknown", "", (result.stderr or result.stdout or "PowerShell verification failed.").strip()
        try:
            payload = json.loads((result.stdout or "").strip())
            if not isinstance(payload, dict):
                raise ValueError("Invalid PowerShell JSON")
        except (ValueError, json.JSONDecodeError) as exc:
            return "Unknown", "", f"Výstup PowerShellu nelze parsovat: {exc}"
        status = str(payload.get("Status") or "Unknown")
        subject = str(payload.get("SignerSubject") or "")
        message = str(payload.get("Message") or "")
        return status, subject, message

    def inspect(self, source_path: str | os.PathLike[str]) -> ArtifactReport:
        path = Path(source_path).expanduser()
        if not path.is_file() or path.is_symlink():
            raise ArtifactInspectionError("Vybraný soubor neexistuje nebo není běžný soubor.")
        path = path.resolve()
        size = path.stat().st_size
        if size <= 0 or size > self.max_file_size:
            raise ArtifactInspectionError(f"Soubor je prázdný nebo překračuje limit {self.max_file_size} bajtů.")
        findings: list[ArtifactFinding] = []
        name = path.name
        if re.search(r"(?:crack|license[ _-]?key|frp[ _-]?bypass|activation[ _-]?bypass)", name, re.I):
            findings.append(ArtifactFinding("PROVENANCE_UNVERIFIED", "high", "Název naznačuje crack nebo obcházení ochrany; původ a integrita distribuce nejsou ověřené."))
        digest = self._sha256(path)
        with path.open("rb") as handle:
            head = handle.read(16)
        data: dict = {}
        signature_status = "Not checked"
        signer_subject = ""
        signature_message = ""
        if head.startswith(b"MZ"):
            kind = "PE executable"
            with path.open("rb") as handle:
                data = self._inspect_pe(handle.read(min(size, 16 * 1024 * 1024)), findings, file_size=size)
            signature_status, signer_subject, signature_message = self._verify_authenticode(path)
            if signature_status.casefold() == "valid":
                findings.append(ArtifactFinding("PE_SIGNATURE_VALID", "info", f"Windows ověřil platný Authenticode podpis: {signer_subject or 'podepisující certifikát bez Subject'}."))
            elif signature_status.casefold() == "hashmismatch":
                findings.append(ArtifactFinding("PE_SIGNATURE_HASH_MISMATCH", "high", "Windows zjistil nesoulad hash hodnoty Authenticode podpisu."))
            elif signature_status.casefold() == "notsigned":
                findings.append(ArtifactFinding("PE_NOT_SIGNED", "warning", "Windows nepotvrdil Authenticode podpis."))
            elif signature_status not in {"Not checked (Windows only)", "Unavailable"}:
                findings.append(ArtifactFinding("PE_SIGNATURE_NOT_TRUSTED", "warning", f"Authenticode status {signature_status}: {signature_message}"))
        elif head.startswith(b"Rar!\x1a\x07"):
            kind = "RAR archive"
            findings.append(ArtifactFinding("ARCHIVE_NOT_EXPANDED", "info", "RAR byl identifikován podle signatury; obsah nebyl rozbalen ani spuštěn."))
        elif head.startswith(b"7z\xbc\xaf\x27\x1c"):
            kind = "7-Zip archive"
            findings.append(ArtifactFinding("ARCHIVE_NOT_EXPANDED", "info", "7-Zip byl identifikován podle signatury; obsah nebyl rozbalen ani spuštěn."))
        elif zipfile.is_zipfile(path):
            kind = "APK" if path.suffix.casefold() == ".apk" else "ZIP"
            data.update(self._inspect_zip(path, findings))
            if kind == "APK":
                with zipfile.ZipFile(path) as archive:
                    data.update(self._inspect_apk(archive, name, findings))
            elif re.search(r"(?:crack|license[ _-]?key)", name, re.I) and not data.get("payload_files"):
                findings.append(ArtifactFinding("ARCHIVE_METADATA_ONLY", "warning", "Archiv neobsahuje zjištěný instalační nebo spustitelný payload; může jít pouze o metadata / obrázky / torrent."))
        elif head.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
            kind = "OLE/MSI container" if path.suffix.casefold() == ".msi" else "OLE compound file"
            findings.append(ArtifactFinding("OLE_CONTENT_NOT_PARSED", "info", "OLE/Compound File byl identifikován podle signatury; vnitřní streamy nebyly extrahovány ani spouštěny."))
        elif path.suffix.casefold() in {".sh", ".bat", ".cmd", ".ps1", ".py"}:
            kind = "Script"
            if size > self.MAX_SCRIPT_SCAN_SIZE:
                findings.append(ArtifactFinding("SCRIPT_SCAN_LIMIT", "warning", "Skript překračuje limit statického skenu 1 MiB."))
            else:
                text = path.read_text(encoding="utf-8", errors="replace")
                for code, pattern, message in self.SCRIPT_MARKERS:
                    if pattern.search(text):
                        findings.append(ArtifactFinding(code, "warning", message))
        else:
            kind = "Unknown file"
            findings.append(ArtifactFinding("FILE_TYPE_UNKNOWN", "info", "Typ souboru nebyl rozpoznán podle známé signatury."))
        return ArtifactReport(
            path=str(path), filename=name, kind=kind, size=size, sha256=digest,
            package=str(data.get("package", "")), version_name=str(data.get("version_name", "")),
            version_code=str(data.get("version_code", "")), min_sdk=str(data.get("min_sdk", "")),
            target_sdk=str(data.get("target_sdk", "")), permissions=tuple(data.get("permissions", ())),
            payload_files=tuple(data.get("payload_files", ())), code_markers=tuple(data.get("code_markers", ())),
            findings=tuple(findings), architecture=str(data.get("architecture", "")),
            signature_metadata_present=bool(data.get("signature_metadata_present", False)),
            signature_status=signature_status, signer_subject=signer_subject, signature_message=signature_message,
            archive_entry_count=int(data.get("archive_entry_count", 0)),
            inspection_notes=tuple(data.get("inspection_notes", ())),
        )

    @staticmethod
    def format_report(report: ArtifactReport) -> str:
        lines = [
            "ACID FLASH – STATICKÁ KONTROLA SOUBORU",
            "=" * 58,
            f"Soubor: {report.filename}", f"Typ: {report.kind}",
            f"Velikost: {report.size:,} B", f"SHA-256: {report.sha256}",
        ]
        if report.package:
            lines.extend((f"Package: {report.package}", f"Verze: {report.version_name or '—'} ({report.version_code or '—'})",
                          f"Android SDK: min {report.min_sdk or '—'} / target {report.target_sdk or '—'}"))
        if report.architecture:
            lines.append(f"Architektura: {report.architecture}")
        if report.kind == "PE executable":
            lines.append(f"Authenticode status: {report.signature_status}")
            if report.signer_subject:
                lines.append(f"Podepisující: {report.signer_subject}")
            if report.signature_message:
                lines.append(f"Podpisová zpráva: {report.signature_message}")
        if report.kind in {"ZIP", "APK"}:
            lines.append(f"Položky archivu: {report.archive_entry_count}")
        if report.permissions:
            lines.append("\nOprávnění:")
            lines.extend(f"  • {item}" for item in report.permissions)
        if report.payload_files:
            lines.append("\nVnořené spustitelné / servisní soubory:")
            lines.extend(f"  • {item}" for item in report.payload_files[:200])
        if report.code_markers:
            lines.append("\nStatické textové indicie (nejsou důkazem funkce):")
            lines.extend(f"  • {item}" for item in report.code_markers)
        lines.append("\nNálezy:")
        if report.findings:
            lines.extend(f"  [{item.severity.upper()}] {item.code}: {item.message}" for item in report.findings)
        else:
            lines.append("  Žádné automatické indicie nebyly nalezeny.")
        lines.extend(("", "Omezení: statická kontrola není antivirový sken ani certifikace bezpečnosti.",
                      "Soubor nebyl spuštěn, nainstalován ani odeslán na internet."))
        return "\n".join(lines)
