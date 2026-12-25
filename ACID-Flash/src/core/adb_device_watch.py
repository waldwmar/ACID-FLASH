"""Live, read-only ADB device-state tracking."""
from __future__ import annotations

import subprocess
import threading
from dataclasses import dataclass
from typing import Callable


class ADBDeviceWatchError(RuntimeError):
    """Raised when the ADB device tracker cannot be started or stopped."""


@dataclass(frozen=True)
class ADBTrackedDevice:
    serial: str
    state: str
    details: tuple[tuple[str, str], ...] = ()


_SERIAL_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._:-")
_VALID_STATES = frozenset({
    "device", "offline", "unauthorized", "bootloader", "recovery", "sideload",
    "connecting", "authorizing", "no permissions",
})


def parse_device_snapshot(output: str) -> tuple[ADBTrackedDevice, ...]:
    """Parse one `adb devices -l` / `adb track-devices -l` text snapshot."""
    if not isinstance(output, str):
        raise ADBDeviceWatchError("ADB track-devices neposkytlo textový snímek zařízení.")
    devices: list[ADBTrackedDevice] = []
    seen: set[str] = set()
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line or line.casefold().startswith("list of devices attached"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1].casefold()
        if not serial or any(char not in _SERIAL_CHARS for char in serial):
            continue
        if state == "no" and len(parts) > 2 and parts[2].casefold() == "permissions":
            state = "no permissions"
            detail_parts = parts[3:]
        else:
            detail_parts = parts[2:]
        if state not in _VALID_STATES:
            # Keep future ADB states visible if they are a simple identifier.
            if not all(char.isalnum() or char in "_-" for char in state):
                continue
        details: list[tuple[str, str]] = []
        for item in detail_parts:
            key, separator, value = item.partition(":")
            if separator and key and value:
                details.append((key.casefold(), value))
        device = ADBTrackedDevice(serial, state, tuple(details))
        if serial in seen:
            # Prefer the last (most recent) row for a duplicate serial.
            devices = [item for item in devices if item.serial != serial]
        seen.add(serial)
        devices.append(device)
    return tuple(devices)


class ADBDeviceWatch:
    """Own the lifecycle of the long-running `adb track-devices -l` process.

    Callbacks run on the reader thread. UI clients must marshal updates onto
    their UI/event-loop thread (for Tkinter, use a queue and `after`).
    """

    def __init__(self, adb_path: str | None, popen_factory: Callable | None = None) -> None:
        self.adb_path = str(adb_path) if adb_path else None
        self._popen = popen_factory or subprocess.Popen
        self._process = None
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

    @property
    def running(self) -> bool:
        thread = self._thread
        return bool(thread and thread.is_alive() and not self._stop_event.is_set())

    def start(
        self,
        on_snapshot: Callable[[tuple[ADBTrackedDevice, ...]], None],
        on_error: Callable[[str], None] | None = None,
    ) -> bool:
        if not self.adb_path:
            raise ADBDeviceWatchError("ADB nebylo nalezeno. Nastav Android Platform-Tools.")
        if not callable(on_snapshot):
            raise ADBDeviceWatchError("Chybí callback pro změny seznamu zařízení.")
        with self._lock:
            if self.running:
                return False
            self._stop_event.clear()
            try:
                process = self._popen(
                    [self.adb_path, "track-devices", "-l"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    bufsize=1,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except OSError as exc:
                raise ADBDeviceWatchError(f"ADB track-devices nelze spustit: {exc}") from exc
            if getattr(process, "stdout", None) is None:
                try:
                    process.terminate()
                except Exception:
                    pass
                raise ADBDeviceWatchError("ADB track-devices neposkytlo výstupní stream.")
            self._process = process
            self._thread = threading.Thread(
                target=self._read_loop,
                args=(process, on_snapshot, on_error),
                name="ACID-Flash-ADB-Device-Watch",
                daemon=True,
            )
            self._thread.start()
        return True

    def _read_loop(self, process, on_snapshot, on_error) -> None:
        block: list[str] = []
        active = False
        try:
            for raw_line in iter(process.stdout.readline, ""):
                if self._stop_event.is_set():
                    break
                line = raw_line.rstrip("\r\n")
                if line.strip().casefold().startswith("list of devices attached"):
                    if active:
                        on_snapshot(parse_device_snapshot("\n".join(block)))
                    block = []
                    active = True
                    continue
                if active and not line.strip():
                    on_snapshot(parse_device_snapshot("\n".join(block)))
                    block = []
                    active = False
                    continue
                if active:
                    block.append(line)
            if active and not self._stop_event.is_set():
                on_snapshot(parse_device_snapshot("\n".join(block)))
            if not self._stop_event.is_set() and on_error:
                code = process.poll()
                suffix = f" s kódem {code}" if code not in (None, 0) else ""
                on_error(f"ADB track-devices stream ended unexpectedly{suffix}.")
        except Exception as exc:
            if not self._stop_event.is_set() and on_error:
                on_error(str(exc))
        finally:
            try:
                if process.stdout:
                    process.stdout.close()
            except Exception:
                pass

    def stop(self, timeout: float = 2.0) -> bool:
        """Stop the adb child process; return whether the reader thread ended."""
        self._stop_event.set()
        process = self._process
        thread = self._thread
        if process is not None:
            try:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=max(0.1, timeout))
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=max(0.1, timeout))
            except (OSError, subprocess.SubprocessError):
                pass
        if thread and thread is not threading.current_thread():
            thread.join(timeout=max(0.1, timeout))
        stopped = not bool(thread and thread.is_alive())
        if stopped:
            self._process = None
            self._thread = None
        return stopped
