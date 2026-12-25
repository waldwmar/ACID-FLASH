"""iOS device servicing via the official libimobiledevice command-line tools.

The module does not bypass Apple's trust, passcode, activation, or signing checks.
Commands are argument-vector based (never shell=True) and target an explicit UDID.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import signal
import stat
import time
import zipfile
import plistlib
from pathlib import Path, PurePosixPath
from typing import Callable

from src.core.ios_device_diagnostics import IOSDeviceDiagnostics


class IOSServiceToolsError(RuntimeError):
    """Raised when an iOS service operation cannot be completed."""


class IOSServiceTools:
    BUNDLE_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,254}\Z")
    PAIRING_ACTIONS = {"pair", "validate", "unpair"}
    DEVICE_ACTIONS = {"restart", "shutdown", "sleep"}
    APP_SCOPES = {"user", "system", "all"}
    DEVELOPER_MODE_ACTIONS = {"list", "enable", "arm", "confirm", "reveal"}

    TOOL_NAMES = (
        "idevicepair", "ideviceinstaller", "idevicediagnostics",
        "ideviceenterrecovery", "idevicescreenshot", "ideviceimagemounter",
        "idevicedevmodectl", "idevicecrashreport", "idevicesyslog", "idevicerestore",
    )

    def __init__(self, tool_directory: str | None = None, runner: Callable | None = None,
                 popen_factory: Callable | None = None) -> None:
        self.tool_directory = str(Path(tool_directory).expanduser().resolve()) if tool_directory else ""
        self._runner = runner or subprocess.run
        self._popen = popen_factory or subprocess.Popen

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
        return {name: bool(self._tool(name)) for name in self.TOOL_NAMES}

    @staticmethod
    def validate_udid(udid: str) -> str:
        try:
            return IOSDeviceDiagnostics.validate_udid(udid)
        except Exception as exc:
            raise IOSServiceToolsError("Neplatný formát iOS UDID.") from exc

    def _run(self, tool_name: str, args: list[str], timeout: int = 60) -> str:
        executable = self._tool(tool_name)
        if not executable:
            raise IOSServiceToolsError(
                f"Nástroj {tool_name} nebyl nalezen. Nastav složku iOS Tools v Nastavení."
            )
        try:
            proc = self._runner(
                [executable, *args], capture_output=True, text=True, errors="replace",
                timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise IOSServiceToolsError(f"{tool_name} překročil časový limit ({timeout} s).") from exc
        except OSError as exc:
            raise IOSServiceToolsError(f"Nástroj {tool_name} nelze spustit: {exc}") from exc
        output = "\n".join(part for part in (proc.stdout or "", proc.stderr or "") if part).strip()
        if proc.returncode != 0:
            raise IOSServiceToolsError(output or f"{tool_name} skončil s kódem {proc.returncode}.")
        return output or f"{tool_name}: operace dokončena."

    def pairing(self, udid: str, action: str) -> str:
        udid = self.validate_udid(udid)
        if action not in self.PAIRING_ACTIONS:
            raise IOSServiceToolsError("Neplatná operace párování.")
        return self._run("idevicepair", ["-u", udid, action], timeout=45)

    def list_apps(self, udid: str, scope: str = "all") -> str:
        udid = self.validate_udid(udid)
        if scope not in self.APP_SCOPES:
            raise IOSServiceToolsError("Rozsah aplikací musí být user, system nebo all.")
        return self._run("ideviceinstaller", ["-u", udid, "list", f"--{scope}"], timeout=180)

    def install_ipa(self, udid: str, ipa_path: str) -> str:
        udid = self.validate_udid(udid)
        path = Path(ipa_path).expanduser().resolve()
        if not path.is_file() or path.suffix.casefold() != ".ipa" or path.stat().st_size <= 0:
            raise IOSServiceToolsError("Vyber existující neprázdný soubor .ipa.")
        # The device still validates package signature, provisioning, compatibility and trust.
        return self._run("ideviceinstaller", ["-u", udid, "-w", "install", str(path)], timeout=900)

    def erase_restore(self, udid: str, ipsw_path: str, *, confirmation_phrase: str) -> str:
        """Perform an Apple-signed full iOS restore from a local IPSW.

        idevicerestore --erase removes device data. It does not bypass
        Activation Lock, passcode policy, Apple signing or device ownership.
        --udid is supported for devices in normal mode.
        """
        udid = self.validate_udid(udid)
        if confirmation_phrase != "ERASE AND RESTORE IOS":
            raise IOSServiceToolsError("Pro úplné smazání napiš přesně: ERASE AND RESTORE IOS")
        raw_path = Path(ipsw_path).expanduser()
        if raw_path.is_symlink():
            raise IOSServiceToolsError("IPSW nesmí být symbolický odkaz.")
        path = raw_path.resolve()
        if not path.is_file() or path.suffix.casefold() != ".ipsw" or path.stat().st_size <= 0:
            raise IOSServiceToolsError("Vyber existující neprázdný soubor .ipsw.")
        try:
            with zipfile.ZipFile(path) as archive:
                infos = archive.infolist()
                names = [item.filename.replace("\\", "/") for item in infos]
                if len(names) > 100000:
                    raise IOSServiceToolsError("IPSW obsahuje neobvykle mnoho položek.")
                seen = set()
                for item, name in zip(infos, names):
                    if (name.startswith("/") or re.match(r"^[A-Za-z]:", name)
                            or ".." in PurePosixPath(name).parts or "\x00" in name):
                        raise IOSServiceToolsError("IPSW obsahuje nebezpečnou cestu v archivu.")
                    normalized = name.casefold()
                    if normalized in seen:
                        raise IOSServiceToolsError("IPSW obsahuje duplicitní cestu v archivu.")
                    seen.add(normalized)
                    mode = (item.external_attr >> 16) & 0xFFFF
                    if stat.S_ISLNK(mode):
                        raise IOSServiceToolsError("IPSW obsahuje symbolický odkaz; obnova byla zablokována.")
                if "BuildManifest.plist" not in names:
                    raise IOSServiceToolsError("IPSW neobsahuje kořenový BuildManifest.plist.")
                manifest = archive.getinfo("BuildManifest.plist")
                if manifest.file_size <= 0 or manifest.file_size > 32 * 1024 * 1024:
                    raise IOSServiceToolsError("BuildManifest.plist má neplatnou nebo nadměrnou velikost.")
                try:
                    manifest_data = plistlib.loads(archive.read(manifest))
                except (plistlib.InvalidFileException, ValueError, OSError) as exc:
                    raise IOSServiceToolsError(f"BuildManifest.plist není platný plist: {exc}") from exc
                if not isinstance(manifest_data, dict):
                    raise IOSServiceToolsError("BuildManifest.plist nemá očekávaný slovníkový formát.")
        except (zipfile.BadZipFile, OSError) as exc:
            raise IOSServiceToolsError(f"IPSW archiv nelze bezpečně přečíst: {exc}") from exc
        # No --latest, --custom, --no-input, --ignore-errors or alternate signing server.
        # Apple's signing service and the device's activation checks remain in force.
        return self._run("idevicerestore", ["--erase", "--udid", udid, str(path)], timeout=3600)

    def uninstall_app(self, udid: str, bundle_id: str) -> str:
        udid = self.validate_udid(udid)
        value = (bundle_id or "").strip()
        if not self.BUNDLE_ID_RE.fullmatch(value):
            raise IOSServiceToolsError("Neplatný Bundle Identifier.")
        return self._run("ideviceinstaller", ["-u", udid, "-w", "uninstall", value], timeout=180)

    def device_action(self, udid: str, action: str) -> str:
        udid = self.validate_udid(udid)
        if action not in self.DEVICE_ACTIONS:
            raise IOSServiceToolsError("Neplatná akce zařízení.")
        return self._run("idevicediagnostics", ["-u", udid, action], timeout=45)

    def enter_recovery(self, udid: str) -> str:
        udid = self.validate_udid(udid)
        return self._run("ideviceenterrecovery", [udid], timeout=45)

    def screenshot(self, udid: str, destination: str, overwrite: bool = False) -> str:
        udid = self.validate_udid(udid)
        path = Path(destination).expanduser().resolve()
        if path.suffix.casefold() not in {".tiff", ".tif"}:
            path = path.with_suffix(".tiff")
        if not path.parent.is_dir():
            raise IOSServiceToolsError("Cílová složka screenshotu neexistuje.")
        if path.exists() and not overwrite:
            raise IOSServiceToolsError("Cílový soubor už existuje.")
        output = self._run("idevicescreenshot", ["-u", udid, str(path)], timeout=90)
        if not path.is_file() or path.stat().st_size <= 0:
            raise IOSServiceToolsError(
                "Nástroj nedodal TIFF screenshot. Pro idevicescreenshot může být nutný připojený Developer Disk Image."
            )
        return f"{output}\nSoubor: {path}"

    def developer_mode(self, udid: str, action: str) -> str:
        udid = self.validate_udid(udid)
        if action not in self.DEVELOPER_MODE_ACTIONS:
            raise IOSServiceToolsError("Neplatná operace Developer Mode.")
        return self._run("idevicedevmodectl", [action, "-u", udid], timeout=90)

    def developer_image(self, udid: str, action: str, image_path: str | None = None) -> str:
        udid = self.validate_udid(udid)
        if action == "list":
            args = ["-u", udid, "list"]
        elif action == "mount":
            if not image_path:
                raise IOSServiceToolsError("Vyber Developer Disk Image nebo složku obsahující image a BuildManifest.")
            path = Path(image_path).expanduser().resolve()
            if not path.exists() or not (path.is_file() or path.is_dir()):
                raise IOSServiceToolsError("Developer Disk Image nebyla nalezena.")
            args = ["-u", udid, "mount", str(path)]
        elif action == "unmount":
            if not image_path:
                raise IOSServiceToolsError("Zadej cestu připojeného Developer Disk Image.")
            args = ["-u", udid, "unmount", str(Path(image_path).expanduser().resolve())]
        elif action == "devmodestatus":
            args = ["-u", udid, "devmodestatus"]
        else:
            raise IOSServiceToolsError("Neplatná operace Developer Disk Image.")
        return self._run("ideviceimagemounter", args, timeout=180)

    def export_crash_reports(self, udid: str, destination: str, keep_on_device: bool = True,
                             extract: bool = True, filter_name: str | None = None) -> str:
        """Export crash reports to a local folder; keep_on_device preserves the source reports."""
        udid = self.validate_udid(udid)
        target = Path(destination).expanduser().resolve()
        target.mkdir(parents=True, exist_ok=True)
        if not target.is_dir():
            raise IOSServiceToolsError("Cílová cesta pro crash reporty není složka.")
        args = ["-u", udid]
        if extract:
            args.append("-e")
        if keep_on_device:
            args.append("-k")
        if filter_name:
            value = filter_name.strip()
            if len(value) > 160 or "\x00" in value:
                raise IOSServiceToolsError("Filtr crash reportů je příliš dlouhý nebo neplatný.")
            args.extend(["-f", value])
        args.append(str(target))
        return self._run("idevicecrashreport", args, timeout=600)

    def list_processes(self, udid: str) -> str:
        """List processes through the device syslog relay's pidlist command."""
        udid = self.validate_udid(udid)
        return self._run("idevicesyslog", ["-u", udid, "pidlist"], timeout=90)

    def capture_syslog(self, udid: str, destination: str, duration_seconds: int = 30,
                       overwrite: bool = False) -> str:
        """Capture a bounded syslog session into a local file and stop the relay afterward."""
        udid = self.validate_udid(udid)
        if not isinstance(duration_seconds, int) or not 5 <= duration_seconds <= 600:
            raise IOSServiceToolsError("Délka syslog záznamu musí být 5 až 600 sekund.")
        target = Path(destination).expanduser().resolve()
        if target.suffix.casefold() not in {".log", ".txt"}:
            target = target.with_suffix(".log")
        if not target.parent.is_dir():
            raise IOSServiceToolsError("Cílová složka pro syslog neexistuje.")
        if target.exists() and not overwrite:
            raise IOSServiceToolsError("Cílový syslog soubor už existuje.")
        executable = self._tool("idevicesyslog")
        if not executable:
            raise IOSServiceToolsError("Nástroj idevicesyslog nebyl nalezen. Nastav složku iOS Tools v Nastavení.")
        args = [executable, "-u", udid, "--no-colors", "-o", str(target)]
        process = None
        try:
            process = self._popen(
                args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            time.sleep(duration_seconds)
            if process.poll() is None:
                try:
                    if hasattr(signal, "CTRL_BREAK_EVENT"):
                        process.send_signal(signal.CTRL_BREAK_EVENT)
                    else:
                        process.terminate()
                except (OSError, ProcessLookupError):
                    process.terminate()
            try:
                _, stderr = process.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                _, stderr = process.communicate(timeout=5)
        except OSError as exc:
            raise IOSServiceToolsError(f"idevicesyslog nelze spustit: {exc}") from exc
        if not target.is_file() or target.stat().st_size <= 0:
            detail = stderr.decode(errors="replace") if isinstance(stderr, bytes) else (stderr or "")
            raise IOSServiceToolsError(detail.strip() or "Syslog neobsahuje žádné zprávy.")
        return f"Syslog uložen: {target} ({target.stat().st_size} B)."
