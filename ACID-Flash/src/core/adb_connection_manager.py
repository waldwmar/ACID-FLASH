"""ADB server, mDNS discovery and device-scoped port mapping helpers."""
from __future__ import annotations

import ipaddress
import os
import re
import subprocess
from dataclasses import dataclass
from typing import Callable


class ADBConnectionError(RuntimeError):
    """Raised when an ADB connection-management command cannot be completed."""


@dataclass(frozen=True)
class ADBServerStatus:
    version: str | None
    mdns_enabled: bool | None
    mdns_backend: str | None
    raw_output: str


@dataclass(frozen=True)
class MDNSService:
    instance: str
    service_type: str
    endpoint: str


@dataclass(frozen=True)
class ADBConnectionHealth:
    version: str | None
    mdns_enabled: bool | None
    mdns_backend: str | None
    discovered_services: int
    tls_connect_services: int
    tls_pairing_services: int
    mdns_check_output: str
    diagnostics: tuple[str, ...]

    def render_text(self) -> str:
        lines = [
            "ACID FLASH | ADB / mDNS HEALTH",
            "=" * 68,
            f"ADB verze: {self.version or 'nezjištěna'}",
            f"mDNS zapnuto: {'ano' if self.mdns_enabled is True else 'ne' if self.mdns_enabled is False else 'stav nerozpoznán'}",
            f"mDNS backend: {self.mdns_backend or 'nezjištěn'}",
            f"Nalezené ADB služby: {self.discovered_services}",
            f"TLS connect služby: {self.tls_connect_services}",
            f"TLS pairing služby: {self.tls_pairing_services}",
            "", "DIAGNOSTIKA:",
        ]
        lines.extend(f"• {item}" for item in self.diagnostics)
        if self.mdns_check_output:
            lines.extend(["", "PŮVODNÍ mDNS CHECK:", self.mdns_check_output])
        lines.extend([
            "",
            "Tato kontrola nic nepáruje ani nepřipojuje. Připojení nebo opětovné navázání offline zařízení spouští operátor samostatně.",
            "mDNS výsledky mohou obsahovat lokální síťové adresy.",
        ])
        return "\n".join(lines)


@dataclass(frozen=True)
class ADBPortMapping:
    serial: str
    direction: str
    local: str
    remote: str


