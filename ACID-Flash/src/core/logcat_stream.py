"""Bounded live Android logcat streaming for one explicitly selected ADB device."""
from __future__ import annotations

import queue
import re
import subprocess
import threading
from typing import Callable


class AndroidLogcatStreamError(RuntimeError):
    """Invalid stream configuration or failure to start/stop logcat."""


class AndroidLogcatMonitor:
    """Read live logcat output on a worker thread and expose a bounded queue.

    Filters are applied locally so user-provided text is never interpolated into
    a shell command. The ADB process is always scoped to one validated serial.
    """

    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    PRIORITIES = frozenset({"V", "D", "I", "W", "E", "F"})

    def __init__(self, adb_path: str | None, popen: Callable | None = None,
                 max_buffer_lines: int = 5000) -> None:
        if isinstance(max_buffer_lines, bool) or not isinstance(max_buffer_lines, int) or max_buffer_lines < 10:
            raise ValueError("Velikost logcat bufferu musí být celé číslo alespoň 10.")
        self.adb_path = adb_path
        self._popen = popen or subprocess.Popen
        self._lines: queue.Queue[str] = queue.Queue(maxsize=max_buffer_lines)
        self._lock = threading.RLock()
        self._process = None
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._dropped_lines = 0
        self._last_error = ""
        self._last_exit_code: int | None = None

    @classmethod
    def validate_options(cls, serial: str, minimum_priority: str = "V",
                         tag_filter: str = "", text_filter: str = "") -> tuple[str, str, str, str]:
        serial = str(serial or "").strip()
        if not cls.SERIAL_RE.fullmatch(serial):
            raise AndroidLogcatStreamError("Neplatné sériové číslo zařízení.")
        priority = str(minimum_priority or "V").upper().strip()
        if priority not in cls.PRIORITIES:
            raise AndroidLogcatStreamError("Neplatná úroveň logcat.")
        tag_filter = str(tag_filter or "")
        text_filter = str(text_filter or "")
        if len(tag_filter) > 128 or len(text_filter) > 512:
            raise AndroidLogcatStreamError("Filtr logcat je příliš dlouhý.")
        return serial, priority, tag_filter, text_filter

    @property
    def running(self) -> bool:
        with self._lock:
            process = self._process
            thread = self._thread
        if process is None or thread is None or not thread.is_alive():
            return False
        try:
            return process.poll() is None
        except Exception:
            return thread.is_alive()

    @property
    def last_exit_code(self) -> int | None:
        with self._lock:
            return self._last_exit_code

    @property
    def last_error(self) -> str:
        with self._lock:
            return self._last_error

    def start(self, serial: str, minimum_priority: str = "V", tag_filter: str = "",
              text_filter: str = "") -> tuple[str, ...]:
        serial, priority, tag_filter, text_filter = self.validate_options(
            serial, minimum_priority, tag_filter, text_filter
        )
        if not self.adb_path:
            raise AndroidLogcatStreamError("ADB nebylo nalezeno.")
        with self._lock:
            previous_thread = self._thread
            if previous_thread is not None and previous_thread.is_alive():
                message = (
                    "Živé sledování logcat už běží."
                    if self.running else
                    "Předchozí relace Logcat se ještě ukončuje. Zkus spuštění znovu za okamžik."
                )
                raise AndroidLogcatStreamError(message)
            self._clear_queue()
            self._dropped_lines = 0
            self._last_error = ""
            self._last_exit_code = None
            stop_event = threading.Event()
            self._stop_event = stop_event
            command = (
                str(self.adb_path), "-s", serial, "logcat", "-v", "threadtime", f"*:{priority}"
            )
            try:
                process = self._popen(
                    list(command), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                    bufsize=1, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except OSError as exc:
                raise AndroidLogcatStreamError(f"Živé logcat nelze spustit: {exc}") from exc
            if getattr(process, "stdout", None) is None:
                try:
                    process.terminate()
                except Exception:
                    pass
                raise AndroidLogcatStreamError("ADB proces neposkytl výstupní proud.")
            self._process = process
            thread = threading.Thread(
                target=self._read_output,
                args=(process, tag_filter.casefold(), text_filter.casefold(), stop_event),
                daemon=True,
                name="ACID-FLASH-Logcat",
            )
            self._thread = thread
            try:
                thread.start()
            except Exception:
                self._process = None
                self._thread = None
                try:
                    process.terminate()
                except Exception:
                    pass
                raise
        return command

    def _read_output(self, process, tag_filter: str, text_filter: str, stop_event: threading.Event) -> None:
        try:
            stream = process.stdout
            for raw_line in stream:
                if stop_event.is_set():
                    break
                line = str(raw_line).rstrip("\r\n")
                folded = line.casefold()
                if tag_filter and tag_filter not in folded:
                    continue
                if text_filter and text_filter not in folded:
                    continue
                self._enqueue(line)
            try:
                exit_code = process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                if stop_event.is_set():
                    process.kill()
                    exit_code = process.wait(timeout=2)
                else:
                    exit_code = None
            with self._lock:
                self._last_exit_code = exit_code
                if exit_code not in (0, None) and not stop_event.is_set():
                    self._last_error = f"ADB logcat skončilo s kódem {exit_code}."
        except Exception as exc:
            with self._lock:
                self._last_error = str(exc)
        finally:
            try:
                process.stdout.close()
            except Exception:
                pass

    def _enqueue(self, line: str) -> None:
        try:
            self._lines.put_nowait(line)
            return
        except queue.Full:
            pass
        try:
            self._lines.get_nowait()
        except queue.Empty:
            pass
        with self._lock:
            self._dropped_lines += 1
        try:
            self._lines.put_nowait(line)
        except queue.Full:
            with self._lock:
                self._dropped_lines += 1

    def drain(self, limit: int = 250) -> tuple[list[str], int]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 5000:
            raise ValueError("Limit načtení musí být v rozsahu 1 až 5000.")
        result: list[str] = []
        for _ in range(limit):
            try:
                result.append(self._lines.get_nowait())
            except queue.Empty:
                break
        with self._lock:
            dropped = self._dropped_lines
            self._dropped_lines = 0
        return result, dropped

    def stop(self) -> bool:
        """Request process termination without waiting on the UI thread."""
        with self._lock:
            stop_event = self._stop_event
            process = self._process
        stop_event.set()
        if process is None:
            return False
        try:
            if process.poll() is None:
                process.terminate()
                return True
        except OSError as exc:
            with self._lock:
                self._last_error = f"ADB logcat se nepodařilo ukončit: {exc}"
            raise AndroidLogcatStreamError(self._last_error) from exc
        return False

    def _clear_queue(self) -> None:
        while True:
            try:
                self._lines.get_nowait()
            except queue.Empty:
                break
