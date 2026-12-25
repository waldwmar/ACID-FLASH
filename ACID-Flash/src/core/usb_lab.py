"""Bounded ADB transfer/continuity tests; never claims USB-PD electrical readings."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import hashlib
import os
import re
import subprocess
import tempfile
import time
import uuid


@dataclass(frozen=True)
class USBTransferReport:
    serial: str
    bytes_tested: int
    upload_seconds: float
    download_seconds: float
    upload_mib_s: float
    download_mib_s: float
    sha256_match: bool
    cleanup_ok: bool
    note: str = "Měření zahrnuje ADB, hostitele a úložiště zařízení; nejde o rychlost fyzické USB linky."

    def to_dict(self):
        return asdict(self)


class USBLab:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    MAX_BYTES = 8 * 1024 * 1024

    def __init__(self, adb_path: str | None, runner=None):
        self.adb_path = adb_path
        self.runner = runner or subprocess.run

    def _run(self, args, timeout=30):
        if not self.adb_path:
            raise RuntimeError("ADB nebylo nalezeno.")
        return self.runner([self.adb_path, *args], capture_output=True, timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def transfer_test(self, serial: str, size_bytes: int = 1024 * 1024) -> USBTransferReport:
        if not self.SERIAL_RE.fullmatch(serial or ""):
            raise ValueError("Neplatné sériové číslo zařízení.")
        if isinstance(size_bytes, bool) or not isinstance(size_bytes, int) or not 4096 <= size_bytes <= self.MAX_BYTES:
            raise ValueError(f"Velikost testu musí být 4 KiB až {self.MAX_BYTES} B.")
        token = uuid.uuid4().hex
        remote = f"/data/local/tmp/acidflash-usb-{token}.bin"
        cleanup_ok = False
        with tempfile.TemporaryDirectory(prefix="acid-usb-lab-") as temp:
            local = Path(temp) / "upload.bin"
            downloaded = Path(temp) / "download.bin"
            local.write_bytes(os.urandom(size_bytes))
            expected = hashlib.sha256(local.read_bytes()).hexdigest()
            try:
                start = time.perf_counter()
                proc = self._run(["-s", serial, "push", str(local), remote], timeout=60)
                upload = time.perf_counter() - start
                if proc.returncode != 0:
                    detail = proc.stderr or proc.stdout or b"ADB push selhal."
                    raise RuntimeError(detail.decode("utf-8", "replace"))
                start = time.perf_counter()
                proc = self._run(["-s", serial, "pull", remote, str(downloaded)], timeout=60)
                download = time.perf_counter() - start
                if proc.returncode != 0 or not downloaded.is_file():
                    detail = proc.stderr or proc.stdout or b"ADB pull selhal."
                    raise RuntimeError(detail.decode("utf-8", "replace"))
                actual = hashlib.sha256(downloaded.read_bytes()).hexdigest()
            finally:
                try:
                    cleanup = self._run(["-s", serial, "shell", "rm", "-f", remote], timeout=15)
                    cleanup_ok = cleanup.returncode == 0
                except Exception:
                    cleanup_ok = False
            mib = size_bytes / (1024 * 1024)
            return USBTransferReport(serial, size_bytes, upload, download,
                mib / max(upload, 1e-9), mib / max(download, 1e-9),
                expected == actual, cleanup_ok)
