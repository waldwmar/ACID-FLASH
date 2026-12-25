"""Read-only Windows Plug-and-Play USB diagnostics."""
from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class UsbDevice:
    name: str
    status: str
    device_class: str
    instance_id: str
    service_mode: str = "Neznámé USB rozhraní"

    @property
    def healthy(self) -> bool:
        return self.status.casefold() in {"ok", "started", "unknown"}


@dataclass(frozen=True)
class UsbDiagnosticReport:
    supported: bool
    devices: tuple[UsbDevice, ...]
    message: str

    @property
    def problem_count(self) -> int:
        return sum(not device.healthy for device in self.devices)


class UsbDiagnostics:
    """Queries present Plug-and-Play USB devices without changing drivers."""

    POWERSHELL_QUERY = (
        "$ErrorActionPreference='SilentlyContinue'; "
        "$d = Get-PnpDevice -PresentOnly | Where-Object { "
        "$_.InstanceId -match '^(USB|USBSTOR)\\\\' -or "
        "$_.FriendlyName -match 'Android|ADB|MTP|Fastboot|WinUSB' } | "
        "Select-Object -First 300 @{Name='Name';Expression={$_.FriendlyName}}, "
        "Status, @{Name='DeviceClass';Expression={$_.Class}}, InstanceId; "
        "if ($d) { $d | ConvertTo-Json -Compress -Depth 3 } else { '[]' }"
    )

    @staticmethod
    def classify_service_mode(name: str, instance_id: str) -> str:
        text = f"{name} {instance_id}".casefold()
        compact = text.replace(" ", "")
        if any(token in text for token in ("qdloader", "qualcomm hs-usb", "9008")) or "vid_05c6&pid_9008" in compact:
            return "Qualcomm EDL / 9008"
        if any(token in text for token in ("mediatek", "mtk", "preloader", "brom", "usb vcom")) or "vid_0e8d" in compact:
            return "MediaTek Preloader / BROM"
        if "samsung" in text or "vid_04e8" in compact:
            return "Samsung USB / Download Mode"
        if any(token in text for token in ("apple mobile device", "dfu", "iphone recovery")) or "vid_05ac" in compact:
            return "Apple Recovery / DFU"
        if any(token in text for token in ("unisoc", "spreadtrum", "sprd")) or "vid_1782" in compact:
            return "Unisoc / Spreadtrum USB"
        if "fastboot" in text:
            return "Android Fastboot"
        if "adb" in text:
            return "Android ADB"
        if "mtp" in text:
            return "Android MTP"
        if "android" in text or "vid_18d1" in compact:
            return "Android USB (režim neurčen)"
        return "Ostatní USB zařízení"

    def scan(self) -> UsbDiagnosticReport:
        if os.name != "nt":
            return UsbDiagnosticReport(False, (), "USB PnP diagnostika je dostupná pouze ve Windows 10/11.")
        try:
            proc = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", self.POWERSHELL_QUERY],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return UsbDiagnosticReport(True, (), f"Dotaz na Windows PnP selhal: {exc}")
        if proc.returncode != 0:
            message = (proc.stderr or proc.stdout or "PowerShell vrátil chybu.").strip()
            return UsbDiagnosticReport(True, (), message)
        try:
            raw = json.loads(proc.stdout.strip() or "[]")
        except json.JSONDecodeError as exc:
            return UsbDiagnosticReport(True, (), f"Výstup Windows PnP nebylo možné přečíst: {exc}")
        if isinstance(raw, dict):
            raw = [raw]
        devices = tuple(
            UsbDevice(
                name=str(item.get("Name") or "Neznámé USB zařízení"),
                status=str(item.get("Status") or "Unknown"),
                device_class=str(item.get("DeviceClass") or ""),
                instance_id=str(item.get("InstanceId") or ""),
                service_mode=self.classify_service_mode(
                    str(item.get("Name") or ""), str(item.get("InstanceId") or "")
                ),
            )
            for item in raw if isinstance(item, dict)
        )
        return UsbDiagnosticReport(True, devices, f"Nalezeno {len(devices)} přítomných USB/PnP zařízení.")
