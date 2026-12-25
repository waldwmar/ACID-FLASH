"""Inspection and compatibility planning for Android Generic Bootloader releases."""
from __future__ import annotations

import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


class GBLInspectorError(RuntimeError):
    pass


@dataclass(frozen=True)
class GBLPackageReport:
    path: str
    build_id: str | None
    production_images: tuple[str, ...]
    developer_images: tuple[str, ...]
    manifest_files: tuple[str, ...]
    project_count: int
    sha256: str
    findings: tuple[str, ...]


@dataclass(frozen=True)
class GBLDeviceFacts:
    architecture: str = ""
    android_version: str = ""
    fastboot_available: bool | None = None
    uefi_compliance_confirmed: bool | None = None
    avb_supported: bool | None = None
    ab_slot_selection_confirmed: bool | None = None
    dynamic_partitions_supported: bool | None = None
    oem_extension_requirements_known: bool | None = None


@dataclass(frozen=True)
class GBLCompatibilityReport:
    status: str
    checks: tuple[tuple[str, str], ...]
    note: str


class GBLInspector:
    PROD_RE = re.compile(r"^signed-gbl-img-(.+)\.zip$", re.I)

    @classmethod
    def inspect_release_zip(cls, path: str | Path) -> GBLPackageReport:
        source = Path(path).expanduser().resolve()
        if not source.is_file() or source.stat().st_size > 1024 * 1024 * 1024:
            raise GBLInspectorError("GBL ZIP nebyl nalezen nebo překračuje limit 1 GB.")
        import hashlib
        digest = hashlib.sha256()
        with source.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        try:
            with zipfile.ZipFile(source) as zf:
                infos = zf.infolist()
                if len(infos) > 10000:
                    raise GBLInspectorError("GBL ZIP má příliš mnoho položek.")
                names = []
                for info in infos:
                    p = Path(info.filename)
                    if p.is_absolute() or ".." in p.parts:
                        raise GBLInspectorError("GBL ZIP obsahuje nebezpečnou cestu.")
                    if info.file_size > 512 * 1024 * 1024:
                        raise GBLInspectorError("GBL ZIP obsahuje položku větší než 512 MB.")
                    names.append(info.filename)
                production = tuple(n for n in names if re.fullmatch(r"signed-gbl-img-.+\.zip", Path(n).name, re.I))
                developer = tuple(n for n in names if Path(n).name == "gbl_aarch64_dev.efi")
                manifests = tuple(n for n in names if Path(n).name.startswith("manifest_") and n.endswith(".xml"))
                build_id = None
                if production:
                    m = cls.PROD_RE.match(Path(production[0]).name)
                    build_id = m.group(1) if m else None
                project_count = 0
                for manifest in manifests[:2]:
                    try:
                        root = ET.fromstring(zf.read(manifest))
                        project_count = max(project_count, len(root.findall(".//project")))
                    except ET.ParseError:
                        pass
                findings = []
                if not production:
                    findings.append("Chybí soubor signed-gbl-img-<BUILD_ID>.zip; balík nelze označit za produkční release.")
                if not manifests:
                    findings.append("Chybí manifest_<BUILD_ID>.xml; přesné zopakování buildů nebude doloženo.")
                if developer:
                    findings.append("Balík obsahuje i necertifikovaný developerský EFI obraz; nezaměňuj jej za produkční signed image.")
                findings.append("Inspekce ověřuje pouze strukturu ZIP a SHA-256; kryptografickou certifikaci obrazu tím nepotvrzuje.")
                return GBLPackageReport(
                    str(source), build_id, production, developer, manifests,
                    project_count, digest.hexdigest(), tuple(findings)
                )
        except zipfile.BadZipFile as exc:
            raise GBLInspectorError("Soubor není platný ZIP.") from exc

    @staticmethod
    def assess_device(facts: GBLDeviceFacts) -> GBLCompatibilityReport:
        checks: list[tuple[str, str]] = []
        checks.append(("Architektura", "ARM64" if "arm64" in facts.architecture.casefold() or "aarch64" in facts.architecture.casefold() else "Neověřeno / mimo ARM64"))
        version = facts.android_version.strip()
        android16 = False
        if version:
            match = re.match(r"(\d+)", version)
            android16 = bool(match and int(match.group(1)) >= 16)
        checks.append(("Doporučení od Androidu 16", "Relevantní: ARM64 zařízení" if android16 and ("arm64" in facts.architecture.casefold() or "aarch64" in facts.architecture.casefold()) else "Není potvrzeno / netýká se této kombinace"))
        for label, value in (
            ("UEFI compliance", facts.uefi_compliance_confirmed),
            ("Android Verified Boot (AVB)", facts.avb_supported),
            ("Fastboot režim/protokol", facts.fastboot_available),
            ("A/B slot selection", facts.ab_slot_selection_confirmed),
            ("Dynamické oddíly", facts.dynamic_partitions_supported),
            ("OEM rozšíření", facts.oem_extension_requirements_known),
        ):
            checks.append((label, "Potvrzeno" if value is True else "Nepotvrzeno" if value is False else "Neznámé"))
        required = (
            facts.uefi_compliance_confirmed,
            facts.avb_supported,
            facts.fastboot_available,
            facts.ab_slot_selection_confirmed,
            facts.dynamic_partitions_supported,
        )
        if all(value is True for value in required):
            status = "Předběžně splněno"
        elif any(value is False for value in required):
            status = "Nesplňuje nebo není kompatibilní"
        else:
            status = "Nelze potvrdit"
        note = (
            "GBL není univerzální bootloader pro libovolný telefon. Kompatibilitu musí potvrdit výrobce/partner "
            "pro konkrétní firmware a board. Z ADB property nelze spolehlivě prokázat UEFI implementaci ani certifikaci. "
            "ACID FLASH proto tento report nepoužívá k automatickému flashování."
        )
        return GBLCompatibilityReport(status, tuple(checks), note)
