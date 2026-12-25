"""Read-only device detection for ADB and Fastboot transports."""
from __future__ import annotations
import re
import subprocess
from typing import Callable, Optional
from .models import DeviceIdentity, DeviceMode


class DeviceDetector:
    """Detect connected devices without changing device state.

    EDL/BROM/Preloader are classified from host USB IDs only. No loader is
    sent and no protected storage is accessed.
    """
    QUALCOMM_EDL_IDS = {("05c6", "9008")}
    MEDIATEK_BROM_IDS = {("0e8d", "0003"), ("0e8d", "2000")}
    MEDIATEK_PRELOADER_IDS = {("0e8d", "2001"), ("0e8d", "2002")}

    def __init__(self, adb_path="adb", fastboot_path="fastboot",
                 runner: Optional[Callable[..., subprocess.CompletedProcess]] = None):
        self.adb_path, self.fastboot_path = adb_path, fastboot_path
        self.runner = runner or subprocess.run

    def _run(self, args):
        try:
            result = self.runner(args, capture_output=True, text=True, timeout=8, check=False)
            return result.stdout or ""
        except (OSError, subprocess.SubprocessError):
            return ""

    def detect_adb(self):
        output = self._run([self.adb_path, "devices", "-l"])
        found = []
        for line in output.splitlines()[1:]:
            match = re.match(r"^\s*(\S+)\s+(device|unauthorized|offline)(?:\s+(.*))?$", line)
            if not match:
                continue
            serial, state, details = match.groups()
            props = dict(re.findall(r"([\w.]+):([^\s]+)", details or ""))
            found.append(DeviceIdentity(
                mode=DeviceMode.ADB, serial=serial, model=props.get("model"),
                product=props.get("product"), device=props.get("device"),
                properties={"adb_state": state, **props},
                warnings=(() if state == "device" else (f"ADB state: {state}",))))
        return found

    def detect_fastboot(self):
        output = self._run([self.fastboot_path, "devices", "-l"])
        return [DeviceIdentity(mode=DeviceMode.FASTBOOT, serial=line.split()[0],
                               properties={"raw": line})
                for line in output.splitlines() if line.split()]

    @classmethod
    def classify_usb(cls, vendor_id, product_id, serial=None):
        vid, pid = vendor_id.lower().removeprefix("0x"), product_id.lower().removeprefix("0x")
        pair = (vid, pid)
        if pair in cls.QUALCOMM_EDL_IDS:
            mode = DeviceMode.QUALCOMM_EDL
        elif pair in cls.MEDIATEK_BROM_IDS:
            mode = DeviceMode.MEDIATEK_BROM
        elif pair in cls.MEDIATEK_PRELOADER_IDS:
            mode = DeviceMode.MEDIATEK_PRELOADER
        else:
            mode = DeviceMode.UNKNOWN
        warnings = () if mode != DeviceMode.UNKNOWN else ("USB ID not recognized; identify manually.",)
        return DeviceIdentity(mode=mode, serial=serial, usb_vendor_id=vid,
                              usb_product_id=pid, warnings=warnings)

    def scan(self):
        return self.detect_adb() + self.detect_fastboot()
