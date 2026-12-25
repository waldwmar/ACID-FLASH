"""Consolidated, source-labelled read-only Android device intelligence."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
import json


@dataclass(frozen=True)
class DiagnosticFact:
    name: str
    value: str
    source: str
    confidence: str = "system-reported"
    severity: str = "info"


@dataclass
class DeviceIntelligenceReport:
    serial: str
    collected_utc: str
    facts: list[DiagnosticFact] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"serial": self.serial, "collected_utc": self.collected_utc,
                "facts": [asdict(item) for item in self.facts], "warnings": list(self.warnings)}

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def to_text(self) -> str:
        lines = ["ACID FLASH | DEVICE INTELLIGENCE", f"Serial: {self.serial}",
                 f"Collected UTC: {self.collected_utc}", "=" * 64]
        for fact in self.facts:
            lines.append(f"{fact.name}: {fact.value} [{fact.source}; {fact.confidence}; {fact.severity}]")
        if self.warnings:
            lines += ["", "WARNINGS", *[f"- {item}" for item in self.warnings]]
        return "\n".join(lines)


class DeviceIntelligence:
    """Aggregate existing DeviceService and optional DeviceHealthMonitor output."""
    def __init__(self, device_service, health_monitor=None):
        self.device_service = device_service
        self.health_monitor = health_monitor

    def collect(self, device) -> DeviceIntelligenceReport:
        if not device or not getattr(device, "serial", ""):
            raise ValueError("Není vybrané zařízení.")
        report = DeviceIntelligenceReport(
            serial=device.serial,
            collected_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
        info = self.device_service.device_info(device)
        for key, value in info.items():
            report.facts.append(DiagnosticFact(key, str(value), "DeviceService.device_info"))
        if getattr(device, "mode", "") == "Fastboot":
            report.warnings.append("Zařízení je ve Fastboot režimu; Android runtime a health údaje nejsou dostupné.")
            return report
        try:
            extended = self.device_service.extended_diagnostics(device.serial)
            for key, value in extended.items():
                report.facts.append(DiagnosticFact(key, str(value), "DeviceService.extended_diagnostics"))
        except Exception as exc:
            report.warnings.append(f"Rozšířená diagnostika nebyla kompletní: {exc}")
        if self.health_monitor:
            try:
                health = self.health_monitor.collect(device.serial)
                for key, value in health.items():
                    report.facts.append(DiagnosticFact(key, str(value), "DeviceHealthMonitor.collect"))
            except Exception as exc:
                report.warnings.append(f"Health snapshot nebyl kompletní: {exc}")
        report.warnings.append("Hodnoty jsou systémem hlášené; nejde o laboratorní měření fyzického hardwaru.")
        return report
