"""Readiness checks for supported local iOS/iPadOS restore workflows."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path, PurePosixPath
import plistlib
import zipfile
import stat

@dataclass(frozen=True)
class IOSRecoveryReadiness:
    ipsw_path: str
    valid_archive: bool
    build_version: str
    supported_products: tuple[str, ...]
    requested_product: str
    product_match: bool
    idevicerestore_available: bool
    warnings: tuple[str, ...]

    def to_dict(self): return asdict(self)

class IOSRecoveryPlanner:
    def __init__(self, diagnostics):
        self.diagnostics = diagnostics

    def inspect_ipsw(self, path: str | Path, product_type: str = "") -> IOSRecoveryReadiness:
        raw_source = Path(path).expanduser()
        if raw_source.is_symlink():
            raise ValueError("IPSW nesmí být symlink.")
        source = raw_source.resolve()
        if not source.is_file() or source.suffix.casefold() != ".ipsw":
            raise ValueError("Vyber existující lokální IPSW soubor.")
        build, products = "", set()
        try:
            with zipfile.ZipFile(source) as archive:
                infos = archive.infolist()
                names = [item.filename for item in infos]
                if len(names) != len(set(names)):
                    raise ValueError("IPSW obsahuje duplicitní cesty.")
                for info in infos:
                    if info.filename.startswith(("/", "\\")) or "\\" in info.filename or ".." in PurePosixPath(info.filename).parts:
                        raise ValueError("IPSW obsahuje nebezpečnou cestu.")
                    if stat.S_ISLNK(info.external_attr >> 16):
                        raise ValueError("IPSW obsahuje symbolický odkaz.")
                    if info.is_dir(): continue
                    if info.filename.endswith("BuildManifest.plist"):
                        raw = archive.read(info)
                        manifest = plistlib.loads(raw)
                        build = str(manifest.get("ProductBuildVersion", ""))
                        for identity in manifest.get("BuildIdentities", []) or []:
                            product = ((identity or {}).get("Info") or {}).get("DeviceClass")
                            if product: products.add(str(product))
                        break
                else:
                    raise ValueError("IPSW neobsahuje BuildManifest.plist.")
        except (zipfile.BadZipFile, plistlib.InvalidFileException) as exc:
            raise ValueError("IPSW není platný ZIP/BuildManifest plist.") from exc
        if not build or not products:
            raise ValueError("BuildManifest neobsahuje očekávaný build nebo DeviceClass.")
        # idevicerestore is discovered separately from the diagnostic tools.
        import shutil
        restore = bool(shutil.which("idevicerestore") or shutil.which("idevicerestore.exe") or
                       (self.diagnostics.tool_directory and any((Path(self.diagnostics.tool_directory) / n).is_file()
                        for n in ("idevicerestore.exe", "idevicerestore"))))
        requested = str(product_type or "").strip()
        match = bool(requested and requested in products)
        warnings = ["Kontrola IPSW neověřuje aktuální Apple signing status ani Activation Lock.",
                    "Restore může vymazat data; zálohuj zařízení před pokračováním."]
        if requested and not match:
            warnings.append("Model produktu neodpovídá IPSW; restore se nemá spouštět.")
        if not restore:
            warnings.append("idevicerestore nebyl nalezen; plán připraven, restore není dostupný.")
        return IOSRecoveryReadiness(str(source), True, build, tuple(sorted(products)), requested,
                                    match, restore, tuple(warnings))
