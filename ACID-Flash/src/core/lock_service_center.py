"""Evidence-based device-lock diagnostics and authorized resolution guidance.

This module deliberately does not attempt to defeat account, activation, MDM,
finance, carrier or other access controls. It classifies supplied diagnostic
text and recommends the corresponding owner/OEM/operator recovery channel.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Iterable
import json
import re


@dataclass(frozen=True)
class LockFinding:
    lock_type: str
    status: str
    confidence: str
    evidence: tuple[str, ...]
    authorized_resolution: str
    automated_bypass: str = "NOT_SUPPORTED"


@dataclass(frozen=True)
class LockServiceReport:
    created_at: str
    device_label: str
    findings: tuple[LockFinding, ...]
    authorization_attested: bool
    summary: str

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def to_text(self) -> str:
        lines = ["ACID FLASH / LOCK SERVICE CENTER", f"Zařízení: {self.device_label}",
                 f"Vytvořeno: {self.created_at}", f"Oprávnění potvrzeno: {'ANO' if self.authorization_attested else 'NE'}",
                 "", self.summary, ""]
        for item in self.findings:
            lines += [f"[{item.lock_type}] {item.status} ({item.confidence})",
                      "Důkazy: " + ("; ".join(item.evidence) if item.evidence else "žádné"),
                      "Oficiální postup: " + item.authorized_resolution,
                      "Automatické obcházení: nepodporováno", ""]
        return "\n".join(lines)


class LockServiceCenter:
    """Classify lock indicators in user-supplied ADB/Fastboot/service output."""

    RULES = (
        ("FRP / Google účet", "FRP", (r"FRP_LOCK", r"FRP.*PRESENT", r"persistent\.data\.block", r"google.*verify.*previous", r"verify.*previous.*google"),
         "Původní Google účet obnov přes Google Account Recovery. U firemního/servisního zařízení dolož vlastnictví výrobci nebo autorizovanému servisu."),
        ("Apple Activation Lock", "ACTIVATION_LOCK", (r"activation lock", r"find my.*enabled", r"icloud.*activation", r"activationlock"),
         "Původní vlastník odstraní zařízení ze svého Apple účtu; při doloženém nákupu požádej Apple o podporu s dokladem."),
        ("MDM / Device Policy", "MDM", (r"device.?owner", r"profile.?owner", r"device policy", r"mdm", r"managed.?device", r"knox.*enroll"),
         "Správce organizace musí zařízení korektně uvolnit z MDM/Zero-touch/Knox enrollmentu. Poté proveď běžné obnovení."),
        ("Finance / enterprise restriction", "FINANCE", (r"finance.?lock", r"payment.?overdue", r"enterprise.?lock", r"remote.?lock"),
         "Kontaktuj poskytovatele financování nebo organizaci a vyžádej si oficiální potvrzení o uvolnění."),
        ("Carrier / SIM lock", "CARRIER", (r"sim.?lock", r"network.?lock", r"network.?personalization", r"sim.?network.?pin", r"nck"),
         "Vyžádej si oficiální odblokovací kód nebo odblokování IMEI u původního operátora. ACID FLASH může pouze zaznamenat výsledek."),
        ("Bootloader", "BOOTLOADER", (r"unlocked: yes", r"device unlocked: true", r"flash\.locked: 0", r"secure: no", r"unlocked: no", r"device unlocked: false", r"flash\.locked: 1"),
         "Použij pouze výrobcem podporovaný bootloader unlock pro přesný model a region. Předem zálohuj data; odemknutí obvykle provede factory reset."),
    )

    @classmethod
    def analyze(cls, evidence_text: str, device_label: str = "Neurčené zařízení",
                authorization_attested: bool = False) -> LockServiceReport:
        if not isinstance(evidence_text, str):
            raise TypeError("Diagnostické důkazy musí být text.")
        if len(evidence_text) > 2_000_000:
            raise ValueError("Diagnostický vstup překračuje limit 2 MB.")
        # Avoid echoing potential secrets from source logs into report evidence.
        lines = [line.strip() for line in evidence_text.splitlines() if line.strip()]
        findings: list[LockFinding] = []
        for title, key, patterns, resolution in cls.RULES:
            hits = []
            for line in lines:
                if any(re.search(pattern, line, re.IGNORECASE) for pattern in patterns):
                    safe = re.sub(r"(?i)(password|passwd|token|authorization|bearer|serial|imei)\s*[:=]\s*\S+", r"\1=[REDACTED]", line)
                    hits.append(safe[:240])
                    if len(hits) == 5:
                        break
            if hits:
                if key == "BOOTLOADER":
                    positive = any(re.search(r"unlocked:\s*yes|device unlocked:\s*true|flash\.locked:\s*0|secure:\s*no", h, re.I) for h in hits)
                    status = "UNLOCKED" if positive else "LOCKED_OR_REPORTED_LOCKED"
                else:
                    status = "INDICATOR_FOUND"
                confidence = "MEDIUM" if len(hits) > 1 else "LOW"
                findings.append(LockFinding(title, status, confidence, tuple(hits), resolution))
            elif key != "BOOTLOADER":
                findings.append(LockFinding(title, "NOT_DETECTED_IN_SUPPLIED_EVIDENCE", "LOW", (), resolution))
        if not findings:
            findings.append(LockFinding("Obecná kontrola zámků", "INSUFFICIENT_EVIDENCE", "LOW", (),
                "Doplň výstup z oficiální diagnostiky výrobce, ADB/Fastboot nebo operátora."))
        detected = sum(x.status not in ("NOT_DETECTED_IN_SUPPLIED_EVIDENCE", "INSUFFICIENT_EVIDENCE", "UNLOCKED") for x in findings)
        summary = (f"Nalezeno indikátorů omezení: {detected}. Výsledek je orientační a závisí na dodaném výpisu. "
                   "Absence indikátoru není důkazem, že zařízení žádný zámek nemá.")
        return LockServiceReport(datetime.now(timezone.utc).isoformat(), device_label[:160], tuple(findings),
                                 bool(authorization_attested), summary)

    @staticmethod
    def supported_operations() -> tuple[str, ...]:
        return (
            "Read-only detekce FRP, Activation Lock, MDM/Knox, finance a SIM/network lock indikátorů",
            "Oficiální OEM bootloader unlock readiness a model/region kontrola",
            "Export servisního protokolu a evidence souhlasu/vlastnictví",
            "Oficiální recovery a eskalace k vlastníkovi, výrobci, správci nebo operátorovi",
            "Kontrola, zda bylo zařízení po autorizovaném odblokování skutečně uvolněno",
        )
