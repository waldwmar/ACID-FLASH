"""Conservative ROM target matching based on explicit package metadata."""
from __future__ import annotations

from dataclasses import dataclass, field

from src.core.rom_inspector import RomReport


@dataclass
class CompatibilityResult:
    status: str
    summary: str
    checks: list[str] = field(default_factory=list)


class CompatibilityAnalyzer:
    """Never guesses compatibility from filenames or marketing model names."""

    @staticmethod
    def _get(info: dict[str, str], *keys: str) -> str:
        for key in keys:
            value = info.get(key, "")
            if value and value not in ("Nezjištěno", "neuveden"):
                return value.strip()
        return ""

    def evaluate(self, report: RomReport, device_info: dict[str, str]) -> CompatibilityResult:
        device = self._get(device_info, "Zařízení", "Device", "ro.product.device")
        product = self._get(device_info, "Produkt", "Product", "ro.product.name", "Sériový produkt")
        if not report.target_devices and not report.target_products:
            return CompatibilityResult(
                "unknown",
                "Nelze ověřit: ROM neobsahuje rozpoznaná metadata cílového zařízení.",
                ["Nebyl nalezen pre-device, android-info product ani rozpoznatelná kontrola v updater-script."],
            )

        checks: list[str] = []
        unknown: list[str] = []
        mismatches: list[str] = []
        if report.target_devices:
            targets = ", ".join(report.target_devices)
            if not device:
                unknown.append("ROM vyžaduje device: " + targets + "; zařízení neposkytlo ro.product.device.")
            elif device.casefold() in {x.casefold() for x in report.target_devices}:
                checks.append(f"Device odpovídá: {device} (ROM: {targets}).")
            else:
                mismatches.append(f"Device nesouhlasí: telefon {device}, ROM očekává {targets}.")

        if report.target_products:
            targets = ", ".join(report.target_products)
            if not product:
                unknown.append("ROM vyžaduje product: " + targets + "; zařízení neposkytlo product.")
            elif product.casefold() in {x.casefold() for x in report.target_products}:
                checks.append(f"Product odpovídá: {product} (ROM: {targets}).")
            else:
                mismatches.append(f"Product nesouhlasí: telefon {product}, ROM očekává {targets}.")

        if mismatches:
            return CompatibilityResult("incompatible", "Nalezen rozpor v deklarovaných cílových identifikátorech ROM.", checks + mismatches + unknown)
        if unknown:
            return CompatibilityResult("unknown", "Nelze potvrdit kompatibilitu: část požadovaných údajů chybí.", checks + unknown)
        return CompatibilityResult(
            "match",
            "Deklarované identifikátory ROM odpovídají zařízení. Nejde o úplnou záruku kompatibility.",
            checks + ["Nebyla ověřena verze bootloaderu, anti-rollback index, region, firmware ani závislosti oddílů."],
        )
