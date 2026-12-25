"""Read-only Android device discovery and diagnostics for ACID Flash."""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class Device:
    serial: str
    mode: str
    state: str
    details: str = ""


class DeviceService:
    """Wraps a deliberately small, read-only subset of ADB and Fastboot."""

    def __init__(self, adb_path: str | None = None, fastboot_path: str | None = None) -> None:
        self.adb: str | None = None
        self.fastboot: str | None = None
        self.set_tool_paths(adb_path, fastboot_path)

    @staticmethod
    def _resolve_tool(candidate: str | None, name: str) -> str | None:
        if candidate:
            path = Path(candidate).expanduser()
            if path.is_file():
                return str(path.resolve())
        found = shutil.which(name)
        return str(Path(found).resolve()) if found else None

    def set_tool_paths(self, adb_path: str | None = None, fastboot_path: str | None = None) -> None:
        self.adb = self._resolve_tool(adb_path, "adb")
        self.fastboot = self._resolve_tool(fastboot_path, "fastboot")

    @staticmethod
    def _run(args: list[str], timeout: int = 8) -> tuple[str, str, int | None]:
        try:
            proc = subprocess.run(
                args,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return proc.stdout or "", proc.stderr or "", proc.returncode
        except subprocess.TimeoutExpired:
            return "", f"Příkaz překročil časový limit ({timeout} s).", None
        except OSError as exc:
            return "", f"Nelze spustit nástroj: {exc}", None

    @staticmethod
    def _combined(stdout: str, stderr: str) -> str:
        return "\n".join(part.strip() for part in (stdout, stderr) if part and part.strip())

    def versions(self) -> dict[str, str]:
        result = {"adb": "Nenalezeno", "fastboot": "Nenalezeno"}
        if self.adb:
            out, err, code = self._run([self.adb, "version"])
            text = self._combined(out, err)
            result["adb"] = next((line.strip() for line in text.splitlines() if "version" in line.lower()), "Dostupné" if code == 0 else "Chyba")
        if self.fastboot:
            out, err, code = self._run([self.fastboot, "--version"])
            text = self._combined(out, err)
            result["fastboot"] = next((line.strip() for line in text.splitlines() if line.strip()), "Dostupné" if code == 0 else "Chyba")
        return result

    def scan(self) -> tuple[list[Device], list[str]]:
        devices: list[Device] = []
        errors: list[str] = []
        if self.adb:
            out, err, _ = self._run([self.adb, "devices", "-l"])
            combined = self._combined(out, err)
            for line in out.splitlines()[1:]:
                line = line.strip()
                if not line or line.startswith("*") or line.startswith("List of devices"):
                    continue
                parts = line.split()
                if len(parts) >= 2:
                    state = parts[1]
                    lowered = line.casefold()
                    mode = "Recovery ADB" if ("recovery" in lowered or state.casefold() == "sideload" or "sideload" in lowered) else "ADB"
                    devices.append(Device(parts[0], mode, state, " ".join(parts[2:])))
            if "ERROR:" in combined or "failed" in combined.lower() and not devices:
                errors.append(combined)
        if self.fastboot:
            out, err, _ = self._run([self.fastboot, "devices", "-l"])
            combined = self._combined(out, err)
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 2 and not parts[0].startswith("ERROR:"):
                    serial = parts[0]
                    if not any(device.serial == serial for device in devices):
                        devices.append(Device(serial, "Fastboot", "connected", " ".join(parts[1:])))
            if "ERROR:" in combined and not devices:
                errors.append(combined)
        return devices, errors

    def device_info(self, device: Device) -> dict[str, str]:
        """Fetch a concise set of read-only properties for one selected device."""
        if device.mode == "Fastboot":
            return self._fastboot_info(device.serial)
        if not self.adb:
            return {"Chyba": "ADB nebylo nalezeno."}
        out, err, code = self._run([self.adb, "-s", device.serial, "shell", "getprop"], timeout=12)
        if code != 0:
            return {"Stav": device.state, "Chyba": self._combined(out, err) or "Zařízení neodpovědělo."}
        props: dict[str, str] = {}
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("[") and "]: [" in line:
                key, value = line[1:].split("]: [", 1)
                props[key] = value.rstrip("]")
        wanted = {
            "Model": props.get("ro.product.model", ""),
            "Výrobce": props.get("ro.product.manufacturer", ""),
            "Zařízení": props.get("ro.product.device", ""),
            "Produkt": props.get("ro.product.name", ""),
            "Android": props.get("ro.build.version.release", ""),
            "SDK": props.get("ro.build.version.sdk", ""),
            "Build": props.get("ro.build.display.id", ""),
            "Bezpečnostní záplata": props.get("ro.build.version.security_patch", ""),
            "Bootloader": props.get("ro.bootloader", ""),
            "Slot": props.get("ro.boot.slot_suffix", "") or "neuveden",
            "Stav": device.state,
        }
        return {key: value or "Nezjištěno" for key, value in wanted.items()}

    def _fastboot_info(self, serial: str) -> dict[str, str]:
        if not self.fastboot:
            return {"Chyba": "Fastboot nebyl nalezen."}
        info = {"Sériové číslo": serial, "Režim": "Fastboot"}
        for label, variable in (("Produkt", "product"), ("Aktivní slot", "current-slot"),
                                ("FastbootD", "is-userspace"), ("Odemčený bootloader", "unlocked")):
            out, err, _ = self._run([self.fastboot, "-s", serial, "getvar", variable], timeout=8)
            text = self._combined(out, err)
            value = "Nezjištěno"
            for line in text.splitlines():
                if variable in line and ":" in line:
                    value = line.rsplit(":", 1)[-1].strip()
                    break
            info[label] = value
        return info

    def extended_diagnostics(self, serial: str) -> dict[str, str]:
        """Collect a curated, read-only Android health/device report."""
        import re

        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", serial or ""):
            raise ValueError("Neplatné sériové číslo zařízení.")
        if not self.adb:
            raise RuntimeError("ADB nebylo nalezeno.")

        out, err, code = self._run([self.adb, "-s", serial, "shell", "getprop"], timeout=20)
        if code != 0:
            raise RuntimeError(self._combined(out, err) or "Zařízení nevrátilo systémové vlastnosti.")
        props: dict[str, str] = {}
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("[") and "]: [" in line:
                key, value = line[1:].split("]: [", 1)
                props[key] = value.rstrip("]")

        keys = {
            "Model": "ro.product.model",
            "Výrobce": "ro.product.manufacturer",
            "Zařízení / codename": "ro.product.device",
            "Produkt": "ro.product.name",
            "Android": "ro.build.version.release",
            "SDK": "ro.build.version.sdk",
            "Build fingerprint": "ro.build.fingerprint",
            "Bezpečnostní záplata": "ro.build.version.security_patch",
            "CPU ABI": "ro.product.cpu.abi",
            "Bootloader": "ro.bootloader",
            "Verified Boot state": "ro.boot.verifiedbootstate",
            "Šifrování": "ro.crypto.state",
            "Typ šifrování": "ro.crypto.type",
            "Šifrování metadat": "ro.crypto.metadata.enabled",
            "Režim názvů souborů": "ro.crypto.volume.filenames_mode",
            "Vold decrypt stav": "vold.decrypt",
            "SELinux": "ro.boot.selinux",
        }
        result = {label: props.get(key, "") or "Nezjištěno" for label, key in keys.items()}
        crypto_state = props.get("ro.crypto.state", "").strip().lower()
        crypto_type = props.get("ro.crypto.type", "").strip().lower()
        if crypto_state == "encrypted":
            if crypto_type in {"file", "file-based"}:
                result["Interpretace šifrování"] = (
                    "Android hlásí FBE (šifrování souborů). Přístup k CE datům obvykle vyžaduje "
                    "odemčení uživatele; DE data mohou být dostupná po startu."
                )
            elif crypto_type in {"block", "full_disk"}:
                result["Interpretace šifrování"] = (
                    "Android hlásí blokové šifrování (FDE). Přístup k datům vyžaduje odemčení zařízení."
                )
            else:
                result["Interpretace šifrování"] = (
                    "Android hlásí šifrování, ale typ se nepodařilo určit."
                )
        elif crypto_state in {"unencrypted", "unsupported"}:
            result["Interpretace šifrování"] = (
                "Systém hlásí, že /data není šifrováno nebo šifrování není podporováno; "
                "ověř to podle dokumentace výrobce."
            )
        else:
            result["Interpretace šifrování"] = (
                "Stav šifrování nebyl spolehlivě zjištěn. Vlastnosti Androidu se mohou lišit podle výrobce."
            )
        checks = (
            ("Baterie", ["shell", "dumpsys", "battery"]),
            ("Úložiště", ["shell", "df", "-h", "/data", "/storage/emulated/0"]),
            ("Rozlišení displeje", ["shell", "wm", "size"]),
            ("Hustota displeje", ["shell", "wm", "density"]),
            ("SELinux režim", ["shell", "getenforce"]),
        )
        for label, suffix in checks:
            stdout, stderr, status = self._run([self.adb, "-s", serial, *suffix], timeout=20)
            result[label] = self._combined(stdout, stderr) or (f"Nedostupné (kód {status})" if status is not None else "Bez odpovědi")

        # Presence-only checks. Finding the `su` executable does not prove that
        # root access is granted; no privileged command is invoked here.
        for label, binary in (("BusyBox", "busybox"), ("su binární soubor", "su")):
            stdout, stderr, status = self._run(
                [self.adb, "-s", serial, "shell", "sh", "-c", f"command -v {binary}"],
                timeout=10,
            )
            value = self._combined(stdout, stderr).strip()
            if status == 0 and value:
                result[label] = f"Nalezen: {value}"
            elif status == 1:
                result[label] = "Nenalezeno"
            else:
                result[label] = value or "Nedostupné"
        result["Poznámka k root"] = "Detekce souboru su není potvrzením funkčního root přístupu."
        return result

    def run_diagnostic(self, serial: str, mode: str, action: str) -> str:
        """Run named read-only checks only; arbitrary command execution is not exposed."""
        if mode == "Fastboot":
            if not self.fastboot:
                return "Fastboot nebyl nalezen."
            allowed = {
                "Informace o zařízení": ["getvar", "all"],
                "Produkt": ["getvar", "product"],
                "Aktivní slot": ["getvar", "current-slot"],
            }
            suffix = allowed.get(action)
            if not suffix:
                return "Neznámá diagnostická akce."
            out, err, code = self._run([self.fastboot, "-s", serial, *suffix], timeout=15)
            return self._combined(out, err) or f"Fastboot skončil s kódem {code}."
        if not self.adb:
            return "ADB nebylo nalezeno."
        commands = {
            "Vlastnosti systému": ["shell", "getprop"],
            "Baterie": ["shell", "dumpsys", "battery"],
            "Úložiště": ["shell", "df", "-h"],
            "Verze Androidu": ["shell", "getprop", "ro.build.version.release"],
            "Seznam balíčků": ["shell", "pm", "list", "packages", "-3"],
        }
        suffix = commands.get(action)
        if not suffix:
            return "Neznámá diagnostická akce."
        out, err, code = self._run([self.adb, "-s", serial, *suffix], timeout=20)
        return self._combined(out, err) or f"ADB skončilo s kódem {code}."

    @staticmethod
    def _parse_fastboot_value(text: str, variable: str) -> str:
        import re

        pattern = re.compile(rf"(?:\(bootloader\)\s*)?{re.escape(variable)}\s*:\s*(.*?)\s*$", re.IGNORECASE)
        for line in text.splitlines():
            match = pattern.search(line.strip())
            if match:
                value = match.group(1).strip().strip("'\"")
                if value and not value.lower().startswith(("unknown", "not found", "failed", "error")):
                    return value
        return "unknown"

    def fastboot_preflight(self, serial: str, partition: str) -> dict[str, str | int | None]:
        """Read Fastboot state and target partition capacity; never changes the device."""
        import re

        if not self.fastboot:
            raise RuntimeError("Fastboot nebyl nalezen.")
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", serial or ""):
            raise ValueError("Neplatné sériové číslo zařízení.")
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,47}", partition or ""):
            raise ValueError("Neplatný název oddílu.")

        values: dict[str, str | int | None] = {
            "serial": serial, "product": "unknown", "current_slot": "unknown",
            "unlocked": "unknown", "is_userspace": "unknown",
            "mode": "unknown", "partition_size": None,
        }
        for variable, key in (("product", "product"), ("current-slot", "current_slot"),
                              ("unlocked", "unlocked"), ("is-userspace", "is_userspace")):
            out, err, _ = self._run([self.fastboot, "-s", serial, "getvar", variable], timeout=10)
            values[key] = self._parse_fastboot_value(self._combined(out, err), variable)

        userspace = str(values["is_userspace"]).strip().lower()
        if userspace in {"yes", "true", "1"}:
            values["mode"] = "FastbootD"
        elif userspace in {"no", "false", "0"}:
            values["mode"] = "Fastboot"

        variable = f"partition-size:{partition}"
        out, err, _ = self._run([self.fastboot, "-s", serial, "getvar", variable], timeout=10)
        text = self._combined(out, err)
        value = self._parse_fastboot_value(text, variable)
        if value != "unknown":
            try:
                values["partition_size"] = int(value, 0)
            except ValueError:
                values["partition_size"] = None
        values["partition_status"] = (
            "present" if isinstance(values["partition_size"], int) and values["partition_size"] > 0
            else "missing" if any(token in text.lower() for token in ("unknown variable", "not found", "does not exist", "invalid partition"))
            else "unknown"
        )
        return values
