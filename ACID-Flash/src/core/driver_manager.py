"""Windows driver-store administration through the built-in PnPUtil tool."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence


class DriverManagerError(RuntimeError):
    """Raised when a Windows driver-store operation cannot be completed."""


@dataclass(frozen=True)
class DriverOperationResult:
    command: tuple[str, ...]
    returncode: int
    output: str


class WindowsDriverManager:
    """Enumerate, add, remove and export third-party Windows driver packages.

    This class delegates trust/signature checks and device matching to Windows.
    It never downloads or silently trusts a driver package.
    """

    OEM_INF_RE = re.compile(r"^oem[0-9]+\.inf$", re.IGNORECASE)
    USB_INSTANCE_RE = re.compile(r"^(?:USB|USBSTOR)\\[A-Za-z0-9_&{}().:+\\ -]{1,240}$", re.IGNORECASE)

    def __init__(
        self,
        pnputil_path: str | Path | None = None,
        runner: Callable[..., subprocess.CompletedProcess] | None = None,
        is_windows: bool | None = None,
    ) -> None:
        self.is_windows = os.name == "nt" if is_windows is None else bool(is_windows)
        self.runner = runner or subprocess.run
        self.pnputil_path = str(pnputil_path) if pnputil_path else self._find_pnputil()

    @staticmethod
    def _find_pnputil() -> str:
        found = shutil.which("pnputil.exe") or shutil.which("pnputil")
        if found:
            return found
        system_root = os.environ.get("SystemRoot") or os.environ.get("WINDIR")
        if system_root:
            candidate = Path(system_root) / "System32" / "pnputil.exe"
            if candidate.is_file():
                return str(candidate)
        return "pnputil.exe"

    def _run(self, args: Sequence[str], timeout: int = 180) -> DriverOperationResult:
        if not self.is_windows:
            raise DriverManagerError("Správa Windows ovladačů je dostupná pouze ve Windows.")
        command = (self.pnputil_path, *map(str, args))
        try:
            proc = self.runner(
                list(command), capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise DriverManagerError(f"PnPUtil překročil časový limit {timeout} s.") from exc
        except OSError as exc:
            raise DriverManagerError(f"PnPUtil se nepodařilo spustit: {exc}") from exc
        output = "\n".join(part.strip() for part in (proc.stdout, proc.stderr) if part and part.strip())
        result = DriverOperationResult(command, int(proc.returncode), output)
        if result.returncode != 0:
            details = output or f"PnPUtil skončil s kódem {result.returncode}."
            if "access is denied" in details.casefold() or "přístup byl odepřen" in details.casefold():
                details += "\nSpusť ACID FLASH jako správce Windows a operaci opakuj."
            raise DriverManagerError(details)
        return result

    @staticmethod
    def is_admin() -> bool:
        if os.name != "nt":
            return False
        try:
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False

    def scan_devices(self) -> DriverOperationResult:
        return self._run(["/scan-devices"], timeout=180)

    def device_action(self, action: str, instance_id: str) -> DriverOperationResult:
        normalized = str(action or "").strip().casefold()
        command_map = {
            "enable": "/enable-device",
            "disable": "/disable-device",
            "restart": "/restart-device",
        }
        if normalized not in command_map:
            raise DriverManagerError("Neznámá PnP akce zařízení.")
        target = str(instance_id or "").strip()
        if not self.USB_INSTANCE_RE.fullmatch(target):
            raise DriverManagerError("Neplatné USB Instance ID. Vyber zařízení z aktuálního seznamu USB.")
        return self._run([command_map[normalized], target], timeout=180)

    def enumerate_drivers(self, include_files: bool = False) -> DriverOperationResult:
        args = ["/enum-drivers"]
        if include_files:
            args.append("/files")
        return self._run(args, timeout=120)

    def install_inf(self, inf_path: str | Path, install_matching: bool = True) -> DriverOperationResult:
        path = Path(inf_path).expanduser().resolve()
        if not path.is_file():
            raise DriverManagerError(f"INF soubor neexistuje: {path}")
        if path.suffix.casefold() != ".inf":
            raise DriverManagerError("Vybraný soubor nemá příponu .inf.")
        args = ["/add-driver", str(path)]
        if install_matching:
            args.append("/install")
        return self._run(args, timeout=300)

    def install_directory(self, directory: str | Path, install_matching: bool = True) -> DriverOperationResult:
        path = Path(directory).expanduser().resolve()
        if not path.is_dir():
            raise DriverManagerError(f"Složka ovladačů neexistuje: {path}")
        inf_files = list(path.rglob("*.inf"))
        if not inf_files:
            raise DriverManagerError(f"Ve složce nebyl nalezen žádný INF soubor: {path}")
        args = ["/add-driver", str(path / "*.inf"), "/subdirs"]
        if install_matching:
            args.append("/install")
        return self._run(args, timeout=600)

    def remove_driver(
        self,
        published_name: str,
        uninstall_from_devices: bool = True,
        force: bool = False,
    ) -> DriverOperationResult:
        name = str(published_name or "").strip()
        if not self.OEM_INF_RE.fullmatch(name):
            raise DriverManagerError("Název ovladače musí mít tvar oem42.inf.")
        args = ["/delete-driver", name]
        if uninstall_from_devices:
            args.append("/uninstall")
        if force:
            args.append("/force")
        return self._run(args, timeout=300)

    def export_driver(self, published_name: str, destination: str | Path) -> DriverOperationResult:
        name = str(published_name or "").strip()
        if name != "*" and not self.OEM_INF_RE.fullmatch(name):
            raise DriverManagerError("Zadej oem42.inf nebo * pro export všech ovladačů.")
        target = Path(destination).expanduser().resolve()
        target.mkdir(parents=True, exist_ok=True)
        return self._run(["/export-driver", name, str(target)], timeout=600)
