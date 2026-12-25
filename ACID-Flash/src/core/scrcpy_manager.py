"""Manage official scrcpy sessions for a selected ADB device."""
from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


class ScrcpyError(RuntimeError):
    """Raised for invalid configuration or scrcpy process errors."""


@dataclass(frozen=True)
class ScrcpyLaunchOptions:
    max_size: int = 1920
    max_fps: int = 60
    video_bit_rate: str = "8M"
    video_codec: str = "h264"
    audio: bool = True
    turn_screen_off: bool = False
    record_path: str | None = None


class ScrcpyManager:
    """Start/stop only the scrcpy process created by this manager instance."""

    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    BITRATE_RE = re.compile(r"(?:[1-9]\d{0,2})(?:K|M)\Z", re.IGNORECASE)
    CODECS = {"h264", "h265", "av1"}

    def __init__(
        self,
        executable: str | Path | None = None,
        run: Callable | None = None,
        popen: Callable | None = None,
    ) -> None:
        self.executable = str(executable) if executable else ""
        self._run = run or subprocess.run
        self._popen = popen or subprocess.Popen
        self._process = None
        self._serial: str | None = None

    def set_executable(self, executable: str | Path | None) -> None:
        self.executable = str(executable) if executable else ""

    def _executable(self) -> str:
        value = (self.executable or "").strip()
        if not value:
            raise ScrcpyError("Vyber oficiální scrcpy.exe.")
        path = Path(value).expanduser()
        if not path.is_file():
            raise ScrcpyError(f"scrcpy executable nebyl nalezen: {path}")
        return str(path.resolve())

    def version(self) -> str:
        executable = self._executable()
        try:
            result = self._run(
                [executable, "--version"], capture_output=True, text=True,
                errors="replace", timeout=10,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
            )
        except subprocess.TimeoutExpired as exc:
            raise ScrcpyError("Kontrola scrcpy překročila časový limit.") from exc
        except OSError as exc:
            raise ScrcpyError(f"scrcpy nelze spustit: {exc}") from exc
        output = "\n".join(
            part for part in (result.stdout or "", result.stderr or "") if part
        ).strip()
        if result.returncode != 0:
            raise ScrcpyError(output or f"scrcpy skončilo s kódem {result.returncode}.")
        return output or "scrcpy bylo nalezeno."

    @classmethod
    def validate_options(cls, options: ScrcpyLaunchOptions) -> None:
        if isinstance(options.max_size, bool) or not 320 <= int(options.max_size) <= 8192:
            raise ScrcpyError("Maximální rozměr musí být 320 až 8192 pixelů.")
        if isinstance(options.max_fps, bool) or not 5 <= int(options.max_fps) <= 240:
            raise ScrcpyError("FPS musí být v rozsahu 5 až 240.")
        if not cls.BITRATE_RE.fullmatch(str(options.video_bit_rate).upper()):
            raise ScrcpyError("Bitrate zadej například 4M, 8M nebo 16M.")
        if options.video_codec not in cls.CODECS:
            raise ScrcpyError("Nepodporovaný kodek videa.")
        if options.record_path:
            path = Path(options.record_path).expanduser()
            if path.suffix.casefold() not in {".mp4", ".mkv"}:
                raise ScrcpyError("Záznam musí mít příponu .mp4 nebo .mkv.")
            if not path.parent.exists():
                raise ScrcpyError("Složka pro záznam neexistuje.")

    def command(self, serial: str, options: ScrcpyLaunchOptions) -> list[str]:
        if not self.SERIAL_RE.fullmatch((serial or "").strip()):
            raise ScrcpyError("Neplatné sériové číslo ADB zařízení.")
        self.validate_options(options)
        args = [
            self._executable(),
            "--serial", serial.strip(),
            "--max-size", str(int(options.max_size)),
            "--max-fps", str(int(options.max_fps)),
            "--video-bit-rate", str(options.video_bit_rate).upper(),
            "--video-codec", options.video_codec,
        ]
        if not options.audio:
            args.append("--no-audio")
        if options.turn_screen_off:
            args.append("--turn-screen-off")
        if options.record_path:
            args.extend(["--record", str(Path(options.record_path).expanduser().resolve())])
        return args

    def start(self, serial: str, options: ScrcpyLaunchOptions) -> int:
        if self.is_running():
            raise ScrcpyError("Tento správce už má spuštěnou scrcpy relaci. Nejprve ji ukonči.")
        command = self.command(serial, options)
        kwargs = {
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
        }
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        else:
            kwargs["start_new_session"] = True
        try:
            self._process = self._popen(command, **kwargs)
        except OSError as exc:
            raise ScrcpyError(f"scrcpy nelze spustit: {exc}") from exc
        self._serial = serial.strip()
        return int(getattr(self._process, "pid", 0) or 0)

    def is_running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    @property
    def active_serial(self) -> str | None:
        return self._serial if self.is_running() else None

    def stop(self) -> bool:
        process = self._process
        if process is None:
            return False
        if process.poll() is not None:
            self._process = None
            self._serial = None
            return False
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        self._process = None
        self._serial = None
        return True