class ADBConnectionManager:
    """Runs a fixed allow-list of ADB server and TCP mapping commands.

    All arguments are passed as an argv list (never through a shell). Port and
    serial validation is performed before the process is created.
    """

    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    STATUS_RE = re.compile(r"^\s*([a-zA-Z_]+)\s*:\s*(.*?)\s*$")
    TCP_ENDPOINT_RE = re.compile(r"tcp:(\d{1,5})\Z")
    VERSION_RE = re.compile(r"(?im)^\s*(?:version\s*[: ]\s*)(\d+)\.(\d+)\.(\d+)")
    QR_PAIR_MIN_VERSION = (37, 0, 3)

    def __init__(
        self,
        adb_path: str | None,
        runner: Callable | None = None,
        popen_factory: Callable | None = None,
        platform_name: str | None = None,
    ) -> None:
        self.adb_path = str(adb_path) if adb_path else None
        self._runner = runner or subprocess.run
        self._popen = popen_factory or subprocess.Popen
        self._platform_name = platform_name or os.name

    def _require_adb(self) -> str:
        if not self.adb_path:
            raise ADBConnectionError("ADB nebylo nalezeno. Nastav cestu k Android Platform-Tools.")
        return self.adb_path

    @classmethod
    def validate_serial(cls, serial: str) -> str:
        value = (serial or "").strip()
        if not cls.SERIAL_RE.fullmatch(value):
            raise ADBConnectionError("Identifikátor zařízení obsahuje nepovolené znaky.")
        return value

    @staticmethod
    def validate_port(port: int | str) -> int:
        if isinstance(port, bool):
            raise ADBConnectionError("Port musí být celé číslo od 1 do 65535.")
        try:
            text = str(port).strip()
            if not re.fullmatch(r"\d{1,5}", text):
                raise ValueError
            value = int(text)
        except (TypeError, ValueError) as exc:
            raise ADBConnectionError("Port musí být celé číslo od 1 do 65535.") from exc
        if not 1 <= value <= 65535:
            raise ADBConnectionError("Port musí být celé číslo od 1 do 65535.")
        return value

    def _run(self, args: list[str], timeout: int = 20) -> str:
        adb = self._require_adb()
        try:
            result = self._runner(
                [adb, *args],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise ADBConnectionError(f"Příkaz ADB překročil časový limit ({timeout} s).") from exc
        except OSError as exc:
            raise ADBConnectionError(f"ADB nelze spustit: {exc}") from exc

        stdout = result.stdout or ""
        stderr = result.stderr or ""
        output = "\n".join(part for part in (stdout, stderr) if part).strip()
        if result.returncode != 0:
            raise ADBConnectionError(output or f"ADB skončilo s kódem {result.returncode}.")
        return output or "Příkaz ADB byl dokončen bez textového výstupu."


    @classmethod
    def parse_version(cls, output: str) -> tuple[int, int, int] | None:
        match = cls.VERSION_RE.search(output or "")
        if not match:
            return None
        return tuple(int(part) for part in match.groups())

    def supports_qr_pairing(self) -> bool:
        """Return whether the installed ADB supports `adb pair --qr` (37.0.3+)."""
        output = self._run(["version"], timeout=10)
        version = self.parse_version(output)
        return bool(version and version >= self.QR_PAIR_MIN_VERSION)

    def start_qr_pairing(self):
        """Launch ADB's interactive QR pairing workflow in a dedicated Windows console.

        The QR contains pairing material and is displayed only in the local console;
        ACID FLASH never reads, logs or stores it.
        """
        if not self.supports_qr_pairing():
            raise ADBConnectionError("QR párování vyžaduje Android Platform-Tools 37.0.3 nebo novější.")
        if self._platform_name != "nt":
            raise ADBConnectionError("Interaktivní QR konzole je v této verzi podporována pouze ve Windows.")
        adb = self._require_adb()
        try:
            return self._popen(
                [adb, "pair", "--qr"],
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0x00000010),
            )
        except OSError as exc:
            raise ADBConnectionError(f"QR párovací konzoli ADB nelze spustit: {exc}") from exc

    def server_status(self) -> ADBServerStatus:
        output = self._run(["server-status"], timeout=10)
        values: dict[str, str] = {}
        for line in output.splitlines():
            match = self.STATUS_RE.match(line)
            if match:
                values[match.group(1).lower()] = match.group(2).strip().strip('"')
        mdns_value = values.get("mdns_enabled")
        mdns_enabled = None
        if mdns_value is not None:
            normalized = mdns_value.lower()
            if normalized in {"true", "1", "yes", "on"}:
                mdns_enabled = True
            elif normalized in {"false", "0", "no", "off"}:
                mdns_enabled = False
        return ADBServerStatus(
            version=values.get("version"),
            mdns_enabled=mdns_enabled,
            mdns_backend=values.get("mdns_backend"),
            raw_output=output,
        )

    def start_server(self) -> str:
        return self._run(["start-server"], timeout=20)

    def kill_server(self) -> str:
        return self._run(["kill-server"], timeout=15)

    def restart_server(self) -> str:
        stopped = self.kill_server()
        started = self.start_server()
        return f"Zastavení serveru:\n{stopped}\n\nSpuštění serveru:\n{started}"

    def reconnect_offline(self) -> str:
        return self._run(["reconnect", "offline"], timeout=25)

    def mdns_check(self) -> str:
        return self._run(["mdns", "check"], timeout=10)

    def mdns_services(self) -> list[MDNSService]:
        output = self._run(["mdns", "services"], timeout=15)
        services: list[MDNSService] = []
        seen: set[tuple[str, str, str]] = set()
        for line in output.splitlines():
            parts = line.split()
            if len(parts) < 3:
                continue
            instance, service_type, endpoint = parts[0], parts[1], parts[-1]
            if not service_type.startswith("_") or "_tcp" not in service_type:
                continue
            if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", instance):
                continue
            # ADB's mDNS output exposes host:port endpoints. Do not treat
            # malformed or incomplete rows as connectable targets.
            if not re.fullmatch(r"(?:\[[0-9A-Fa-f:]+\]|[A-Za-z0-9.-]+):\d{1,5}", endpoint):
                continue
            host, _, port_text = endpoint.rpartition(":")
            try:
                self.validate_port(port_text)
            except ADBConnectionError:
                continue
            key = (instance, service_type, endpoint)
            if key not in seen:
                seen.add(key)
                services.append(MDNSService(*key))
        return services

    @classmethod
    def _validate_mdns_endpoint(cls, endpoint: str) -> str:
        value = (endpoint or "").strip()
        if value.startswith("["):
            closing = value.find("]")
            if closing < 0 or value[closing + 1:closing + 2] != ":":
                raise ADBConnectionError("mDNS endpoint není platná adresa hostitele a portu.")
            host = value[1:closing]
            port_text = value[closing + 2:]
            try:
                ipaddress.IPv6Address(host)
            except ValueError as exc:
                raise ADBConnectionError("mDNS endpoint obsahuje neplatnou IPv6 adresu.") from exc
            normalized_host = f"[{host}]"
        else:
            host, separator, port_text = value.rpartition(":")
            if not separator or not host:
                raise ADBConnectionError("mDNS endpoint není platná adresa hostitele a portu.")
            try:
                normalized_host = str(ipaddress.ip_address(host))
            except ValueError:
                if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?", host):
                    raise ADBConnectionError("mDNS endpoint obsahuje neplatný název hostitele.")
                if ".." in host or host.startswith(".") or host.endswith("."):
                    raise ADBConnectionError("mDNS endpoint obsahuje neplatný název hostitele.")
                normalized_host = host
        return f"{normalized_host}:{cls.validate_port(port_text)}"

    def connect_mdns_service(self, service: MDNSService) -> str:
        if not isinstance(service, MDNSService) or service.service_type != "_adb-tls-connect._tcp":
            raise ADBConnectionError("Vybraná mDNS služba není bezpečná ADB TLS connect služba.")
        endpoint = self._validate_mdns_endpoint(service.endpoint)
        return self._run(["connect", endpoint], timeout=25)

    def health_check(self) -> ADBConnectionHealth:
        """Collect a read-only ADB server and mDNS health summary.

        This method deliberately performs no automatic restart, connect, pair
        or reconnect action; the existing UI keeps each such action explicit.
        """
        status = self.server_status()
        check_output = ""
        diagnostics: list[str] = []
        try:
            check_output = self.mdns_check()
            if not check_output or check_output == "Příkaz ADB byl dokončen bez textového výstupu.":
                diagnostics.append("mDNS check skončil bez textového potvrzení; stav zůstává nejistý.")
            else:
                diagnostics.append("Příkaz mDNS check proběhl.")
        except ADBConnectionError as exc:
            diagnostics.append(f"mDNS check se nezdařil: {exc}")
        try:
            services = self.mdns_services()
        except ADBConnectionError as exc:
            services = []
            diagnostics.append(f"Seznam mDNS služeb nelze načíst: {exc}")
        connect_count = sum(item.service_type == "_adb-tls-connect._tcp" for item in services)
        pairing_count = sum(item.service_type == "_adb-tls-pairing._tcp" for item in services)
        if status.mdns_enabled is False:
            diagnostics.append("ADB server hlásí vypnuté mDNS. Wireless Debugging discovery proto nemusí fungovat.")
        elif status.mdns_enabled is None:
            diagnostics.append("ADB server neposkytl jednoznačný údaj mdns_enabled.")
        else:
            diagnostics.append("ADB server hlásí mDNS jako zapnuté.")
        if connect_count:
            diagnostics.append(f"Nalezeno {connect_count} TLS connect služeb vhodných k ručnímu připojení.")
        elif pairing_count:
            diagnostics.append("Jsou vidět pairing služby, ale žádná TLS connect služba. Párování a připojení jsou dva oddělené kroky.")
        else:
            diagnostics.append("Není vidět ADB TLS connect služba. Ověř Wireless Debugging a přítomnost zařízení ve stejné síti.")
        return ADBConnectionHealth(
            version=status.version, mdns_enabled=status.mdns_enabled, mdns_backend=status.mdns_backend,
            discovered_services=len(services), tls_connect_services=connect_count,
            tls_pairing_services=pairing_count, mdns_check_output=check_output,
            diagnostics=tuple(diagnostics),
        )

    @classmethod
    def _tcp(cls, port: int | str) -> str:
        return f"tcp:{cls.validate_port(port)}"

    def list_forwards(self, serial: str) -> list[ADBPortMapping]:
        device = self.validate_serial(serial)
        output = self._run(["forward", "--list"], timeout=15)
        mappings: list[ADBPortMapping] = []
        for line in output.splitlines():
            parts = line.split()
            if len(parts) >= 3 and parts[0] == device:
                mappings.append(ADBPortMapping(device, "forward", parts[1], parts[2]))
        return mappings

    def list_reverses(self, serial: str) -> list[ADBPortMapping]:
        device = self.validate_serial(serial)
        output = self._run(["-s", device, "reverse", "--list"], timeout=15)
        mappings: list[ADBPortMapping] = []
        for line in output.splitlines():
            parts = line.split()
            if len(parts) >= 3 and parts[0] == device:
                # `adb reverse --list` reports serial, device-remote, host-local.
                mappings.append(ADBPortMapping(device, "reverse", parts[2], parts[1]))
        return mappings

    def add_forward(self, serial: str, host_port: int | str, device_port: int | str) -> str:
        device = self.validate_serial(serial)
        return self._run([
            "-s", device, "forward", "--no-rebind", self._tcp(host_port), self._tcp(device_port),
        ], timeout=20)

    def remove_forward(self, serial: str, host_port: int | str) -> str:
        device = self.validate_serial(serial)
        return self._run(["-s", device, "forward", "--remove", self._tcp(host_port)], timeout=15)

    def remove_all_forwards(self, serial: str) -> str:
        device = self.validate_serial(serial)
        return self._run(["-s", device, "forward", "--remove-all"], timeout=15)

    def add_reverse(self, serial: str, device_port: int | str, host_port: int | str) -> str:
        device = self.validate_serial(serial)
        return self._run([
            "-s", device, "reverse", "--no-rebind", self._tcp(device_port), self._tcp(host_port),
        ], timeout=20)

    def remove_reverse(self, serial: str, device_port: int | str) -> str:
        device = self.validate_serial(serial)
        return self._run(["-s", device, "reverse", "--remove", self._tcp(device_port)], timeout=15)

    def remove_all_reverses(self, serial: str) -> str:
        device = self.validate_serial(serial)
        return self._run(["-s", device, "reverse", "--remove-all"], timeout=15)
