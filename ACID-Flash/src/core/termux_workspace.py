"""Termux ecosystem inspection, APK signature matching and safe setup-script staging."""
from __future__ import annotations

import hashlib
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable


class TermuxWorkspaceError(RuntimeError):
    pass


@dataclass(frozen=True)
class TermuxPackageState:
    package_id: str
    name: str
    installed: bool
    version_name: str
    version_code: str
    note: str


@dataclass(frozen=True)
class TermuxSignatureReport:
    paths: tuple[str, ...]
    fingerprints: tuple[str, ...]
    compatible: bool
    message: str


class TermuxWorkspace:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    PACKAGE_RE = re.compile(r"[a-z0-9_][a-z0-9_.-]{1,63}\Z")
    PACKAGES = {
        "git": "Git",
        "python": "Python",
        "openssh": "OpenSSH",
        "vim": "Vim",
        "nano": "Nano",
        "clang": "Clang/LLVM",
        "cmake": "CMake",
        "make": "GNU Make",
        "nodejs": "Node.js",
        "ruby": "Ruby",
        "rust": "Rust",
        "proot-distro": "Proot Distro",
        "termux-api": "Klient Termux:API",
        "wget": "Wget",
        "curl": "cURL",
        "jq": "jq",
        "rsync": "rsync",
        "tmux": "tmux",
    }
    PLUGINS = (
        ("com.termux", "Termux", "Základní terminál a linuxové prostředí."),
        ("com.termux.api", "Termux:API", "Android API pro skripty; vyžaduje doprovodnou aplikaci a oprávnění."),
        ("com.termux.boot", "Termux:Boot", "Spouštění uživatelských skriptů při startu telefonu."),
        ("com.termux.widget", "Termux:Widget", "Spouštění skriptů z widgetu nebo zástupce."),
        ("com.termux.tasker", "Termux:Tasker", "Spouštění příkazů z Taskeru a automatizačních aplikací."),
        ("com.termux.window", "Termux:Float", "Plovoucí terminálové okno."),
        ("com.termux.styling", "Termux:Styling", "Motivy, barvy a písma terminálu."),
    )

    def __init__(self, adb_path: str | None, apksigner_path: str | None = None, runner: Callable | None = None):
        self.adb_path = adb_path
        self.apksigner_path = apksigner_path
        self._runner = runner or subprocess.run

    @staticmethod
    def _run(runner: Callable, command: list[str], timeout: int = 25):
        if not command or not command[0]:
            raise TermuxWorkspaceError("Není nastaven požadovaný nástroj.")
        try:
            return runner(command, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired as exc:
            raise TermuxWorkspaceError("Příkaz překročil časový limit.") from exc
        except OSError as exc:
            raise TermuxWorkspaceError(f"Nástroj nelze spustit: {exc}") from exc

    @classmethod
    def _serial(cls, serial: str) -> str:
        value = str(serial or "").strip()
        if not cls.SERIAL_RE.fullmatch(value):
            raise TermuxWorkspaceError("Neplatné sériové číslo zařízení.")
        return value

    def _adb(self, serial: str, *args: str, timeout: int = 25):
        serial = self._serial(serial)
        return self._run(self._runner, [self.adb_path or "", "-s", serial, *args], timeout)

    def inspect_device(self, serial: str) -> tuple[TermuxPackageState, ...]:
        serial = self._serial(serial)
        state = self._adb(serial, "get-state", timeout=12)
        if state.returncode != 0 or (state.stdout or "").strip().casefold() != "device":
            raise TermuxWorkspaceError("Zařízení není dostupné nebo nebylo autorizováno pro ADB.")
        records = []
        for package_id, name, note in self.PLUGINS:
            proc = self._adb(serial, "shell", "pm", "path", package_id, timeout=12)
            installed = proc.returncode == 0 and "package:" in (proc.stdout or "")
            version_name = ""
            version_code = ""
            if installed:
                detail = self._adb(serial, "shell", "dumpsys", "package", package_id, timeout=18)
                text = (detail.stdout or "") + "\n" + (detail.stderr or "")
                match = re.search(r"\bversionName=([^\s]+)", text)
                code = re.search(r"\bversionCode=(\d+)", text)
                version_name = match.group(1) if match else ""
                version_code = code.group(1) if code else ""
            records.append(TermuxPackageState(package_id, name, installed, version_name, version_code, note))
        return tuple(records)

    @classmethod
    def generate_setup_script(
        cls,
        selected_packages: Iterable[str],
        update_first: bool = True,
        upgrade_packages: bool = False,
    ) -> str:
        selected = []
        for item in selected_packages:
            name = str(item or "").strip().casefold()
            if name not in cls.PACKAGES:
                raise TermuxWorkspaceError(f"Balíček není v bezpečném katalogu: {name}")
            if name not in selected:
                selected.append(name)
        lines = [
            "#!/data/data/com.termux/files/usr/bin/bash",
            "set -euo pipefail",
            "",
            "# ACID FLASH – vytvořený instalační plán Termux.",
            "# Před spuštěním zkontroluj seznam balíčků. Skript nic nestahuje mimo repozitáře Termux.",
        ]
        if update_first:
            lines += ["", "pkg update"]
        if upgrade_packages:
            lines.append("pkg upgrade")
        if selected:
            lines += ["", "pkg install " + " ".join(selected)]
        lines += [
            "",
            "echo 'Hotovo. Zkontroluj výpis případných chyb.'",
            "",
        ]
        return "\n".join(lines)

    def stage_script(self, serial: str, script_path: str | Path) -> str:
        serial = self._serial(serial)
        source = Path(script_path).expanduser().resolve()
        if not source.is_file() or source.stat().st_size > 1024 * 1024:
            raise TermuxWorkspaceError("Skript nebyl nalezen nebo překračuje 1 MB.")
        state = self._adb(serial, "get-state", timeout=12)
        if state.returncode != 0 or (state.stdout or "").strip().casefold() != "device":
            raise TermuxWorkspaceError("Zařízení není dostupné nebo nebylo autorizováno pro ADB.")
        remote_dir = "/sdcard/Download/ACID-FLASH-Termux"
        mkdir = self._adb(serial, "shell", "mkdir", "-p", remote_dir, timeout=12)
        if mkdir.returncode != 0:
            raise TermuxWorkspaceError((mkdir.stderr or mkdir.stdout or "Nelze vytvořit cílovou složku.").strip())
        remote = remote_dir + "/" + source.name
        pushed = self._adb(serial, "push", str(source), remote, timeout=60)
        if pushed.returncode != 0:
            raise TermuxWorkspaceError((pushed.stderr or pushed.stdout or "Přenos skriptu selhal.").strip())
        return remote

    def compare_apk_signatures(self, apk_paths: Iterable[str | Path]) -> TermuxSignatureReport:
        paths = tuple(str(Path(p).expanduser().resolve()) for p in apk_paths)
        if len(paths) < 2:
            raise TermuxWorkspaceError("Vyber alespoň dvě APK aplikace nebo pluginů Termux.")
        fingerprints = []
        for path in paths:
            if not Path(path).is_file():
                raise TermuxWorkspaceError(f"APK nebylo nalezeno: {path}")
            proc = self._run(
                self._runner,
                [self.apksigner_path or "", "verify", "--print-certs", path],
                40,
            )
            if proc.returncode != 0:
                raise TermuxWorkspaceError((proc.stderr or proc.stdout or f"apksigner odmítl {path}.").strip())
            output = (proc.stdout or "") + "\n" + (proc.stderr or "")
            match = re.search(r"certificate SHA-256 digest:\s*([0-9a-fA-F: ]+)", output, re.I)
            if not match:
                raise TermuxWorkspaceError(f"Nelze získat SHA-256 certifikátu APK: {Path(path).name}")
            digest = re.sub(r"[^0-9a-fA-F]", "", match.group(1)).lower()
            if len(digest) != 64:
                raise TermuxWorkspaceError(f"Neplatný SHA-256 certifikátu: {Path(path).name}")
            fingerprints.append(digest)
        compatible = len(set(fingerprints)) == 1
        message = (
            "Všechna APK používají stejný podpisový certifikát."
            if compatible else
            "Podpisové certifikáty se liší. Termux a jeho pluginy z různých distribučních zdrojů nemíchej."
        )
        return TermuxSignatureReport(paths, tuple(fingerprints), compatible, message)
