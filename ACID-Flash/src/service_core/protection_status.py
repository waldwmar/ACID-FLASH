"""Protection-state vocabulary and safe recovery guidance."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ProtectionType(str, Enum):
    SCREEN_LOCK = "screen_lock"
    FRP = "frp"
    MDM = "mdm"
    OEM_ACCOUNT = "oem_account"
    KNOX_GUARD = "knox_guard"
    UNKNOWN = "unknown"


class ProtectionState(str, Enum):
    PRESENT = "present"
    NOT_DETECTED = "not_detected"
    UNKNOWN = "unknown"
    RECOVERY_REQUIRED = "recovery_required"


@dataclass(frozen=True)
class ProtectionFinding:
    protection: ProtectionType
    state: ProtectionState
    evidence: str
    recommended_route: str


_SAFE_ROUTES = {
    ProtectionType.SCREEN_LOCK: "manufacturer_account_recovery_or_factory_reset",
    ProtectionType.FRP: "previously_synced_google_account_or_manufacturer_support",
    ProtectionType.MDM: "organization_admin_release",
    ProtectionType.OEM_ACCOUNT: "vendor_account_recovery",
    ProtectionType.KNOX_GUARD: "authorized_samsung_or_finance_provider_release",
    ProtectionType.UNKNOWN: "manual_diagnostics_and_vendor_documentation",
}


def make_finding(protection: ProtectionType, state: ProtectionState,
                 evidence: str) -> ProtectionFinding:
    """Create a diagnostic finding; no removal or bypass action is exposed."""
    return ProtectionFinding(
        protection=protection,
        state=state,
        evidence=evidence.strip(),
        recommended_route=_SAFE_ROUTES[protection],
    )
