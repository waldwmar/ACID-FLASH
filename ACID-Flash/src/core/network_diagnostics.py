"""Read-only Android network diagnostics using bounded, fixed ADB commands."""
from __future__ import annotations

import ipaddress
import re
import subprocess
from typing import Callable


class NetworkDiagnosticsError(RuntimeError):
    pass


class AndroidNetworkDiagnostics:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    HOST_LABEL_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\Z")
    CHECKS = (
        ("IP adresy a rozhraní", ["shell", "ip", "-f", "inet", "addr", "show"]),
        ("Výchozí trasy", ["shell", "ip", "route", "show"]),
        ("Wi-Fi", ["shell", "dumpsys", "wifi"]),
        ("Android Connectivity", ["shell", "dumpsys", "connectivity"]),
    )

    def __init__(self, adb_path: str | None, runner: Callable | None = None) -> None:
        self.adb_path = adb_path
        self._runner = runner or subprocess.run

    @classmethod
    def validate_host(cls, host: str) -> str:
        value = (host or "").strip().rstrip(".")
        if not value or len(value) > 253 or any(ch.isspace() for ch in value):
            raise NetworkDiagnosticsError("Zadej platnou IP adresu nebo název hostitele.")
        try:
            return str(ipaddress.ip_address(value))
        except ValueError:
            pass
        if not all(cls.HOST_LABEL_RE.fullmatch(label) for label in value.split(".")):
            raise NetworkDiagnosticsError("Název hostitele obsahuje nepovolené znaky.")
        return value

    def _run(self, serial: str, suffix: list[str], timeout: int = 20) -> str:
        if not self.adb_path:
            raise NetworkDiagnosticsError("ADB nebylo nalezeno.")
        if not self.SERIAL_RE.fullmatch(serial or ""):
            raise NetworkDiagnosticsError("Neplatné sériové číslo zařízení.")
        try:
            result = self._runner(
                [self.adb_path, "-s", serial, *suffix], capture_output=True,
                text=True, errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired:
            return f"Kontrola překročila časový limit ({timeout} s)."
        except OSError as exc:
            raise NetworkDiagnosticsError(f"ADB nelze spustit: {exc}") from exc
        output = "\n".join(part for part in (result.stdout or "", result.stderr or "") if part).strip()
        if result.returncode != 0:
            return output or f"Kontrola není dostupná (kód {result.returncode})."
        return output[:16000] or "Zařízení nevrátilo žádná data."

    def collect(self, serial: str, probe_host: str = "connectivitycheck.gstatic.com") -> dict[str, str]:
        """Collect network state and bounded ICMP probes; does not change network settings."""
        host = self.validate_host(probe_host)
        result: dict[str, str] = {}
        for label, suffix in self.CHECKS:
            result[label] = self._run(serial, suffix, timeout=30)

        dns_values: list[str] = []
        for index in range(1, 5):
            dns_values.append(self._run(serial, ["shell", "getprop", f"net.dns{index}"], timeout=8))
        result["DNS resolvery"] = "\n".join(
            f"net.dns{index}: {value}" for index, value in enumerate(dns_values, 1)
            if value and value != "Zařízení nevrátilo žádná data."
        ) or "Android nevrátil hodnoty net.dns1 až net.dns4."
        result["Ping – IP (1.1.1.1)"] = self._run(
            serial, ["shell", "ping", "-c", "3", "-W", "2", "1.1.1.1"], timeout=12
        )
        result[f"Ping – DNS ({host})"] = self._run(
            serial, ["shell", "ping", "-c", "3", "-W", "2", host], timeout=12
        )
        result["Interpretace"] = (
            "Ping je orientační test ICMP. Některé sítě ICMP blokují; neúspěšný ping sám o sobě "
            "neprokazuje výpadek internetu. Porovnej ping na IP a název hostitele a zkontroluj DNS, trasu a stav Connectivity."
        )
        return result
