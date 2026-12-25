"""Read-only Android process, foreground activity and package inspection."""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from typing import Callable


class ProcessMonitorError(RuntimeError):
    pass


@dataclass(frozen=True)
class AndroidProcess:
    user: str
    pid: str
    ppid: str
    name: str


class AndroidProcessMonitor:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    PACKAGE_RE = re.compile(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+\Z")

    def __init__(self, adb_path: str | None, runner: Callable | None = None) -> None:
        self.adb_path = adb_path
        self._runner = runner or subprocess.run

    def _run(self, serial: str, suffix: list[str], timeout: int = 30) -> str:
        if not self.adb_path:
            raise ProcessMonitorError("ADB nebylo nalezeno.")
        if not self.SERIAL_RE.fullmatch(serial or ""):
            raise ProcessMonitorError("Neplatné sériové číslo zařízení.")
        try:
            result = self._runner(
                [self.adb_path, "-s", serial, *suffix], capture_output=True, text=True,
                errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise ProcessMonitorError(f"Diagnostika překročila časový limit ({timeout} s).") from exc
        except OSError as exc:
            raise ProcessMonitorError(f"ADB nelze spustit: {exc}") from exc
        output = "\n".join(part for part in (result.stdout or "", result.stderr or "") if part).strip()
        if result.returncode != 0:
            raise ProcessMonitorError(output or f"ADB skončilo s kódem {result.returncode}.")
        return output

    @staticmethod
    def parse_processes(output: str, limit: int = 500) -> list[AndroidProcess]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 2000:
            raise ProcessMonitorError("Limit procesů musí být v rozsahu 1 až 2000.")
        lines = [line.strip() for line in (output or "").splitlines() if line.strip()]
        if len(lines) < 2:
            return []
        headers = lines[0].upper().split()
        pid_idx = next((i for i, col in enumerate(headers) if col == "PID"), None)
        ppid_idx = next((i for i, col in enumerate(headers) if col == "PPID"), None)
        user_idx = next((i for i, col in enumerate(headers) if col in {"USER", "UID"}), None)
        name_idx = next((i for i, col in enumerate(headers) if col in {"NAME", "CMD", "COMMAND"}), None)
        if pid_idx is None or name_idx is None:
            raise ProcessMonitorError("Výstup `ps` má nerozpoznatelný formát.")
        parsed: list[AndroidProcess] = []
        for line in lines[1:]:
            fields = line.split()
            if len(fields) <= max(pid_idx, name_idx):
                continue
            pid = fields[pid_idx]
            if not pid.isdigit():
                continue
            name = " ".join(fields[name_idx:]).strip()
            user = fields[user_idx] if user_idx is not None and user_idx < len(fields) else "?"
            ppid = fields[ppid_idx] if ppid_idx is not None and ppid_idx < len(fields) else "?"
            parsed.append(AndroidProcess(user, pid, ppid, name))
            if len(parsed) >= limit:
                break
        return parsed

    def list_processes(self, serial: str, limit: int = 500) -> list[AndroidProcess]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 2000:
            raise ProcessMonitorError("Limit procesů musí být v rozsahu 1 až 2000.")
        output = self._run(serial, ["shell", "ps", "-A"], timeout=25)
        return self.parse_processes(output, limit)

    def foreground_activity(self, serial: str) -> str:
        output = self._run(serial, ["shell", "dumpsys", "activity", "activities"], timeout=25)
        markers = ("topresumedactivity", "mresumedactivity", "resumedactivity")
        matches = [line.strip() for line in output.splitlines() if any(marker in line.casefold() for marker in markers)]
        return "\n".join(matches[:10]) if matches else "Aktivní aktivita nebyla ve výpisu rozpoznána."

    def package_details(self, serial: str, package: str) -> str:
        if not self.PACKAGE_RE.fullmatch(package or ""):
            raise ProcessMonitorError("Neplatný identifikátor balíčku.")
        output = self._run(serial, ["shell", "dumpsys", "package", package], timeout=30)
        patterns = (
            "package[", "versioncode=", "versionname=", "minsdk=", "targetsdk=", "firstinstalltime",
            "lastupdatetime", "installdatadir", "datadir=", "codepath=", "userid=", "installerpackagename",
        )
        selected = [line.rstrip() for line in output.splitlines()
                    if any(token in line.casefold().replace(" ", "") for token in patterns)]
        if not selected:
            selected = output.splitlines()[:80]
        return "\n".join(selected[:120])

    def package_memory(self, serial: str, package: str) -> str:
        if not self.PACKAGE_RE.fullmatch(package or ""):
            raise ProcessMonitorError("Neplatný identifikátor balíčku.")
        output = self._run(serial, ["shell", "dumpsys", "meminfo", package], timeout=35)
        return "\n".join(output.splitlines()[:120])
    def force_stop_package(self, serial: str, package: str, user_id: int = 0) -> str:
        """Force-stop any installed Android package for the selected user.

        Android itself decides whether a protected/core package can be stopped.
        The caller must display a confirmation because unsaved application work
        can be lost and stopping core packages can destabilize the current UI.
        """
        if not self.PACKAGE_RE.fullmatch(package or ""):
            raise ProcessMonitorError("Neplatný identifikátor balíčku.")
        if isinstance(user_id, bool) or not isinstance(user_id, int) or not 0 <= user_id <= 999999:
            raise ProcessMonitorError("Neplatné Android user ID.")
        output = self._run(serial, ["shell", "am", "force-stop", "--user", str(user_id), package], timeout=30)
        return output or f"Příkaz force-stop byl odeslán pro {package} (user {user_id})."

    def force_stop_third_party_package(self, serial: str, package: str) -> str:
        """Backward-compatible alias; package eligibility is determined by Android."""
        return self.force_stop_package(serial, package)

