"""Allowlisted Android Settings intents opened through an authorized ADB device."""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from typing import Callable


class AndroidSettingsShortcutError(RuntimeError):
    pass


@dataclass(frozen=True)
class AndroidSettingsShortcut:
    key: str
    title: str
    action: str
    description: str
    requires_package: bool = False


class AndroidSettingsShortcuts:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    PACKAGE_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+\Z")
    SHORTCUTS = (
        AndroidSettingsShortcut("developer", "Možnosti pro vývojáře", "android.settings.APPLICATION_DEVELOPMENT_SETTINGS", "USB debugging, OEM unlocking a další vývojářské volby."),
        AndroidSettingsShortcut("apps", "Všechny aplikace", "android.settings.MANAGE_ALL_APPLICATIONS_SETTINGS", "Seznam instalovaných aplikací."),
        AndroidSettingsShortcut("app_details", "Detail aplikace", "android.settings.APPLICATION_DETAILS_SETTINGS", "Detail a správa konkrétní aplikace.", True),
        AndroidSettingsShortcut("app_permissions", "Oprávnění aplikace", "android.settings.APPLICATION_DETAILS_SETTINGS", "Oprávnění konkrétní aplikace; otevře její detail.", True),
        AndroidSettingsShortcut("usage_access", "Přístup k údajům o používání", "android.settings.USAGE_ACCESS_SETTINGS", "Zvláštní přístup Usage Access."),
        AndroidSettingsShortcut("overlay", "Zobrazovat přes ostatní aplikace", "android.settings.action.MANAGE_OVERLAY_PERMISSION", "Povolení překryvných oken; OEM může otevřít obecnou stránku."),
        AndroidSettingsShortcut("notifications", "Přístup k oznámením", "android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS", "Služby, které smějí číst oznámení."),
        AndroidSettingsShortcut("accessibility", "Usnadnění přístupu", "android.settings.ACCESSIBILITY_SETTINGS", "Služby usnadnění přístupu."),
        AndroidSettingsShortcut("battery", "Optimalizace baterie", "android.settings.IGNORE_BATTERY_OPTIMIZATION_SETTINGS", "Správa výjimek optimalizace baterie."),
        AndroidSettingsShortcut("storage", "Úložiště", "android.settings.INTERNAL_STORAGE_SETTINGS", "Informace a správa úložiště."),
        AndroidSettingsShortcut("security", "Zabezpečení", "android.settings.SECURITY_SETTINGS", "Zabezpečení, zámek obrazovky a biometrie podle OEM."),
        AndroidSettingsShortcut("location", "Poloha", "android.settings.LOCATION_SOURCE_SETTINGS", "Systémové nastavení polohy."),
        AndroidSettingsShortcut("wifi", "Wi-Fi", "android.settings.WIFI_SETTINGS", "Nastavení Wi-Fi."),
        AndroidSettingsShortcut("bluetooth", "Bluetooth", "android.settings.BLUETOOTH_SETTINGS", "Nastavení Bluetooth."),
        AndroidSettingsShortcut("network", "Síť a internet", "android.settings.WIRELESS_SETTINGS", "Mobilní síť a další síťové volby."),
        AndroidSettingsShortcut("vpn", "VPN", "android.settings.VPN_SETTINGS", "Správa VPN profilů."),
        AndroidSettingsShortcut("display", "Displej", "android.settings.DISPLAY_SETTINGS", "Jas, obnovovací frekvence a zobrazení."),
        AndroidSettingsShortcut("sound", "Zvuk", "android.settings.SOUND_SETTINGS", "Zvuky, hlasitost a vibrace."),
        AndroidSettingsShortcut("date", "Datum a čas", "android.settings.DATE_SETTINGS", "Datum, čas a časové pásmo."),
        AndroidSettingsShortcut("language", "Jazyk a vstup", "android.settings.LOCALE_SETTINGS", "Jazyk zařízení a související volby."),
        AndroidSettingsShortcut("default_apps", "Výchozí aplikace", "android.settings.MANAGE_DEFAULT_APPS_SETTINGS", "Výchozí prohlížeč, telefon, SMS a další aplikace."),
        AndroidSettingsShortcut("system", "Systém", "android.settings.SYSTEM_SETTINGS", "Obecná nastavení systému, pokud je OEM zpřístupňuje."),
    )
    BY_KEY = {item.key: item for item in SHORTCUTS}

    def __init__(self, adb_path: str | None, runner: Callable | None = None):
        self.adb_path = adb_path
        self._runner = runner or subprocess.run

    @classmethod
    def build_command(cls, adb_path: str | None, serial: str, key: str, package: str = "") -> list[str]:
        if not adb_path:
            raise AndroidSettingsShortcutError("ADB nebylo nalezeno.")
        serial = str(serial or "").strip()
        if not cls.SERIAL_RE.fullmatch(serial):
            raise AndroidSettingsShortcutError("Neplatné sériové číslo zařízení.")
        shortcut = cls.BY_KEY.get(str(key or ""))
        if not shortcut:
            raise AndroidSettingsShortcutError("Neznámá systémová zkratka. Použij pouze položky z katalogu.")
        command = [str(adb_path), "-s", serial, "shell", "am", "start", "-a", shortcut.action]
        if shortcut.requires_package:
            package = str(package or "").strip()
            if not cls.PACKAGE_RE.fullmatch(package):
                raise AndroidSettingsShortcutError("Zadej platné ID balíčku, například com.example.app.")
            command.extend(["-d", f"package:{package}"])
        elif package.strip():
            raise AndroidSettingsShortcutError("Tato systémová zkratka nepoužívá ID balíčku.")
        return command

    def open(self, serial: str, key: str, package: str = "") -> str:
        command = self.build_command(self.adb_path, serial, key, package)
        try:
            state = self._runner(
                [self.adb_path, "-s", serial, "get-state"], capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=15,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if state.returncode != 0 or (state.stdout or "").strip().casefold() != "device":
                raise AndroidSettingsShortcutError("Android zařízení není autorizováno nebo není online v ADB.")
            result = self._runner(
                command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=25,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise AndroidSettingsShortcutError("Android Settings neodpovědělo v časovém limitu.") from exc
        except OSError as exc:
            raise AndroidSettingsShortcutError(f"ADB nelze spustit: {exc}") from exc
        output = "\n".join(part.strip() for part in (result.stdout or "", result.stderr or "") if part and part.strip())
        if result.returncode != 0:
            raise AndroidSettingsShortcutError(output or "Android odmítl otevřít systémové nastavení. Některé stránky OEM skryvá nebo nepodporuje.")
        if "error:" in output.casefold() or "exception" in output.casefold():
            raise AndroidSettingsShortcutError(output)
        item = self.BY_KEY[key]
        return f"Odeslán požadavek na otevření: {item.title}\n{item.action}\n{output}".strip()
