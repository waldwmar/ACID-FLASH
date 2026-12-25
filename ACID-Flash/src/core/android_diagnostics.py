"""Bounded, serial-scoped Android log and bugreport diagnostics."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Callable


class AndroidDiagnosticsError(RuntimeError):
    pass


class AndroidDiagnostics:
    LEVELS = {"V": "Verbose", "D": "Debug", "I": "Info", "W": "Warning", "E": "Error", "F": "Fatal"}
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    PACKAGE_RE = re.compile(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+\Z")

    def __init__(self, adb_path: str | None, runner: Callable | None = None) -> None:
        self.adb_path = adb_path
        self._runner = runner or subprocess.run

    def _check_serial(self, serial: str) -> None:
        if not self.SERIAL_RE.fullmatch(serial or ""):
            raise AndroidDiagnosticsError("Neplatné sériové číslo zařízení.")
        if not self.adb_path:
            raise AndroidDiagnosticsError("ADB nebylo nalezeno.")

    def _run(self, args: list[str], timeout: int = 30):
        try:
            return self._runner(
                args, capture_output=True, text=True, errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise AndroidDiagnosticsError(f"ADB překročilo časový limit ({timeout} s).") from exc
        except OSError as exc:
            raise AndroidDiagnosticsError(f"ADB nelze spustit: {exc}") from exc

    def read_logcat(self, serial: str, lines: int = 2000, minimum_priority: str = "V",
                    tag_filter: str = "", text_filter: str = "") -> str:
        """Read a bounded logcat snapshot; no persistent device changes are made."""
        self._check_serial(serial)
        if isinstance(lines, bool) or not isinstance(lines, int) or not 1 <= lines <= 10000:
            raise AndroidDiagnosticsError("Počet řádků musí být v rozsahu 1 až 10000.")
        priority = (minimum_priority or "V").upper()
        if priority not in self.LEVELS:
            raise AndroidDiagnosticsError("Neplatná úroveň logcat.")
        if len(tag_filter) > 128 or len(text_filter) > 512:
            raise AndroidDiagnosticsError("Filtr je příliš dlouhý.")
        result = self._run([
            self.adb_path, "-s", serial, "logcat", "-d", "-t", str(lines), "-v", "threadtime",
            f"*:{priority}",
        ], timeout=45)
        output = "\n".join(part for part in (result.stdout or "", result.stderr or "") if part).strip()
        if result.returncode != 0:
            raise AndroidDiagnosticsError(output or f"logcat skončil s kódem {result.returncode}.")
        rows = output.splitlines()
        if tag_filter:
            needle = tag_filter.casefold()
            rows = [row for row in rows if needle in row.casefold()]
        if text_filter:
            needle = text_filter.casefold()
            rows = [row for row in rows if needle in row.casefold()]
        return "\n".join(rows) if rows else "Žádné řádky neodpovídají zadaným filtrům."

    def collect_bugreport(self, serial: str, destination: str | Path) -> Path:
        """Create a user-requested Android bugreport ZIP at a new local path."""
        self._check_serial(serial)
        path = Path(destination).expanduser().resolve()
        if path.suffix.casefold() != ".zip":
            raise AndroidDiagnosticsError("Bugreport musí mít příponu .zip.")
        if path.exists():
            raise AndroidDiagnosticsError("Cílový soubor už existuje; nebude přepsán.")
        if not path.parent.is_dir():
            raise AndroidDiagnosticsError("Cílová složka neexistuje.")
        result = self._run([self.adb_path, "-s", serial, "bugreport", str(path)], timeout=240)
        if result.returncode != 0 or not path.is_file() or path.stat().st_size == 0:
            details = "\n".join(part for part in (result.stdout or "", result.stderr or "") if part).strip()
            raise AndroidDiagnosticsError(details or "Android bugreport se nepodařilo vytvořit.")
        return path

    def capture_screenshot(self, serial: str, destination: str | Path) -> Path:
        """Capture the current device screen as a PNG without modifying the device."""
        self._check_serial(serial)
        path = Path(destination).expanduser().resolve()
        if path.suffix.casefold() != ".png":
            raise AndroidDiagnosticsError("Snímek obrazovky musí mít příponu .png.")
        if path.exists():
            raise AndroidDiagnosticsError("Cílový soubor už existuje; nebude přepsán.")
        if not path.parent.is_dir():
            raise AndroidDiagnosticsError("Cílová složka neexistuje.")
        try:
            result = self._runner(
                [self.adb_path, "-s", serial, "exec-out", "screencap", "-p"],
                capture_output=True, timeout=30,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise AndroidDiagnosticsError("Pořízení snímku překročilo časový limit (30 s).") from exc
        except OSError as exc:
            raise AndroidDiagnosticsError(f"ADB nelze spustit: {exc}") from exc
        data = result.stdout or b""
        if result.returncode != 0 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
            detail = result.stderr.decode("utf-8", errors="replace") if isinstance(result.stderr, bytes) else (result.stderr or "")
            raise AndroidDiagnosticsError(detail.strip() or "Zařízení nevrátilo platný PNG snímek.")
        path.write_bytes(data)
        return path

    def inspect_package_permissions(self, serial: str, package: str) -> str:
        """Read package metadata and requested/granted permission lines for one package."""
        self._check_serial(serial)
        if not self.PACKAGE_RE.fullmatch(package or ""):
            raise AndroidDiagnosticsError("Neplatný identifikátor balíčku.")
        result = self._run([self.adb_path, "-s", serial, "shell", "dumpsys", "package", package], timeout=30)
        output = "\n".join(part for part in (result.stdout or "", result.stderr or "") if part).strip()
        if result.returncode != 0 or not output:
            raise AndroidDiagnosticsError(output or "Informace o balíčku nejsou dostupné.")
        selected = []
        capture = False
        for line in output.splitlines():
            lower = line.strip().lower()
            if any(marker in lower for marker in ("requested permissions:", "install permissions:", "runtime permissions:")):
                capture = True
            elif capture and line and not line[0].isspace() and ":" in line:
                capture = False
            if capture:
                selected.append(line.rstrip())
        return "\n".join(selected) if selected else "Balíček nalezen; výpis neobsahuje rozpoznatelné sekce oprávnění."
    def inspect_device_security(self, serial: str) -> str:
        """Read boot-integrity properties and device-owner/admin status without changing policy."""
        self._check_serial(serial)
        props_result = self._run([self.adb_path, "-s", serial, "shell", "getprop"], timeout=25)
        props_output = "\n".join(part for part in (props_result.stdout or "", props_result.stderr or "") if part).strip()
        if props_result.returncode != 0 or not props_output:
            raise AndroidDiagnosticsError(props_output or "Systémové vlastnosti nejsou dostupné.")
        props: dict[str, str] = {}
        for line in props_output.splitlines():
            line = line.strip()
            if line.startswith("[") and "]: [" in line:
                key, value = line[1:].split("]: [", 1)
                props[key] = value.rstrip("]")
        properties = (
            ("Model", "ro.product.model"),
            ("Android", "ro.build.version.release"),
            ("Bezpečnostní záplata", "ro.build.version.security_patch"),
            ("Verified Boot state", "ro.boot.verifiedbootstate"),
            ("Bootloader locked (ro.boot.flash.locked)", "ro.boot.flash.locked"),
            ("VBMeta device state", "ro.boot.vbmeta.device_state"),
            ("Verified Boot verity mode", "ro.boot.veritymode"),
            ("OEM unlock supported", "ro.oem_unlock_supported"),
            ("OEM unlock allowed (system property)", "sys.oem_unlock_allowed"),
        )
        lines = ["ANDROID BOOT / SECURITY PROPERTIES"]
        lines.extend(f"{label}: {props.get(key) or 'Nezjištěno'}" for label, key in properties)
        if props.get("ro.boot.verifiedbootstate", "").casefold() == "green":
            lines.append("Interpretace Verified Boot: systém hlásí green; samo o sobě to není úplný audit integrity zařízení.")
        elif props.get("ro.boot.verifiedbootstate"):
            lines.append("Interpretace Verified Boot: systém nehlásí hodnotu green; ověř stav podle dokumentace výrobce.")
        else:
            lines.append("Interpretace Verified Boot: vlastnost není dostupná.")

        policy_result = self._run([self.adb_path, "-s", serial, "shell", "dumpsys", "device_policy"], timeout=35)
        policy_output = "\n".join(part for part in (policy_result.stdout or "", policy_result.stderr or "") if part).strip()
        lines.extend(["", "DEVICE OWNER / PROFILE OWNER / ACTIVE ADMIN"] )
        if policy_result.returncode != 0:
            lines.append(policy_output or "Device Policy Manager není na tomto systému dostupný.")
        else:
            markers = ("device owner", "profile owner", "active admin", "admin component",
                       "owner component", "deviceowner", "profileowner", "lock task mode", "locktask")
            selected = [line.rstrip() for line in policy_output.splitlines()
                        if any(marker in line.casefold().replace("_", " ") for marker in markers)]
            lines.extend(selected[:160] if selected else ["Ve výpisu nebyly rozpoznány řádky Device Owner / Profile Owner / Active Admin."])
        lines.extend(["", "Poznámka: tento report pouze čte stav. Neodstraňuje správce zařízení, neobchází FRP ani jiné zámky a nemění bootloader."])
        return "\n".join(lines)[:30000]

    def inspect_package_appops(self, serial: str, package: str) -> str:
        """Read Android AppOps state for one validated package; does not change modes."""
        self._check_serial(serial)
        if not self.PACKAGE_RE.fullmatch(package or ""):
            raise AndroidDiagnosticsError("Neplatný identifikátor balíčku.")
        result = self._run(
            [self.adb_path, "-s", serial, "shell", "cmd", "appops", "get", package],
            timeout=30,
        )
        output = "\n".join(part for part in (result.stdout or "", result.stderr or "") if part).strip()
        if result.returncode != 0:
            raise AndroidDiagnosticsError(output or "Android AppOps výpis není dostupný na tomto zařízení.")
        if not output:
            return "Android nevrátil žádné AppOps záznamy. Může jít o verzi systému, kde příkaz není podporován."
        lines = output.splitlines()
        if len(lines) > 800:
            lines = lines[:800] + [f"… výpis zkrácen; původně {len(output.splitlines())} řádků."]
        return "\n".join(lines)[:30000]

    def capture_screen_record(self, serial: str, destination: str | Path, duration_seconds: int = 30) -> Path:
        """Record a bounded screen video, pull it locally, then remove the temporary device file."""
        import uuid

        self._check_serial(serial)
        if isinstance(duration_seconds, bool) or not isinstance(duration_seconds, int) or not 5 <= duration_seconds <= 120:
            raise AndroidDiagnosticsError("Délka záznamu musí být v rozsahu 5 až 120 sekund.")
        path = Path(destination).expanduser().resolve()
        if path.suffix.casefold() != ".mp4":
            raise AndroidDiagnosticsError("Záznam obrazovky musí mít příponu .mp4.")
        if path.exists():
            raise AndroidDiagnosticsError("Cílový soubor už existuje; nebude přepsán.")
        if not path.parent.is_dir():
            raise AndroidDiagnosticsError("Cílová složka neexistuje.")
        remote = f"/sdcard/acid-flash-capture-{uuid.uuid4().hex}.mp4"
        try:
            record = self._run([self.adb_path, "-s", serial, "shell", "screenrecord",
                                "--time-limit", str(duration_seconds), remote], timeout=duration_seconds + 35)
            if record.returncode != 0:
                detail = "\n".join(part for part in (record.stdout or "", record.stderr or "") if part).strip()
                raise AndroidDiagnosticsError(detail or "Android screenrecord selhal.")
            pulled = self._run([self.adb_path, "-s", serial, "pull", remote, str(path)], timeout=90)
            if pulled.returncode != 0 or not path.is_file() or path.stat().st_size < 12:
                detail = "\n".join(part for part in (pulled.stdout or "", pulled.stderr or "") if part).strip()
                path.unlink(missing_ok=True)
                raise AndroidDiagnosticsError(detail or "Záznam nebyl úspěšně stažen.")
            with path.open("rb") as stream:
                header = stream.read(12)
            if header[4:8] != b"ftyp":
                path.unlink(missing_ok=True)
                raise AndroidDiagnosticsError("Stažený soubor nemá rozpoznatelnou MP4 hlavičku.")
            return path
        finally:
            # This path is generated by ACID FLASH and never contains user-provided text.
            try:
                self._run([self.adb_path, "-s", serial, "shell", "rm", "-f", remote], timeout=12)
            except AndroidDiagnosticsError:
                pass

