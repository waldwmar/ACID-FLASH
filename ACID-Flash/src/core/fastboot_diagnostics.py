"""Read-only Fastboot bootloader diagnostics with custom getvar support."""
from __future__ import annotations

import re
import subprocess
from typing import Callable


class FastbootDiagnosticsError(RuntimeError):
    """Raised when Fastboot diagnostics cannot be started safely."""


class FastbootDiagnostics:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    GETVAR_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_:.-]{0,127}\Z")
    # Common variables are queried automatically; the operator can also query
    # any syntactically valid read-only Fastboot getvar or the special `all`.
    VARIABLES = (
        ("Produkt", "product"),
        ("Varianta zařízení", "variant"),
        ("Hardwarová revize", "hw-revision"),
        ("Aktivní slot", "current-slot"),
        ("Počet slotů", "slot-count"),
        ("Bootloader unlocked", "unlocked"),
        ("Secure bootloader", "secure"),
        ("FastbootD userspace", "is-userspace"),
        ("Verze bootloaderu", "version-bootloader"),
        ("Verze basebandu", "version-baseband"),
        ("Max. velikost downloadu", "max-download-size"),
        ("Stav baterie", "battery-soc"),
    )
    PARTITIONS = (
        ("Velikost boot_a", "partition-size:boot_a"),
        ("Velikost boot_b", "partition-size:boot_b"),
        ("Velikost vendor_boot_a", "partition-size:vendor_boot_a"),
        ("Velikost super", "partition-size:super"),
    )

    def __init__(self, fastboot_path: str | None, runner: Callable | None = None) -> None:
        self.fastboot_path = fastboot_path
        self._runner = runner or subprocess.run

    @classmethod
    def _validate_serial(cls, serial: str) -> None:
        if not cls.SERIAL_RE.fullmatch(serial or ""):
            raise FastbootDiagnosticsError("Neplatné sériové číslo Fastboot zařízení.")

    @staticmethod
    def _parse_value(variable: str, output: str) -> str | None:
        prefix = variable.casefold() + ":"
        for raw_line in output.splitlines():
            line = re.sub(r"^\s*\(bootloader\)\s*", "", raw_line.strip(), flags=re.IGNORECASE)
            if line.casefold().startswith(prefix):
                value = line[len(prefix):].strip()
                return value or "Prázdná odpověď"
        return None

    def _query(self, serial: str, variable: str) -> str:
        try:
            proc = self._runner(
                [self.fastboot_path, "-s", serial, "getvar", variable],
                capture_output=True, text=True, errors="replace", timeout=6,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired:
            return "Časový limit (6 s)"
        except OSError as exc:
            raise FastbootDiagnosticsError(f"Fastboot nelze spustit: {exc}") from exc
        output = "\n".join(part for part in (proc.stdout or "", proc.stderr or "") if part).strip()
        value = self._parse_value(variable, output)
        if value is not None:
            return value[:500]
        if proc.returncode not in (0, None):
            return "Nepodporováno / bootloader nevrátil hodnotu"
        return "Nezjištěno"


    def custom_getvar(self, serial: str, variable: str, timeout: int = 20) -> str:
        """Run an operator-selected read-only getvar query, including `all`."""
        if not self.fastboot_path:
            raise FastbootDiagnosticsError("Fastboot nebyl nalezen. Nastav cestu v Nastavení.")
        self._validate_serial(serial)
        key = str(variable or "").strip()
        if key.casefold() != "all" and not self.GETVAR_RE.fullmatch(key):
            raise FastbootDiagnosticsError(
                "Název getvar musí mít 1–128 písmen, číslic, podtržítek, dvojteček, teček nebo pomlček."
            )
        try:
            proc = self._runner(
                [self.fastboot_path, "-s", serial, "getvar", key],
                capture_output=True, text=True, errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise FastbootDiagnosticsError(f"Fastboot getvar {key} překročil časový limit ({timeout} s).") from exc
        except OSError as exc:
            raise FastbootDiagnosticsError(f"Fastboot nelze spustit: {exc}") from exc
        output = "\n".join(part.rstrip() for part in (proc.stdout or "", proc.stderr or "") if part.strip())
        status = "OK" if proc.returncode == 0 else f"Exit code: {proc.returncode}"
        return f"Zařízení: {serial}\nPříkaz: fastboot -s {serial} getvar {key}\nStav: {status}\n\n{output or 'Bootloader nevrátil textový výstup.'}"

    def collect(self, serial: str) -> dict[str, str]:
        if not self.fastboot_path:
            raise FastbootDiagnosticsError("Fastboot nebyl nalezen. Nastav cestu v Nastavení.")
        self._validate_serial(serial)
        report: dict[str, str] = {"Sériové číslo": serial, "Režim reportu": "Read-only Fastboot"}
        values: dict[str, str] = {}
        for label, variable in self.VARIABLES:
            values[variable] = self._query(serial, variable)
            report[label] = values[variable]
        # Partition sizes are diagnostic hints only. These queries never write to partitions.
        for label, variable in self.PARTITIONS:
            report[label] = self._query(serial, variable)
        unlocked = values.get("unlocked", "").casefold()
        if unlocked in {"yes", "true", "1"}:
            report["Interpretace bootloaderu"] = "Bootloader hlásí odemčený stav. Neznamená to automaticky kompatibilitu firmware."
        elif unlocked in {"no", "false", "0"}:
            report["Interpretace bootloaderu"] = "Bootloader hlásí zamčený stav. Zápis oddílů může být blokován."
        else:
            report["Interpretace bootloaderu"] = "Stav zamčení nebylo možné potvrdit."
        userspace = values.get("is-userspace", "").casefold()
        report["Interpretace režimu"] = (
            "Zařízení hlásí FastbootD (userspace fastboot)." if userspace in {"yes", "true", "1"}
            else "Zařízení hlásí klasický bootloader Fastboot." if userspace in {"no", "false", "0"}
            else "Typ Fastboot režimu nebyl potvrzen."
        )
        report["Poznámka"] = (
            "Tento report používá standardní sadu fastboot getvar. Vlastní getvar / getvar all lze spustit samostatně. "
            "Neprovádí flash, erase, format, unlock, lock ani změnu slotu. "
            "Nepodporovaná proměnná není automaticky chyba zařízení; záleží na výrobci a verzi bootloaderu."
        )
        return report
