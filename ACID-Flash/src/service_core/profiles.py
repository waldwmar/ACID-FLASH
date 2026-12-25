"""Model/firmware capability registry with conservative matching."""
from dataclasses import dataclass
from typing import Iterable, Optional
from .models import DeviceIdentity, DeviceMode, ServiceCapability


@dataclass(frozen=True)
class DeviceProfile:
    profile_id: str
    manufacturer: str
    model_patterns: tuple[str, ...] = ()
    chipset_family: Optional[str] = None
    supported_modes: tuple[DeviceMode, ...] = ()
    capabilities: frozenset[ServiceCapability] = frozenset({ServiceCapability.IDENTIFY, ServiceCapability.DIAGNOSTICS})
    firmware_builds: tuple[str, ...] = ()
    notes: str = ""


class ProfileRegistry:
    def __init__(self, profiles: Iterable[DeviceProfile] = ()):
        self._profiles = list(profiles)

    def add(self, profile):
        self._profiles.append(profile)

    def all(self):
        return tuple(self._profiles)

    def match(self, identity: DeviceIdentity):
        candidates = []
        model = (identity.model or identity.product or identity.device or "").casefold()
        manufacturer = (identity.manufacturer or "").casefold()
        for profile in self._profiles:
            if identity.mode not in profile.supported_modes:
                continue
            if manufacturer and profile.manufacturer.casefold() not in manufacturer:
                continue
            if profile.model_patterns and not any(p.casefold() in model for p in profile.model_patterns):
                continue
            candidates.append(profile)
        return candidates


def default_registry():
    return ProfileRegistry([
        DeviceProfile("android-adb-generic", "Android", supported_modes=(DeviceMode.ADB,),
          capabilities=frozenset({ServiceCapability.IDENTIFY, ServiceCapability.DIAGNOSTICS,
                                  ServiceCapability.BACKUP, ServiceCapability.ROOT_ADMIN})),
        DeviceProfile("android-fastboot-generic", "Android", supported_modes=(DeviceMode.FASTBOOT,),
          capabilities=frozenset({ServiceCapability.IDENTIFY, ServiceCapability.DIAGNOSTICS,
                                  ServiceCapability.FIRMWARE_INSPECT, ServiceCapability.BOOTLOADER_UNLOCK})),
        DeviceProfile("qualcomm-edl-generic", "Qualcomm", supported_modes=(DeviceMode.QUALCOMM_EDL,),
          capabilities=frozenset({ServiceCapability.IDENTIFY, ServiceCapability.DIAGNOSTICS,
                                  ServiceCapability.FIRMWARE_INSPECT})),
        DeviceProfile("mediatek-brom-generic", "MediaTek", supported_modes=(DeviceMode.MEDIATEK_BROM,),
          capabilities=frozenset({ServiceCapability.IDENTIFY, ServiceCapability.DIAGNOSTICS,
                                  ServiceCapability.FIRMWARE_INSPECT})),
        DeviceProfile("mediatek-preloader-generic", "MediaTek", supported_modes=(DeviceMode.MEDIATEK_PRELOADER,),
          capabilities=frozenset({ServiceCapability.IDENTIFY, ServiceCapability.DIAGNOSTICS,
                                  ServiceCapability.FIRMWARE_INSPECT})),
    ])
