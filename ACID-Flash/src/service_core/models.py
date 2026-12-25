"""Typed domain models for Android service-device identification."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class DeviceMode(str, Enum):
    ADB = "adb"
    FASTBOOT = "fastboot"
    QUALCOMM_EDL = "qualcomm_edl"
    MEDIATEK_BROM = "mediatek_brom"
    MEDIATEK_PRELOADER = "mediatek_preloader"
    SAMSUNG_DOWNLOAD = "samsung_download"
    UNKNOWN = "unknown"


class ServiceCapability(str, Enum):
    IDENTIFY = "identify"
    DIAGNOSTICS = "diagnostics"
    BACKUP = "backup"
    FIRMWARE_INSPECT = "firmware_inspect"
    FIRMWARE_FLASH = "firmware_flash"
    BOOTLOADER_UNLOCK = "bootloader_unlock"
    SCREEN_LOCK_RECOVERY = "screen_lock_recovery"
    FRP_RECOVERY = "frp_recovery"
    ROOT_ADMIN = "root_admin"


@dataclass(frozen=True)
class DeviceIdentity:
    mode: DeviceMode
    serial: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    product: Optional[str] = None
    device: Optional[str] = None
    transport: str = "usb"
    usb_vendor_id: Optional[str] = None
    usb_product_id: Optional[str] = None
    properties: dict[str, str] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()

    @property
    def display_name(self) -> str:
        parts = [self.manufacturer, self.model or self.product or self.device]
        return " ".join(p for p in parts if p) or (self.serial or self.mode.value)
