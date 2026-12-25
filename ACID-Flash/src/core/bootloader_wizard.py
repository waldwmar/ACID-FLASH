"""Official Android bootloader-unlock preparation and execution workflow.

The tool prepares the device and sends the standard OEM-supported Fastboot
request. The device itself must present and accept its physical unlock prompt.
"""
from __future__ import annotations

import re
import subprocess
import time
from typing import Callable


class BootloaderWizardError(RuntimeError):
    pass


class BootloaderWizard:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    METHODS = {
        "standard": ["flashing", "unlock"],
        "legacy": ["oem", "unlock"],
    }

    def __init__(self, adb_path: str | None, fastboot_path: str | None, runner: Callable | None = None):
        self.adb_path = adb_path
        self.fastboot_path = fastboot_path
        self._runner = runner or subprocess.run

    @staticmethod
    def _output(proc) -> str:
        return "\n".join(part.strip() for part in (getattr(proc, "stdout", ""), getattr(proc, "stderr", "")) if part and part.strip())

    def _run(self, executable: str | None, args: list[str], timeout: int = 20):
        if not executable:
            raise BootloaderWizardError("Potřebný nástroj nebyl nalezen. Nastav Android Platform-Tools.")
        try:
            return self._runner(
                [executable, *args], capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise BootloaderWizardError("Zařízení neodpovědělo v časovém limitu. Zkontroluj jeho obrazovku a USB připojení.") from exc
        except OSError as exc:
            raise BootloaderWizardError(f"Nástroj nelze spustit: {exc}") from exc

    def _validate_serial(self, serial: str) -> str:
        value = str(serial or "").strip()
        if not self.SERIAL_RE.fullmatch(value):
            raise BootloaderWizardError("Neplatné sériové číslo zařízení.")
        return value


    @staticmethod
    def unlock_recommendation(manufacturer: str, model: str = "", oem_supported: str = "") -> str:
        """Return an OEM-aware official route; never guess a universal unlock command."""
        maker = str(manufacturer or "").strip().casefold()
        model_text = str(model or "").strip()
        supported = str(oem_supported or "").strip().casefold()
        if any(token in maker for token in ("samsung",)):
            return (
                "Samsung: standard Fastboot unlock is normally not supported. Use the model/region-specific "
                "Download Mode OEM Unlock procedure shown by Samsung firmware. Do not send fastboot flashing unlock."
            )
        if any(token in maker for token in ("xiaomi", "redmi", "poco")):
            return (
                "Xiaomi / Redmi / POCO: use the official Mi Unlock process with the bound Xiaomi account, "
                "OEM unlocking enabled and any required waiting period. A generic Fastboot unlock command is not a substitute."
            )
        if any(token in maker for token in ("huawei", "honor")):
            return (
                "Huawei / Honor: unlock availability depends on model and the manufacturer's official policy. "
                "ACID FLASH will not use unofficial unlock tokens or exploit paths."
            )
        if any(token in maker for token in ("google", "motorola", "motorola mobility", "oneplus", "nothing", "sony", "asus")):
            if supported in {"0", "false", "no"}:
                return (
                    f"{maker.title()} {model_text}: Android reports OEM unlock unsupported. Check the exact model's "
                    "official eligibility before sending any Fastboot unlock request."
                )
            return (
                f"{maker.title()} {model_text}: standard Fastboot flashing unlock may be supported after enabling "
                "OEM unlocking and meeting the manufacturer's eligibility requirements. Verify get_unlock_ability in Fastboot."
            )
        return (
            f"{maker.title() or 'Neznámý výrobce'} {model_text}: OEM unlock route is not recognized. "
            "Check the exact model's official service documentation before choosing a Fastboot method."
        )

    def inspect_android(self, serial: str) -> dict[str, str]:
        serial = self._validate_serial(serial)
        proc = self._run(self.adb_path, ["-s", serial, "shell", "getprop"], timeout=25)
        if proc.returncode != 0:
            raise BootloaderWizardError(self._output(proc) or "ADB zařízení nevrátilo systémové vlastnosti.")
        props: dict[str, str] = {}
        for line in (proc.stdout or "").splitlines():
            line = line.strip()
            if line.startswith("[") and "]: [" in line:
                key, value = line[1:].split("]: [", 1)
                props[key] = value.rstrip("]")
        keys = {
            "Výrobce": "ro.product.manufacturer",
            "Model": "ro.product.model",
            "Codename": "ro.product.device",
            "Android": "ro.build.version.release",
            "SDK": "ro.build.version.sdk",
            "Build": "ro.build.display.id",
            "OEM unlock supported": "ro.oem_unlock_supported",
            "Bootloader locked (ro.boot.flash.locked)": "ro.boot.flash.locked",
            "Verified Boot": "ro.boot.verifiedbootstate",
            "Aktivní slot": "ro.boot.slot_suffix",
        }
        result = {label: props.get(key, "") or "Nezjištěno" for label, key in keys.items()}
        result["Doporučený oficiální postup"] = self.unlock_recommendation(
            result.get("Výrobce", ""), result.get("Model", ""), props.get("ro.oem_unlock_supported", "")
        )
        return result

    @staticmethod
    def _parse_var(output: str, name: str) -> str:
        for line in (output or "").splitlines():
            line = line.strip()
            match = re.search(rf"{re.escape(name)}\s*:\s*(.*?)\s*$", line, re.IGNORECASE)
            if match:
                return match.group(1).strip().strip('"')
        return "Nezjištěno"

    def _ensure_fastboot_device(self, serial: str) -> None:
        proc = self._run(self.fastboot_path, ["devices", "-l"], timeout=20)
        present = any(line.split() and line.split()[0] == serial for line in (proc.stdout or "").splitlines())
        if proc.returncode != 0 or not present:
            raise BootloaderWizardError(f"Zařízení {serial} není dostupné v režimu Fastboot.")

    def inspect_fastboot(self, serial: str) -> dict[str, str]:
        serial = self._validate_serial(serial)
        self._ensure_fastboot_device(serial)
        result: dict[str, str] = {"Sériové číslo": serial}
        for label, variable in (("Produkt", "product"), ("Bootloader unlocked", "unlocked"), ("Secure", "secure")):
            proc = self._run(self.fastboot_path, ["-s", serial, "getvar", variable], timeout=15)
            result[label] = self._parse_var(self._output(proc), variable)
        # Supported by current fastboot implementations; unsupported OEMs return a normal command error.
        proc = self._run(self.fastboot_path, ["-s", serial, "flashing", "get_unlock_ability"], timeout=15)
        unlock_value = self._output(proc)
        value = "Nezjištěno"
        if proc.returncode == 0:
            for line in unlock_value.splitlines():
                clean = line.strip()
                match = re.search(r"get_unlock_ability\s*[:=]?\s*([01])\b", clean, re.IGNORECASE)
                if match or clean in {"0", "1"}:
                    digit = match.group(1) if match else clean
                    value = "1" if digit == "1" else "0"
                    break
        if value == "Nezjištěno":
            fallback = self._run(self.fastboot_path, ["-s", serial, "getvar", "unlock_ability"], timeout=15)
            value = self._parse_var(self._output(fallback), "unlock_ability")
        result["Unlock ability"] = value
        unlocked = result["Bootloader unlocked"].casefold()
        if unlocked in {"yes", "true", "1", "unlocked"}:
            result["Interpretace"] = "Bootloader je již odemčený."
        elif value == "0":
            result["Interpretace"] = "Bootloader nepovoluje odemčení. V Androidu zapni OEM unlocking a znovu načti stav."
        else:
            result["Interpretace"] = "Stav byl načten. Odemčení může vyžadovat fyzické potvrzení na telefonu a vymaže uživatelská data."
        return result

    def reboot_to_bootloader(self, serial: str) -> str:
        serial = self._validate_serial(serial)
        state = self._run(self.adb_path, ["-s", serial, "get-state"], timeout=15)
        if state.returncode != 0 or (state.stdout or "").strip().casefold() != "device":
            raise BootloaderWizardError("Zařízení není dostupné přes autorizované ADB. Odemkni telefon a potvrď USB debugging.")
        proc = self._run(self.adb_path, ["-s", serial, "reboot", "bootloader"], timeout=20)
        if proc.returncode != 0:
            raise BootloaderWizardError(self._output(proc) or "Restart do bootloaderu selhal.")
        return "Příkaz byl odeslán. Počkej, až se zařízení znovu objeví v seznamu Fastboot."

    def unlock_from_android(
        self, serial: str, method: str = "standard", confirmation_phrase: str = "",
        wait_timeout: int = 180, poll_interval: float = 2.0,
    ) -> str:
        """Automate supported OEM unlock from authorized ADB through Fastboot.

        This does not bypass OEM policy: the device must expose OEM unlocking,
        return in Fastboot with the same serial, allow unlocking and accept the
        physical confirmation prompt.
        """
        serial = self._validate_serial(serial)
        if method not in self.METHODS:
            raise BootloaderWizardError("Neznámý způsob odemčení.")
        if confirmation_phrase.strip().upper() != "ODEMKNI":
            raise BootloaderWizardError("Pro pokračování napiš přesně ODEMKNI.")
        profile = self.inspect_android(serial)
        maker = str(profile.get("Výrobce", "")).casefold()
        model = profile.get("Model", "")
        oem_supported = profile.get("OEM unlock supported", "")
        if any(token in maker for token in ("samsung", "xiaomi", "redmi", "poco", "huawei", "honor")):
            recommendation = self.unlock_recommendation(maker, model, oem_supported)
            raise BootloaderWizardError(
                recommendation + "\n\nAutomatický univerzální Fastboot unlock nebyl odeslán."
            )
        supported_vendors = ("google", "motorola", "oneplus", "nothing", "sony", "asus")
        if not any(token in maker for token in supported_vendors):
            raise BootloaderWizardError(
                self.unlock_recommendation(maker, model, oem_supported)
                + "\n\nAutomatický univerzální Fastboot unlock nebyl odeslán, protože výrobce není v podporovaném seznamu."
            )
        if str(oem_supported).strip().casefold() in {"0", "false", "no"}:
            raise BootloaderWizardError(
                "Android hlásí ro.oem_unlock_supported=0. Zařízení / firmware nepovoluje standardní OEM unlock."
            )
        reboot_result = self.reboot_to_bootloader(serial)
        deadline = time.monotonic() + max(15, min(int(wait_timeout), 600))
        connected = False
        last_output = ""
        while time.monotonic() < deadline:
            listing = self._run(self.fastboot_path, ["devices", "-l"], timeout=20)
            last_output = self._output(listing)
            if listing.returncode == 0 and any(
                line.split() and line.split()[0] == serial
                for line in (listing.stdout or "").splitlines()
            ):
                connected = True
                break
            time.sleep(max(0.1, min(float(poll_interval), 5.0)))
        if not connected:
            raise BootloaderWizardError(
                f"Zařízení {serial} se v časovém limitu nevrátilo do Fastbootu.\n"
                "Ověř USB kabel / ovladač a případně vyber nově zobrazené Fastboot sériové číslo.\n"
                + last_output
            )
        result = self.unlock(
            serial, method=method, confirmation_phrase=confirmation_phrase,
            manufacturer=profile.get("Výrobce", ""),
        )
        return (
            f"ADB preflight: {profile.get('Výrobce', 'Neznámý výrobce')} "
            f"{profile.get('Model', '')} | {profile.get('Build', '')}\n"
            f"{reboot_result}\n\n{result}"
        )

    def unlock(
        self, serial: str, method: str = "standard", confirmation_phrase: str = "",
        manufacturer: str = "",
    ) -> str:
        serial = self._validate_serial(serial)
        if method not in self.METHODS:
            raise BootloaderWizardError("Neznámý způsob odemčení.")
        if confirmation_phrase.strip().upper() != "ODEMKNI":
            raise BootloaderWizardError("Pro pokračování napiš přesně ODEMKNI.")
        maker = str(manufacturer or "").strip().casefold()
        if any(token in maker for token in ("samsung", "xiaomi", "redmi", "poco", "huawei", "honor")):
            raise BootloaderWizardError(
                self.unlock_recommendation(maker) + "\n\nObecný Fastboot unlock nebyl odeslán."
            )
        supported_vendors = ("google", "motorola", "oneplus", "nothing", "sony", "asus")
        if not maker or not any(token in maker for token in supported_vendors):
            raise BootloaderWizardError(
                self.unlock_recommendation(maker) + "\n\nVýrobce nebyl ověřen v Androidu. "
                "Spusť zařízení do Androidu a načti jeho profil; univerzální unlock nebyl odeslán."
            )
        state = self.inspect_fastboot(serial)
        if state.get("Bootloader unlocked", "").casefold() in {"yes", "true", "1", "unlocked"}:
            return "Bootloader je již odemčený."
        if state.get("Unlock ability") == "0":
            raise BootloaderWizardError(
                "Zařízení hlásí get_unlock_ability=0. Spusť Android, zapni Vývojářské možnosti → OEM unlocking, "
                "připoj internet / přihlas požadovaný účet výrobce a zkontroluj případnou čekací lhůtu."
            )
        proc = self._run(self.fastboot_path, ["-s", serial, *self.METHODS[method]], timeout=180)
        output = self._output(proc)
        if proc.returncode != 0:
            raise BootloaderWizardError(output or "Bootloader odmítl požadavek. Zkontroluj podmínky výrobce.")
        return output or (
            "Požadavek na odemčení byl odeslán. Potvrď UNLOCK přímo na obrazovce telefonu; "
            "bootloader provede tovární reset."
        )
