"""Read-only Windows USB inventory parsing.

The adapter consumes output supplied by a caller (for example PowerShell
Get-PnpDevice / Win32_PnPEntity). It never changes device state or installs
drivers.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from .detector import DeviceDetector


@dataclass(frozen=True)
class UsbPnpDevice:
    instance_id: str
    friendly_name: str = ""
    status: str = "Unknown"
    vendor_id: str | None = None
    product_id: str | None = None
    mode: str = "unknown"


_USB_ID = re.compile(r"VID_([0-9A-Fa-f]{4}).*?PID_([0-9A-Fa-f]{4})")


def parse_pnp_instance(instance_id: str, friendly_name: str = "",
                       status: str = "Unknown") -> UsbPnpDevice:
    """Parse a Windows PnP instance ID without assumptions on unknown IDs."""
    match = _USB_ID.search(instance_id or "")
    if not match:
        return UsbPnpDevice(instance_id, friendly_name, status)
    vid, pid = (part.upper() for part in match.groups())
    identity = DeviceDetector.classify_usb(vid, pid)
    mode = getattr(identity.mode, "value", str(identity.mode))
    return UsbPnpDevice(instance_id, friendly_name, status, vid, pid, mode)


def parse_pnp_rows(rows: Iterable[dict]) -> list[UsbPnpDevice]:
    """Convert normalized PowerShell rows to immutable inventory records."""
    result = []
    for row in rows:
        instance_id = str(row.get("InstanceId") or row.get("instance_id") or "")
        name = str(row.get("FriendlyName") or row.get("friendly_name") or "")
        status = str(row.get("Status") or row.get("status") or "Unknown")
        result.append(parse_pnp_instance(instance_id, name, status))
    return result
