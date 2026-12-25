"""Read-only inventory of locally installed Android and device-service CLIs."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping


class CLICapabilityAuditError(RuntimeError):
    """The executable inventory could not be collected."""


@dataclass(frozen=True)
class CLIToolCapability:
    name: str
    executable: str
    version: str
    capabilities: tuple[str, ...]
    status: str


@dataclass(frozen=True)
class CLICapabilityReport:
    tools: tuple[CLIToolCapability, ...]
    missing_tools: tuple[str, ...]

    @property
    def detected_count(self) -> int:
        return len(self.tools)

    def render_text(self) -> str:
        lines = [
            "ACID FLASH | LOCAL CLI CAPABILITY AUDIT",
            "=" * 68,
            f"Nalezené nástroje: {self.detected_count}",
            "",
        ]
        for tool in self.tools:
            lines.extend([
                f"{tool.name}: {tool.status}",
                f"  Cesta: {tool.executable}",
                f"  Verze: {tool.version or 'nezjištěna'}",
                f"  Rozpoznané příkazy / přepínače: {', '.join(tool.capabilities) or 'z nápovědy nelze určit'}",
            ])
        if self.missing_tools:
            lines.extend(["", "NENALEZENÉ VOLITELNÉ NÁSTROJE:"])
            lines.extend(f"• {name}" for name in self.missing_tools)
        lines.extend([
            "",
            "Kontrola spouští pouze verzi a nápovědu. Neprovádí instalaci, aktualizaci, připojení zařízení, flash, erase ani jiné servisní příkazy.",
            "Rozpoznání schopností je konzervativní: položka se uvede jen tehdy, když ji obsahuje výstup nápovědy konkrétního programu.",
        ])
        return "\n".join(lines)


@dataclass(frozen=True)
class _ToolSpec:
    label: str
    version_args: tuple[str, ...]
    help_args: tuple[str, ...]
    markers: tuple[tuple[str, str], ...]


class CLICapabilityAuditor:
    """Probe selected executables using bounded, non-mutating help commands."""

    MAX_OUTPUT_CHARS = 64 * 1024
    TIMEOUT_SECONDS = 8
    SPECS = (
        _ToolSpec("ADB", ("version",), ("help",), (
            ("devices", "devices"), ("connect", "connect"), ("pair", "pair"),
            ("mdns", "mdns"), ("forward", "forward"), ("reverse", "reverse"),
            ("push", "push"), ("pull", "pull"), ("install", "install"), ("bugreport", "bugreport"),
        )),
        _ToolSpec("Fastboot", ("--version",), ("--help",), (
            ("devices", "devices"), ("getvar", "getvar"), ("flash", "flash"),
            ("boot", "boot"), ("reboot", "reboot"), ("oem", "oem"),
        )),
        _ToolSpec("Android CLI", ("--version",), ("--help",), (
            ("install", "install"), ("run", "run"), ("screen capture", r"screen\s+capture"),
            ("layout", "layout"), ("sdk install", r"sdk\s+install"),
        )),
        _ToolSpec("sdkmanager", ("--version",), ("--help",), (
            ("list", "--list|list"), ("install", "--install|install"),
            ("uninstall", "--uninstall|uninstall"), ("update", "--update|update"),
            ("licenses", "--licenses|licenses"),
        )),
        _ToolSpec("Android Emulator", ("-version",), ("-help",), (
            ("list-avds", "-list-avds"), ("avd", "-avd"), ("wipe-data", "-wipe-data"),
            ("no-window", "-no-window"),
        )),
        _ToolSpec("scrcpy", ("--version",), ("--help",), (
            ("video", "--video"), ("audio", "--audio"), ("record", "--record"),
            ("tcpip", "--tcpip"), ("max-size", "--max-size"),
        )),
        _ToolSpec("idevicerestore", ("--version",), ("--help",), (
            ("erase", "--erase"), ("udid", "--udid"), ("no-action", "--no-action"),
            ("latest", "--latest"),
        )),
        _ToolSpec("payload-dumper-go", ("--version",), ("--help",), (
            ("list", "list"), ("extract", "extract"), ("metadata", "metadata"),
        )),
    )

    def __init__(self, runner: Callable | None = None, which: Callable | None = None, platform_name: str | None = None) -> None:
        self._runner = runner or subprocess.run
        self._which = which or shutil.which
        self._platform_name = platform_name or os.name

    def _resolve(self, configured: str | Path | None, fallback: str) -> str | None:
        if configured:
            value = str(configured).strip()
            if value:
                path = Path(value).expanduser()
                if path.is_file():
                    return str(path.resolve())
                resolved = self._which(value)
                if resolved:
                    return str(Path(resolved).resolve())
        found = self._which(fallback)
        return str(Path(found).resolve()) if found else None

    def _command(self, executable: str, args: tuple[str, ...]) -> list[str]:
        command = [executable, *args]
        if self._platform_name == "nt" and Path(executable).suffix.casefold() in {".bat", ".cmd"}:
            return [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/s", "/c", subprocess.list2cmdline(command)]
        return command

    def _run_text(self, executable: str, args: tuple[str, ...]) -> tuple[str, str]:
        try:
            result = self._runner(
                self._command(executable, args), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=self.TIMEOUT_SECONDS,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired:
            return "", f"Příkaz {args!r} překročil časový limit {self.TIMEOUT_SECONDS} s."
        except OSError as exc:
            return "", f"Nástroj nelze spustit: {exc}"
        output = "\n".join(part for part in (result.stdout or "", result.stderr or "") if part)
        return output[:self.MAX_OUTPUT_CHARS], ("" if result.returncode == 0 else f"exit={result.returncode}")

    @staticmethod
    def _version_line(output: str) -> str:
        for line in (output or "").splitlines():
            value = line.strip()
            if value:
                return value[:240]
        return ""

    @staticmethod
    def _capabilities(output: str, markers: tuple[tuple[str, str], ...]) -> tuple[str, ...]:
        folded = (output or "").casefold()
        found: list[str] = []
        for label, marker in markers:
            try:
                matched = re.search(marker, folded, re.I)
            except re.error:
                matched = None
            if matched:
                found.append(label)
        return tuple(found)

    def inspect(self, paths: Mapping[str, str | Path | None] | None = None) -> CLICapabilityReport:
        supplied = {str(key).casefold(): value for key, value in (paths or {}).items()}
        aliases = {
            "adb": ("adb", "adb"),
            "fastboot": ("fastboot", "fastboot"),
            "android cli": ("android_cli", "android"),
            "sdkmanager": ("sdkmanager", "sdkmanager"),
            "android emulator": ("emulator", "emulator"),
            "scrcpy": ("scrcpy", "scrcpy"),
            "idevicerestore": ("idevicerestore", "idevicerestore"),
            "payload-dumper-go": ("payload_dumper_go", "payload-dumper-go"),
        }
        discovered: list[CLIToolCapability] = []
        missing: list[str] = []
        for spec in self.SPECS:
            key = spec.label.casefold()
            alias, fallback = aliases[key]
            configured = supplied.get(alias.casefold(), supplied.get(key))
            executable = self._resolve(configured, fallback)
            if not executable:
                missing.append(spec.label)
                continue
            version_output, version_status = self._run_text(executable, spec.version_args)
            help_output, help_status = self._run_text(executable, spec.help_args)
            version = self._version_line(version_output)
            capabilities = self._capabilities(help_output, spec.markers)
            status = "nalezen a spustitelný" if not version_status and not help_status else "nalezen; některé probe příkazy selhaly"
            discovered.append(CLIToolCapability(spec.label, executable, version, capabilities, status))
        return CLICapabilityReport(tuple(discovered), tuple(missing))
