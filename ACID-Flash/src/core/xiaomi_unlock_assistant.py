"""Xiaomi bootloader-unlock preparation and OEM tool bridge.

This module never manufactures, extracts, stores, or replays Xiaomi unlock
signatures or account credentials. Xiaomi's own services remain responsible
for account eligibility, device binding, waiting periods, and unlock approval.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable


class XiaomiUnlockError(RuntimeError):
    pass


class XiaomiUnlockAssistant:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    MI_UNLOCK_EXE_NAMES = {
        "miflash_unlock.exe",
        "miflashunlock.exe",
        "miunlock.exe",
    }
    MIFORGE_NAMES = {"miunlock", "miunlock.exe"}
    OFFICIAL_COMMUNITY_URL = "https://new.c.mi.com/global/"
    OFFICIAL_MI_UNLOCK_URL = "https://en.miui.com/unlock/download_en.html"
    MIFORGE_URL = "https://github.com/MiForge/MiUnlockTool"

    def __init__(
        self,
        adb_path: str | None,
        fastboot_path: str | None,
        runner: Callable | None = None,
        popen: Callable | None = None,
        which: Callable | None = None,
    ) -> None:
        self.adb_path = adb_path
        self.fastboot_path = fastboot_path
        self._runner = runner or subprocess.run
        self._popen = popen or subprocess.Popen
        self._which = which or shutil.which

    @classmethod
    def _serial(cls, serial: str) -> str:
        value = str(serial or "").strip()
        if not cls.SERIAL_RE.fullmatch(value):
            raise XiaomiUnlockError("Neplatné sériové číslo zařízení.")
        return value

    @staticmethod
    def _combined(proc) -> str:
        return "\n".join(
            part.strip()
            for part in (getattr(proc, "stdout", ""), getattr(proc, "stderr", ""))
            if part and part.strip()
        )

    def _run(self, executable: str | None, args: list[str], timeout: int = 20):
        if not executable:
            raise XiaomiUnlockError("ADB nebo Fastboot nebylo nalezeno. Nastav Android Platform-Tools.")
        try:
            return self._runner(
                [str(executable), *args],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise XiaomiUnlockError("Zařízení neodpovědělo v časovém limitu.") from exc
        except OSError as exc:
            raise XiaomiUnlockError(f"Nástroj nelze spustit: {exc}") from exc

    @staticmethod
    def _parse_props(text: str) -> dict[str, str]:
        props: dict[str, str] = {}
        for line in (text or "").splitlines():
            line = line.strip()
            if line.startswith("[") and "]: [" in line:
                key, value = line[1:].split("]: [", 1)
                props[key] = value.rstrip("]")
        return props

    @staticmethod
    def _parse_fastboot_var(text: str, name: str) -> str:
        for line in (text or "").splitlines():
            clean = line.strip()
            match = re.search(rf"{re.escape(name)}\s*:\s*(.*?)\s*$", clean, re.I)
            if match:
                return match.group(1).strip().strip('"')
        return "Nezjištěno"

    @staticmethod
    def _family_from_props(props: dict[str, str]) -> str:
        hyperos = props.get("ro.mi.os.version.name", "").strip()
        build = props.get("ro.build.display.id", "")
        version_name = props.get("ro.miui.ui.version.name", "").strip()
        if hyperos or "hyperos" in build.casefold():
            return "HyperOS"
        if version_name or "miui" in build.casefold():
            return "MIUI"
        return "Xiaomi OS – verzi nelze určit"

    def inspect_android(self, serial: str) -> dict[str, str]:
        serial = self._serial(serial)
        state = self._run(self.adb_path, ["-s", serial, "get-state"], timeout=15)
        if state.returncode != 0 or (state.stdout or "").strip().casefold() != "device":
            raise XiaomiUnlockError("Zařízení není autorizováno v ADB. Odemkni telefon a potvrď USB debugging.")
        proc = self._run(self.adb_path, ["-s", serial, "shell", "getprop"], timeout=25)
        if proc.returncode != 0:
            raise XiaomiUnlockError(self._combined(proc) or "Android nevrátil systémové vlastnosti.")
        props = self._parse_props(proc.stdout or "")
        manufacturer = props.get("ro.product.manufacturer", "")
        brand = props.get("ro.product.brand", "")
        family = (manufacturer + " " + brand).casefold()
        if not any(token in family for token in ("xiaomi", "redmi", "poco")):
            raise XiaomiUnlockError(
                f"Připojené zařízení nebylo rozpoznáno jako Xiaomi / Redmi / POCO: "
                f"{manufacturer or 'neznámý výrobce'} / {brand or 'neznámá značka'}."
            )
        os_family = self._family_from_props(props)
        lock = props.get("ro.boot.flash.locked", "")
        locked_text = {"0": "Odemčený", "1": "Zamčený"}.get(lock, "Nezjištěno")
        result = {
            "Sériové číslo": serial,
            "Výrobce": manufacturer or brand or "Xiaomi (odvozeno z brand)",
            "Značka": brand or "Nezjištěno",
            "Model": props.get("ro.product.marketname") or props.get("ro.product.model", "Nezjištěno"),
            "Codename": props.get("ro.product.device", "Nezjištěno"),
            "Produkt": props.get("ro.product.name", "Nezjištěno"),
            "Systém": os_family,
            "MIUI verze": props.get("ro.miui.ui.version.name", "Nezjištěno"),
            "HyperOS verze": props.get("ro.mi.os.version.name", "Nezjištěno"),
            "Android": props.get("ro.build.version.release", "Nezjištěno"),
            "Build": props.get("ro.build.display.id", "Nezjištěno"),
            "Region ROM (vlastnost)": props.get("ro.miui.region") or props.get("ro.product.mod_device") or "Nezjištěno – ověř ručně",
            "Bootloader": locked_text,
            "OEM unlock supported": props.get("ro.oem_unlock_supported", "Nezjištěno"),
            "Verified Boot": props.get("ro.boot.verifiedbootstate", "Nezjištěno"),
        }
        result["Doporučená cesta"] = self.recommendation(os_family)
        return result

    def inspect_fastboot(self, serial: str) -> dict[str, str]:
        serial = self._serial(serial)
        listing = self._run(self.fastboot_path, ["devices", "-l"], timeout=15)
        found = any(
            row.split() and row.split()[0] == serial
            for row in (listing.stdout or "").splitlines()
        )
        if listing.returncode != 0 or not found:
            raise XiaomiUnlockError(f"Zařízení {serial} není viditelné ve Fastbootu.")
        result = {"Sériové číslo": serial, "Režim": "Fastboot"}
        for label, variable in (("Produkt / codename", "product"), ("Bootloader", "unlocked"), ("Secure", "secure")):
            proc = self._run(self.fastboot_path, ["-s", serial, "getvar", variable], timeout=15)
            result[label] = self._parse_fastboot_var(self._combined(proc), variable)
        result["Poznámka"] = (
            "Fastboot neposkytuje spolehlivě region ROM, verzi MIUI/HyperOS ani identitu Mi účtu. "
            "Pro úplný preflight načti zařízení také v ADB režimu."
        )
        return result

    @staticmethod
    def recommendation(os_family: str) -> str:
        if os_family == "HyperOS":
            return (
                "Použij Xiaomi Community a její oficiální žádost o oprávnění k odemčení. "
                "Oprávnění je podmíněné regionem účtu a zařízení a výsledkem auditu. "
                "Poté použij oficiální Mi Unlock pro Windows, pokud jej Xiaomi pro tvůj model/region vyžaduje."
            )
        if os_family == "MIUI":
            return (
                "Použij oficiální Mi Unlock pro Windows: v telefonu spáruj stejný Mi účet v "
                "Možnosti vývojáře → Mi Unlock status, dodrž dobu čekání zobrazenou nástrojem "
                "a pokračuj až po schválení účtu a zařízení."
            )
        return (
            "Nejdřív ověř přesnou variantu zařízení a oficiální pokyny Xiaomi. "
            "ACID FLASH nebude hádat větev MIUI/HyperOS ani spouštět obecný Fastboot unlock."
        )

    @staticmethod
    def classify_error(message: str) -> dict[str, str]:
        """Explain common Mi Unlock responses without suggesting policy bypasses."""
        text = str(message or "").strip()
        folded = text.casefold()
        code_match = re.search(r"\b(10000|10013|10023|20030|20031|20033|20035|20036|20038|20041|20045|30002)\b", text)
        code = code_match.group(1) if code_match else ""
        if code == "10000" or "request parameter error" in folded or "invalid device token" in folded:
            return {"code": code or "10000", "title": "Neplatná data zařízení", "action": "Restartuj oficiální nástroj, zkontroluj správnou variantu zařízení a aktualizuj Mi Unlock z webu Xiaomi. Token ručně neupravuj ani nesdílej."}
        if code == "10013" or "not activated" in folded or "activation time" in folded:
            return {"code": code or "10013", "title": "Zařízení není aktivováno nebo je aktivní příliš krátce", "action": "Dokonči běžnou aktivaci zařízení pod jeho vlastníkem, ověř stav SIM a Mi účtu a dodrž čas uvedený nástrojem. Při výměně základní desky kontaktuj Xiaomi."}
        if code in {"20031", "30002"} or "add your account" in folded or "account and device inconsistent" in folded or "account does not match" in folded:
            return {"code": code or "20031", "title": "Účet není správně spárován", "action": "Na telefonu i v oficiálním nástroji použij tentýž Mi účet a v Možnosti vývojáře → Mi Unlock status znovu ověř vazbu účtu a zařízení."}
        if code == "20033" or "not authorized" in folded or "insufficient privileges" in folded or "limited account" in folded:
            return {"code": code or "20033", "title": "Účet nemá oprávnění", "action": "Zkontroluj stav žádosti v Xiaomi Community nebo kontaktuj podporu Xiaomi. ACID FLASH nemůže oprávnění obejít ani doporučit výměnu účtu kvůli obcházení limitu."}
        if code in {"20030", "20036"} or "unlock after" in folded or "hours later" in folded or "waiting period" in folded or "binding time" in folded:
            return {"code": code or "20036", "title": "Čekací lhůta / limit účtu", "action": "Počkej na čas uvedený oficiálním nástrojem. Opětovné párování, jiný účet nebo neoficiální služba mohou proces zkomplikovat; čekací dobu nepřeskakuj."}
        if code == "20035" or "upgrade your unlock tool" in folded or "outdated" in folded:
            return {"code": code or "20035", "title": "Zastaralý nástroj", "action": "Stáhni aktuální Mi Unlock výhradně z oficiální stránky Xiaomi a zopakuj kontrolu."}
        if code == "20038" or "locked by account" in folded or "find device" in folded and "unlock" in folded:
            return {"code": code or "20038", "title": "Telefon je spojen s funkcí Najít zařízení", "action": "Vlastník se musí přihlásit ke svému Mi účtu a spravovat Najít zařízení přes oficiální Xiaomi Cloud. ACID FLASH zámek účtu neodstraňuje."}
        if code == "20041" or "not associated with a phone number" in folded:
            return {"code": code or "20041", "title": "Účet nemá ověřené telefonní číslo", "action": "Doplň a ověř telefonní číslo přímo v nastavení vlastního Xiaomi účtu."}
        if code == "20045" or "region" in folded or "place where the account is registered" in folded:
            return {"code": code or "20045", "title": "Nesoulad regionu účtu a zařízení", "action": "Ověř skutečný region zařízení a region registrace účtu podle oficiální podpory Xiaomi. Region nepředstírej ani neměň kvůli obcházení způsobilosti."}
        if "unable to access phone information" in folded or "driver" in folded or "not detect" in folded or "not detected" in folded:
            return {"code": code or "USB", "title": "Zařízení / ovladač nebyl rozpoznán", "action": "Ověř Fastboot režim, kabel a USB port, zkontroluj Správce zařízení Windows a ovladače přiložené k oficiálnímu Mi Unlock. Neinstaluj neznámé driver packy."}
        return {"code": code or "NEZNÁMÝ", "title": "Nezařazená chyba Mi Unlock", "action": "Zachovej přesný chybový text a obrať se na oficiální podporu Xiaomi. Nezveřejňuj Mi ID, telefonní číslo, token ani přihlašovací údaje."}

    @staticmethod
    def python_status(which: Callable | None = None, runner: Callable | None = None) -> dict[str, str]:
        which = which or shutil.which
        runner = runner or subprocess.run
        candidate = which("python") or which("python3") or which("py")
        if not candidate:
            return {"path": "", "version": "Nenalezeno", "available": "no"}
        try:
            args = [candidate, "--version"]
            proc = runner(args, capture_output=True, text=True, timeout=8,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            version = (proc.stdout or proc.stderr or "").strip()
            return {"path": str(candidate), "version": version or "Neznámá verze", "available": "yes" if proc.returncode == 0 else "no"}
        except (OSError, subprocess.TimeoutExpired):
            return {"path": str(candidate), "version": "Nelze spustit", "available": "no"}

    @classmethod
    def validate_official_tool_path(cls, path: str | Path) -> Path:
        candidate = Path(path).expanduser().resolve()
        if not candidate.is_file() or candidate.suffix.casefold() != ".exe":
            raise XiaomiUnlockError("Vyber existující oficiální Mi Unlock .exe soubor.")
        if candidate.name.casefold() not in cls.MI_UNLOCK_EXE_NAMES:
            raise XiaomiUnlockError("Soubor nemá očekávaný název Mi Unlock programu. Zkontroluj stažení z webu Xiaomi.")
        return candidate

    def launch_official_tool(self, path: str | Path):
        executable = self.validate_official_tool_path(path)
        try:
            flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0) if os.name == "nt" else 0
            return self._popen([str(executable)], cwd=str(executable.parent), creationflags=flags)
        except OSError as exc:
            raise XiaomiUnlockError(f"Oficiální Mi Unlock nelze spustit: {exc}") from exc

    @classmethod
    def validate_miforge_cli_path(cls, path: str | Path) -> Path:
        candidate = Path(path).expanduser().resolve()
        if not candidate.is_file() or candidate.name.casefold() not in cls.MIFORGE_NAMES:
            raise XiaomiUnlockError("Vyber existující příkaz miunlock / miunlock.exe z vlastního Python venv.")
        return candidate

    def launch_miforge_cli(self, path: str | Path):
        executable = self.validate_miforge_cli_path(path)
        try:
            flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0) if os.name == "nt" else 0
            return self._popen([str(executable)], cwd=str(executable.parent), creationflags=flags)
        except OSError as exc:
            raise XiaomiUnlockError(f"MiForge CLI nelze spustit: {exc}") from exc
