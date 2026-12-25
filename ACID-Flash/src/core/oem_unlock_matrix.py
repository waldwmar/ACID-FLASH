"""Conservative OEM unlock capability matrix; unknown models remain unknown."""
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum

class UnlockStatus(str, Enum):
    SUPPORTED_OFFICIAL = "SUPPORTED_OFFICIAL"
    SUPPORTED_WITH_VENDOR_AUTH = "SUPPORTED_WITH_VENDOR_AUTH"
    VENDOR_APP_REQUIRED = "VENDOR_APP_REQUIRED"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    UNKNOWN = "UNKNOWN"

@dataclass(frozen=True)
class UnlockProfile:
    manufacturer: str
    model: str
    codename: str
    region: str
    status: UnlockStatus
    method: str
    source_url: str
    checked_on: str
    notes: str

class OEMUnlockMatrix:
    def __init__(self, profiles=()):
        self._profiles = tuple(profiles)

    def find(self, manufacturer: str, model: str = "", codename: str = "", region: str = "") -> UnlockProfile:
        maker = (manufacturer or "").strip().casefold()
        model, codename, region = model.strip().casefold(), codename.strip().casefold(), region.strip().casefold()
        matches = [p for p in self._profiles if p.manufacturer.casefold() == maker
                   and (not p.model or p.model.casefold() == model)
                   and (not p.codename or p.codename.casefold() == codename)
                   and (not p.region or p.region.casefold() == region)]
        if matches:
            return matches[0]
        if maker in {"samsung", "xiaomi", "redmi", "poco", "huawei", "honor"}:
            return UnlockProfile(manufacturer, model, codename, region, UnlockStatus.VENDOR_APP_REQUIRED,
                "OEM/vendor-specific official process", "", "", "Generic Fastboot unlock is not assumed; verify exact model and vendor eligibility.")
        return UnlockProfile(manufacturer, model, codename, region, UnlockStatus.UNKNOWN,
            "Not determined", "", "", "No verified model-specific official source is registered.")
