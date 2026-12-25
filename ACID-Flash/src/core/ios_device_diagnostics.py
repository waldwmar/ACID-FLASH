"""Read-only iPhone/iPad USB diagnostics through libimobiledevice/libirecovery."""
from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


class IOSDeviceDiagnosticsError(RuntimeError):
    pass


@dataclass(frozen=True)
class IOSDevice:
    udid: str


class IOSDeviceDiagnostics:
    UDID_RE = re.compile(r"[A-Fa-f0-9]{16,64}\Z")
    INFO_KEYS = (
        ("Název zařízení", "DeviceName"),
        ("Třída zařízení", "DeviceClass"),
        ("Produkt", "ProductType"),
        ("Verze iOS/iPadOS", "ProductVersion"),
        ("Build", "BuildVersion"),
        ("Model number", "ModelNumber"),
        ("Hardware model", "HardwareModel"),
        ("ActivationState (informativní)", "ActivationState"),
    )
    RECOVERY_KEYS = ("MODE", "PRODUCT", "MODEL", "NAME", "SRTG")

    def __init__(self, tool_directory: str | None = None, runner: Callable | None = None) -> None:
        self.tool_directory = str(Path(tool_directory).expanduser().resolve()) if tool_directory else ""
        self._runner = runner or subprocess.run

    def set_tool_directory(self, directory: str | None) -> None:
        self.tool_directory = str(Path(directory).expanduser().resolve()) if directory else ""

    def _tool(self, name: str) -> str | None:
        if self.tool_directory:
            root = Path(self.tool_directory)
            for filename in (f"{name}.exe", name):
                candidate = root / filename
                if candidate.is_file():
                    return str(candidate.resolve())
        return shutil.which(name) or shutil.which(f"{name}.exe")

    def available_tools(self) -> dict[str, bool]:
        return {name: bool(self._tool(name)) for name in ("idevice_id", "ideviceinfo", "irecovery")}

    def _run(self, tool_name: str, args: list[str], timeout: int = 12, allow_failure: bool = False) -> str:
        executable = self._tool(tool_name)
        if not executable:
            raise IOSDeviceDiagnosticsError(
                f"Nástroj {tool_name} nebyl nalezen. Nastav složku libimobiledevice/libirecovery v Nastavení."
            )
        try:
            proc = self._runner(
                [executable, *args], capture_output=True, text=True, errors="replace",
                timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise IOSDeviceDiagnosticsError(f"{tool_name} překročil časový limit ({timeout} s).") from exc
        except OSError as exc:
            raise IOSDeviceDiagnosticsError(f"Nástroj {tool_name} nelze spustit: {exc}") from exc
        output = "\n".join(part for part in (proc.stdout or "", proc.stderr or "") if part).strip()
        if proc.returncode != 0 and not allow_failure:
            raise IOSDeviceDiagnosticsError(output or f"{tool_name} skončil s kódem {proc.returncode}.")
        return output

    @classmethod
    def validate_udid(cls, udid: str) -> str:
        value = (udid or "").strip()
        if not cls.UDID_RE.fullmatch(value):
            raise IOSDeviceDiagnosticsError("Neplatný formát iOS UDID.")
        return value

    def list_devices(self) -> list[IOSDevice]:
        output = self._run("idevice_id", ["-l"], timeout=15)
        found = sorted({line.strip() for line in output.splitlines() if self.UDID_RE.fullmatch(line.strip())})
        return [IOSDevice(udid=item) for item in found]

    def inspect_device(self, udid: str) -> dict[str, str]:
        udid = self.validate_udid(udid)
        if not self._tool("ideviceinfo"):
            raise IOSDeviceDiagnosticsError("Nástroj ideviceinfo nebyl nalezen.")
        report = {"Identifikátor zařízení": udid[:8] + "… (zkráceno)"}
        for label, key in self.INFO_KEYS:
            try:
                value = self._run("ideviceinfo", ["-u", udid, "-k", key], timeout=10, allow_failure=True)
                report[label] = value[:300] if value else "Nedostupné / zařízení nevrátilo hodnotu"
            except IOSDeviceDiagnosticsError as exc:
                # Preserve other information if one key is unavailable.
                report[label] = f"Nedostupné: {exc}"
        report["Poznámka"] = (
            "Údaje pocházejí z vybraných klíčů Lockdown přes ideviceinfo. Pokud iPhone/iPad požaduje "
            "důvěru tomuto počítači, potvrď ji na samotném zařízení. ActivationState je pouze informativní; "
            "tento modul nemění aktivaci, Apple účet, heslo ani bezpečnostní zámky."
        )
        return report

    def inspect_recovery(self) -> dict[str, str]:
        output = self._run("irecovery", ["-q"], timeout=15, allow_failure=True)
        if not output or any(marker in output.casefold() for marker in ("no device", "unable to connect", "error: no device")):
            return {
                "Stav": "Recovery / DFU zařízení nebylo detekováno.",
                "Poznámka": "irecovery -q pouze zjišťuje stav přes USB; neprovádí reset ani změnu režimu.",
            }
        result: dict[str, str] = {"Stav": "Odpověď z iBoot / Recovery rozhraní byla přijata."}
        for raw in output.splitlines():
            line = raw.strip()
            if not line or ":" not in line:
                continue
            key, value = line.split(":", 1)
            key = key.strip().upper()
            if key in self.RECOVERY_KEYS:
                result[key] = value.strip()[:300]
        # Do not expose unique hardware identifiers that irecovery may include in -q output.
        result["Poznámka"] = (
            "Výstup ECID, IMEI, NONC, SNON a dalších jedinečných identifikátorů je záměrně vynechán. "
            "Diagnostika pouze čte Recovery/DFU stav; neodesílá payload, příkazy do iBoot ani firmware."
        )
        return result
