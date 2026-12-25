"""Safe ROM/archive inspection. This module never extracts or flashes files."""
from __future__ import annotations

import re
import tarfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path


PARTITION_HINTS = (
    "boot", "init_boot", "vendor_boot", "recovery", "dtbo", "vbmeta", "system",
    "vendor", "product", "odm", "super", "userdata", "metadata", "persist",
    "modem", "radio", "abl", "xbl",
)
MAX_METADATA_BYTES = 1024 * 1024


@dataclass
class RomReport:
    path: str
    file_type: str
    size_bytes: int
    entries: list[tuple[str, int]] = field(default_factory=list)
    payload_found: bool = False
    partition_images: list[str] = field(default_factory=list)
    target_devices: list[str] = field(default_factory=list)
    target_products: list[str] = field(default_factory=list)
    metadata: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    @property
    def size_text(self) -> str:
        value = float(self.size_bytes)
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if value < 1024 or unit == "TB":
                return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
            value /= 1024
        return f"{value:.1f} TB"


class RomInspector:
    MAX_ENTRIES = 5000

    def inspect(self, source: str | Path) -> RomReport:
        path = Path(source).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"Soubor neexistuje: {path}")
        suffix = path.suffix.lower()
        report = RomReport(str(path.resolve()), "Neznámý soubor", path.stat().st_size)
        if suffix == ".img":
            report.file_type = "Android partition image (.img)"
            report.partition_images.append(path.name)
            report.notes.append("Samostatný obraz oddílu. Cílový oddíl nelze bezpečně určit pouze z názvu souboru.")
        elif path.name.lower() == "payload.bin":
            report.file_type = "OTA payload.bin"
            report.payload_found = True
            report.notes.append("OTA payload detekován. Extrakce a flashování nejsou v této verzi aktivní.")
        elif zipfile.is_zipfile(path):
            report.file_type = "ZIP ROM balíček"
            with zipfile.ZipFile(path) as archive:
                infos = archive.infolist()
                for item in infos[: self.MAX_ENTRIES]:
                    if not item.is_dir():
                        report.entries.append((item.filename, item.file_size))
                self._read_zip_metadata(archive, infos, report)
            if len(report.entries) >= self.MAX_ENTRIES:
                report.notes.append(f"Zobrazeno maximálně {self.MAX_ENTRIES} položek.")
        elif tarfile.is_tarfile(path):
            report.file_type = "TAR ROM balíček"
            with tarfile.open(path, "r:*") as archive:
                for index, item in enumerate(archive):
                    if index >= self.MAX_ENTRIES:
                        break
                    if item.isfile():
                        report.entries.append((item.name, item.size))
            if len(report.entries) >= self.MAX_ENTRIES:
                report.notes.append(f"Zobrazeno maximálně {self.MAX_ENTRIES} položek.")
        elif suffix == ".7z":
            try:
                import py7zr  # type: ignore
            except ImportError:
                report.file_type = "7z archiv"
                report.notes.append("Pro čtení obsahu 7z archivu doinstaluj závislost: pip install py7zr")
                return report
            report.file_type = "7z ROM balíček"
            with py7zr.SevenZipFile(path, mode="r") as archive:
                for name in archive.getnames()[: self.MAX_ENTRIES]:
                    report.entries.append((name, 0))
        else:
            report.file_type = f"Nepodporovaný typ ({suffix or 'bez přípony'})"
            report.notes.append("Podporované vstupy: ZIP, TAR, TAR.GZ, TGZ, 7Z, IMG a payload.bin.")
            return report

        lower_names = [name.lower() for name, _ in report.entries]
        report.payload_found = report.payload_found or any(name.endswith("payload.bin") for name in lower_names)
        if report.entries:
            images: list[str] = []
            for name, _ in report.entries:
                lower = name.lower()
                if lower.endswith(".img"):
                    images.append(name)
                elif lower.endswith(".bin") and any(token in Path(lower).name for token in PARTITION_HINTS):
                    images.append(name)
            report.partition_images = report.partition_images or images
        if report.payload_found:
            report.notes.append("Balíček obsahuje payload.bin.")
        if not report.entries:
            report.notes.append("Archiv neobsahuje čitelné soubory nebo je jeho obsah prázdný.")
        if any(Path(name).name.lower() == "android-info.txt" for name, _ in report.entries):
            report.notes.append("Nalezen android-info.txt s možnými požadavky na zařízení.")
        if any("updater-script" in name.lower() for name, _ in report.entries):
            report.notes.append("Nalezen updater-script.")
        if report.target_devices or report.target_products:
            report.notes.append("Nalezena metadata cílového zařízení. Porovnání je pouze orientační, neověřuje úplnou kompatibilitu ROM.")
        return report

    @staticmethod
    def _read_zip_metadata(archive: zipfile.ZipFile, infos: list[zipfile.ZipInfo], report: RomReport) -> None:
        """Read only small, known metadata files; never extract the archive."""
        targets_device: set[str] = set(report.target_devices)
        targets_product: set[str] = set(report.target_products)
        for info in infos:
            if info.is_dir() or info.file_size > MAX_METADATA_BYTES:
                continue
            normalized = info.filename.replace("\\", "/").lower()
            base = normalized.rsplit("/", 1)[-1]
            if base not in ("android-info.txt", "updater-script", "metadata"):
                continue
            if base == "metadata" and not normalized.endswith("meta-inf/com/android/metadata"):
                continue
            try:
                with archive.open(info, "r") as stream:
                    raw = stream.read(MAX_METADATA_BYTES + 1)
                if len(raw) > MAX_METADATA_BYTES:
                    continue
                content = raw.decode("utf-8", errors="replace")
            except (OSError, RuntimeError, zipfile.BadZipFile):
                continue

            if base in ("android-info.txt", "metadata"):
                for line in content.splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, value = line.split("=", 1)
                    key = key.strip().lower()
                    value = value.strip()
                    if key in ("pre-device", "device"):
                        targets_device.update(x.strip() for x in re.split(r"[,|]", value) if x.strip())
                    elif key in ("require product", "require-product", "product"):
                        targets_product.update(x.strip() for x in re.split(r"[,|]", value) if x.strip())
                    elif key in ("post-build", "pre-build", "post-build-incremental", "post-sdk-level", "pre-sdk-level"):
                        report.metadata[key] = value
            elif base == "updater-script":
                patterns = (
                    (r"getprop\s*\(\s*['\"]ro\.product\.device['\"]\s*\)\s*={2,3}\s*['\"]([^'\"]+)['\"]", targets_device),
                    (r"getprop\s*\(\s*['\"]ro\.build\.product['\"]\s*\)\s*={2,3}\s*['\"]([^'\"]+)['\"]", targets_product),
                )
                for pattern, target_set in patterns:
                    target_set.update(match.strip() for match in re.findall(pattern, content, re.IGNORECASE) if match.strip())
        report.target_devices = sorted(targets_device, key=str.casefold)
        report.target_products = sorted(targets_product, key=str.casefold)
