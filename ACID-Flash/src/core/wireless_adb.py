"""Android 11+ Wireless debugging pairing and connection helpers."""
from __future__ import annotations

import ipaddress
import re
import subprocess
from typing import Callable


class WirelessADBError(RuntimeError):
    pass


class WirelessADBManager:
    """Runs only the fixed ADB wireless pair/connect/disconnect commands."""

    SERIAL_HOST_RE = re.compile(r"[A-Za-z0-9.-]{1,253}\Z")
    PAIR_CODE_RE = re.compile(r"\d{6}\Z")

    def __init__(self, adb_path: str | None, runner: Callable | None = None) -> None:
        self.adb_path = adb_path
        self._runner = runner or subprocess.run

    def _require_adb(self) -> None:
        if not self.adb_path:
            raise WirelessADBError("ADB nebylo nalezeno.")

    @classmethod
    def normalize_host(cls, host: str) -> str:
        value = (host or "").strip()
        if not value or any(char.isspace() for char in value) or any(c in value for c in "/\\@?#"):
            raise WirelessADBError("Zadej platnou IP adresu nebo název hostitele.")
        if value.startswith("[") and value.endswith("]"):
            inner = value[1:-1]
            try:
                ipaddress.IPv6Address(inner)
            except ValueError as exc:
                raise WirelessADBError("IPv6 adresa není platná.") from exc
            return f"[{inner}]"
        try:
            address = ipaddress.ip_address(value)
            if address.version == 6:
                raise WirelessADBError("IPv6 adresu zadej v hranatých závorkách, například [fe80::1].")
            return str(address)
        except ValueError:
            pass
        labels = value.rstrip(".").split(".")
        valid_labels = all(
            label and len(label) <= 63 and re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?", label)
            for label in labels
        )
        if (not cls.SERIAL_HOST_RE.fullmatch(value) or value.startswith((".", "-"))
                or value.endswith((".", "-")) or ".." in value or not valid_labels):
            raise WirelessADBError("Název hostitele obsahuje nepovolené znaky.")
        return value.lower()

    @staticmethod
    def validate_port(port: int | str) -> int:
        try:
            parsed = int(port)
        except (TypeError, ValueError) as exc:
            raise WirelessADBError("Port musí být číslo od 1 do 65535.") from exc
        if isinstance(port, bool) or not 1 <= parsed <= 65535:
            raise WirelessADBError("Port musí být číslo od 1 do 65535.")
        return parsed

    @classmethod
    def endpoint(cls, host: str, port: int | str) -> str:
        normalized = cls.normalize_host(host)
        parsed_port = cls.validate_port(port)
        return f"{normalized}:{parsed_port}"

    def _run(self, args: list[str], timeout: int = 25) -> str:
        self._require_adb()
        try:
            result = self._runner(
                [self.adb_path, *args], capture_output=True, text=True, errors="replace",
                timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise WirelessADBError(f"ADB překročilo časový limit ({timeout} s).") from exc
        except OSError as exc:
            raise WirelessADBError(f"ADB nelze spustit: {exc}") from exc
        output = "\n".join(part for part in (result.stdout or "", result.stderr or "") if part).strip()
        if result.returncode != 0:
            raise WirelessADBError(output or f"ADB skončilo s kódem {result.returncode}.")
        return output or "Příkaz ADB byl dokončen bez textového výstupu."

    def pair(self, host: str, port: int | str, pairing_code: str) -> str:
        endpoint = self.endpoint(host, port)
        code = (pairing_code or "").strip()
        if not self.PAIR_CODE_RE.fullmatch(code):
            raise WirelessADBError("Párovací kód musí obsahovat přesně 6 číslic.")
        # The code is passed only to adb for this invocation; never persisted or logged.
        try:
            output = self._run(["pair", endpoint, code], timeout=35)
        except WirelessADBError as exc:
            raise WirelessADBError(str(exc).replace(code, "[SKRYTÝ KÓD]")) from exc
        return output.replace(code, "[SKRYTÝ KÓD]")

    def connect(self, host: str, port: int | str) -> str:
        endpoint = self.endpoint(host, port)
        return self._run(["connect", endpoint], timeout=25)

    def disconnect(self, host: str, port: int | str) -> str:
        endpoint = self.endpoint(host, port)
        return self._run(["disconnect", endpoint], timeout=15)
