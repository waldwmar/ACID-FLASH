"""Safe, bounded Perfetto trace collection for one authorized ADB device."""
from __future__ import annotations

import hashlib
import re
import subprocess
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable


class PerfettoRecorderError(RuntimeError):
    """Perfetto is unavailable or trace capture could not be completed."""


@dataclass(frozen=True)
class PerfettoRecordingResult:
    serial: str
    output_path: Path
    duration_seconds: int
    categories: tuple[str, ...]
    size_bytes: int
    sha256: str
    command_output: str
    cleanup_warning: str = ""


class PerfettoRecorder:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    CATEGORY_RE = re.compile(r"[a-z][a-z0-9_]{0,31}\Z")
    ALLOWED_CATEGORIES = frozenset({
        "sched", "freq", "gfx", "view", "am", "wm", "input", "binder_driver",
        "dalvik", "power", "camera", "audio", "memory", "disk", "idle",
    })
    REMOTE_DIRECTORY = "/data/misc/perfetto-traces"

    def __init__(self, adb_path: str | None, runner: Callable | None = None) -> None:
        self.adb_path = str(adb_path) if adb_path else None
        self._runner = runner or subprocess.run

    def _serial(self, serial: str) -> str:
        value = (serial or "").strip()
        if not self.SERIAL_RE.fullmatch(value):
            raise PerfettoRecorderError("Identifikátor ADB zařízení obsahuje nepovolené znaky.")
        return value

    def _require_adb(self) -> str:
        if not self.adb_path:
            raise PerfettoRecorderError("ADB nebylo nalezeno. Nastav Android Platform-Tools.")
        return self.adb_path

    def _run(self, args: list[str], timeout: int) -> str:
        adb = self._require_adb()
        try:
            result = self._runner(
                [adb, *args], capture_output=True, text=True, errors="replace",
                timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise PerfettoRecorderError("Záznam Perfetto překročil časový limit.") from exc
        except OSError as exc:
            raise PerfettoRecorderError(f"ADB nelze spustit: {exc}") from exc
        stdout = result.stdout or ""
        stderr = result.stderr or ""
        combined = "\n".join(part for part in (stdout, stderr) if part).strip()
        if result.returncode != 0:
            raise PerfettoRecorderError(combined or f"ADB skončilo s kódem {result.returncode}.")
        return combined

    @classmethod
    def validate_categories(cls, categories: Iterable[str] | None) -> tuple[str, ...]:
        values = tuple(categories or ("sched", "freq", "gfx", "view", "am", "wm"))
        if not values or len(values) > len(cls.ALLOWED_CATEGORIES):
            raise PerfettoRecorderError("Vyber alespoň jednu a nejvýše 15 podporovaných kategorií Perfetto.")
        if any(not isinstance(item, str) or not cls.CATEGORY_RE.fullmatch(item) or item not in cls.ALLOWED_CATEGORIES for item in values):
            raise PerfettoRecorderError("Výběr obsahuje nepovolenou kategorii Perfetto.")
        if len(set(values)) != len(values):
            raise PerfettoRecorderError("Kategorie Perfetto se nesmí opakovat.")
        return values

    def available_categories(self, serial: str) -> tuple[str, ...]:
        """Return supported atrace categories advertised by this device.

        Android documents that simple-mode atrace categories vary by Android
        version and device. Never assume a profile is available everywhere.
        """
        device = self._serial(serial)
        output = self._run(["-s", device, "shell", "atrace", "--list_categories"], timeout=15)
        found: list[str] = []
        for line in output.splitlines():
            match = re.match(r"^\s*([a-z][a-z0-9_]*)\s+-", line.strip(), re.I)
            if match:
                category = match.group(1).casefold()
                if category in self.ALLOWED_CATEGORIES and category not in found:
                    found.append(category)
        if not found:
            raise PerfettoRecorderError(
                "Zařízení nevrátilo rozpoznatelné atrace kategorie. Výpis atrace může být omezený verzí Androidu nebo výrobcem."
            )
        return tuple(found)

    def is_available(self, serial: str) -> bool:
        device = self._serial(serial)
        try:
            output = self._run(["-s", device, "shell", "command", "-v", "perfetto"], timeout=10)
        except PerfettoRecorderError as exc:
            if "časový limit" in str(exc):
                raise
            return False
        return bool(output.strip()) and "not found" not in output.casefold()

    def record(
        self,
        serial: str,
        output_path: str | Path,
        duration_seconds: int = 15,
        categories: Iterable[str] | None = None,
    ) -> PerfettoRecordingResult:
        device = self._serial(serial)
        if isinstance(duration_seconds, bool) or not isinstance(duration_seconds, int) or not 1 <= duration_seconds <= 300:
            raise PerfettoRecorderError("Délka Perfetto záznamu musí být celé číslo od 1 do 300 sekund.")
        selected_categories = self.validate_categories(categories)
        target = Path(output_path).expanduser().resolve()
        if target.suffix.casefold() != ".pftrace":
            raise PerfettoRecorderError("Výstupní soubor musí mít příponu .pftrace.")
        if not target.parent.is_dir():
            raise PerfettoRecorderError("Cílová složka pro Perfetto stopu neexistuje.")
        if target.exists():
            raise PerfettoRecorderError("Cílový soubor už existuje; ACID FLASH jej nepřepíše.")
        if not self.is_available(device):
            raise PerfettoRecorderError("Zařízení nemá dostupný příkaz perfetto nebo jej odmítlo spustit.")

        remote_path = f"{self.REMOTE_DIRECTORY}/acidflash_{uuid.uuid4().hex}.pftrace"
        command_output = ""
        cleanup_warning = ""
        temp_path: Path | None = None
        target_created = False
        result: PerfettoRecordingResult | None = None
        try:
            command_output = self._run(
                ["-s", device, "shell", "perfetto", "--out", remote_path,
                 "--time", f"{duration_seconds}s", *selected_categories],
                timeout=duration_seconds + 45,
            )
            with tempfile.NamedTemporaryFile(prefix="acidflash-perfetto-", suffix=".partial", dir=target.parent, delete=False) as handle:
                temp_path = Path(handle.name)
            temp_path.unlink(missing_ok=True)
            self._run(["-s", device, "pull", remote_path, str(temp_path)], timeout=45)
            if not temp_path.is_file() or temp_path.stat().st_size <= 0:
                raise PerfettoRecorderError("ADB pull nevrátil neprázdný Perfetto trace soubor.")
            # Exclusive create protects a destination that appears while capture is running.
            with target.open("xb") as destination, temp_path.open("rb") as source:
                target_created = True
                while chunk := source.read(1024 * 1024):
                    destination.write(chunk)
            temp_path.unlink(missing_ok=True)
            temp_path = None
            digest = hashlib.sha256()
            with target.open("rb") as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(chunk)
            result = PerfettoRecordingResult(
                serial=device, output_path=target, duration_seconds=duration_seconds,
                categories=selected_categories, size_bytes=target.stat().st_size,
                sha256=digest.hexdigest(), command_output=command_output,
            )
        except PerfettoRecorderError:
            if target_created:
                target.unlink(missing_ok=True)
            raise
        except FileExistsError as exc:
            raise PerfettoRecorderError("Cílový soubor byl vytvořen během záznamu; nebyl přepsán.") from exc
        except OSError as exc:
            if target_created:
                target.unlink(missing_ok=True)
            raise PerfettoRecorderError(f"Lokální Perfetto stopu nelze uložit: {exc}") from exc
        finally:
            if temp_path:
                temp_path.unlink(missing_ok=True)
            try:
                self._run(["-s", device, "shell", "rm", "-f", remote_path], timeout=10)
            except PerfettoRecorderError as exc:
                cleanup_warning = str(exc)

        if result is None:
            raise PerfettoRecorderError("Perfetto záznam nebyl dokončen.")
        return PerfettoRecordingResult(
            serial=result.serial, output_path=result.output_path,
            duration_seconds=result.duration_seconds, categories=result.categories,
            size_bytes=result.size_bytes, sha256=result.sha256,
            command_output=result.command_output, cleanup_warning=cleanup_warning,
        )
