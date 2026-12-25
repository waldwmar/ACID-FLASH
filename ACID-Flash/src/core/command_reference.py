"""Searchable ADB / Fastboot command reference in Czech."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CommandEntry:
    tool: str
    category: str
    command: str
    title: str
    explanation: str
    example: str = ""
    risk: str = "Čtení"


class CommandReference:
    def __init__(self) -> None:
        self.entries = [
            CommandEntry("ADB", "Připojení", "adb devices -l", "Seznam zařízení", "Vypíše připojená ADB zařízení, jejich stav a dostupná USB metadata."),
            CommandEntry("ADB", "Připojení", "adb start-server", "Spustit ADB server", "Spustí lokální ADB server na počítači."),
            CommandEntry("ADB", "Připojení", "adb kill-server", "Zastavit ADB server", "Ukončí lokální ADB server. Další ADB příkaz ho znovu spustí.", risk="Změna stavu PC"),
            CommandEntry("ADB", "Připojení", "adb -s SERIAL get-state", "Stav konkrétního zařízení", "Ověří stav vybraného sériového čísla; používej -s, pokud je připojeno více zařízení.", "adb -s R58M123456A get-state"),
            CommandEntry("ADB", "Informace", "adb -s SERIAL shell getprop", "Systémové vlastnosti", "Vypíše Android properties: výrobce, model, build, verzi Androidu, slot, šifrování a další."),
            CommandEntry("ADB", "Informace", "adb -s SERIAL shell getprop ro.build.fingerprint", "Build fingerprint", "Zobrazí přesný fingerprint sestavení ROM. Hodí se pro výběr odpovídajícího firmware."),
            CommandEntry("ADB", "Aplikace", "adb -s SERIAL shell pm list packages -3", "Uživatelské aplikace", "Vypíše balíčky instalované uživatelem. Bez -3 lze vypsat i systémové balíčky."),
            CommandEntry("ADB", "Aplikace", "adb -s SERIAL install -r APP.apk", "Instalovat / aktualizovat APK", "Nainstaluje APK. Parametr -r zachová existující data aplikace při aktualizaci." , risk="Změna zařízení"),
            CommandEntry("ADB", "Aplikace", "adb -s SERIAL install-multiple -r BASE.apk SPLIT.apk", "Instalovat split APK", "Nainstaluje base APK spolu s odpovídajícími split APK soubory v jedné transakci.", risk="Změna zařízení"),
            CommandEntry("ADB", "Aplikace", "adb -s SERIAL uninstall PACKAGE", "Odinstalovat aplikaci", "Odinstaluje balíček pro aktuálního uživatele. Může odstranit jeho data.", risk="Destruktivní"),
            CommandEntry("ADB", "Aplikace", "adb -s SERIAL shell pm grant PACKAGE PERMISSION", "Udělit oprávnění", "Uděluje runtime oprávnění, které balíček deklaruje a Android dovoluje ručně grantovat.", risk="Změna oprávnění"),
            CommandEntry("ADB", "Aplikace", "adb -s SERIAL shell pm revoke PACKAGE PERMISSION", "Odebrat oprávnění", "Odebere runtime oprávnění aplikace. Některé systémové oprávnění nelze tímto způsobem měnit.", risk="Změna oprávnění"),
            CommandEntry("ADB", "Aplikace", "adb -s SERIAL shell am force-stop PACKAGE", "Vynutit ukončení aplikace", "Ukončí procesy zadaného balíčku. Neodinstaluje aplikaci ani nemaže její data.", risk="Změna zařízení"),
            CommandEntry("ADB", "Soubory", "adb -s SERIAL push LOCAL_PATH REMOTE_PATH", "Nahrát soubor", "Zkopíruje soubor nebo složku z počítače do dostupné cesty Androidu.", risk="Zápis souboru"),
            CommandEntry("ADB", "Soubory", "adb -s SERIAL pull REMOTE_PATH LOCAL_PATH", "Stáhnout soubor", "Zkopíruje soubor nebo složku z telefonu do počítače."),
            CommandEntry("ADB", "Diagnostika", "adb -s SERIAL logcat -d", "Export logcatu", "Vypíše aktuální kruhový systémový log a ukončí čtení."),
            CommandEntry("ADB", "Diagnostika", "adb -s SERIAL bugreport report.zip", "Vytvořit bugreport", "Vygeneruje diagnostický archiv Androidu. Může obsahovat osobní a síťové údaje." , risk="Soubor může obsahovat citlivá data"),
            CommandEntry("ADB", "Displej", "adb -s SERIAL shell screencap -p /sdcard/screen.png", "Snímek obrazovky", "Uloží PNG screenshot do sdíleného úložiště telefonu.", risk="Vytvoření souboru"),
            CommandEntry("ADB", "Displej", "adb -s SERIAL shell screenrecord /sdcard/screen.mp4", "Nahrávání obrazovky", "Spustí nahrávání obrazovky do MP4. Zastaví se Ctrl+C nebo limitem systému.", risk="Vytvoření souboru"),
            CommandEntry("ADB", "Restart", "adb -s SERIAL reboot", "Restartovat Android", "Restartuje vybrané zařízení do běžného systému.", risk="Restart zařízení"),
            CommandEntry("ADB", "Restart", "adb -s SERIAL reboot bootloader", "Restart do bootloaderu", "Restartuje telefon do bootloader/Fastboot režimu, pokud ho zařízení podporuje.", risk="Restart zařízení"),
            CommandEntry("ADB", "Restart", "adb -s SERIAL reboot recovery", "Restart do Recovery", "Restartuje telefon do Recovery prostředí.", risk="Restart zařízení"),
            CommandEntry("Fastboot", "Připojení", "fastboot devices -l", "Seznam Fastboot zařízení", "Vypíše připojená zařízení v bootloader/Fastboot režimu."),
            CommandEntry("Fastboot", "Informace", "fastboot -s SERIAL getvar all", "Všechny Fastboot proměnné", "Načte proměnné bootloaderu. Výstup se liší podle výrobce a může obsahovat sériové identifikátory."),
            CommandEntry("Fastboot", "Informace", "fastboot -s SERIAL getvar current-slot", "Aktivní A/B slot", "Zjistí právě aktivní systémový slot a/b na A/B zařízení."),
            CommandEntry("Fastboot", "Bootloader", "fastboot -s SERIAL flashing get_unlock_ability", "Ověřit možnost odemčení", "Zjišťuje, zda bootloader dovoluje standardní odemčení. Ne všechny OEM implementace příkaz podporují."),
            CommandEntry("Fastboot", "Bootloader", "fastboot -s SERIAL flashing unlock", "Odemknout bootloader", "Požádá bootloader o odemčení. Telefon vyžaduje fyzické potvrzení a provede factory reset.", risk="Destruktivní – smaže data"),
            CommandEntry("Fastboot", "Bootloader", "fastboot -s SERIAL oem unlock", "Starší OEM unlock", "Legacy příkaz na starších modelech. Používej jen tehdy, když ho dokumentuje výrobce.", risk="Destruktivní – může smazat data"),
            CommandEntry("Fastboot", "Firmware", "fastboot -s SERIAL flash PARTITION IMAGE.img", "Flash oddílu", "Zapíše obraz do zadaného oddílu. Nesprávný obraz nebo slot může způsobit nefunkčnost zařízení.", risk="Destruktivní – zápis firmware"),
            CommandEntry("Fastboot", "Firmware", "fastboot -s SERIAL boot IMAGE.img", "Dočasně spustit obraz", "Nahraje a spustí bootovací obraz bez trvalého zápisu do oddílu, pokud to bootloader podporuje." , risk="Dočasné spuštění"),
            CommandEntry("Fastboot", "Firmware", "fastboot -s SERIAL erase PARTITION", "Vymazat oddíl", "Vymaže obsah vybraného oddílu. Nevratné bez odpovídajícího firmware.", risk="Destruktivní – vymazání oddílu"),
            CommandEntry("Fastboot", "Sloty", "fastboot -s SERIAL set_active a", "Nastavit slot A", "Nastaví slot A jako aktivní na A/B zařízení. Nesprávný slot může bránit startu.", risk="Změna boot konfigurace"),
            CommandEntry("Fastboot", "Sloty", "fastboot -s SERIAL set_active b", "Nastavit slot B", "Nastaví slot B jako aktivní na A/B zařízení. Nesprávný slot může bránit startu.", risk="Změna boot konfigurace"),
            CommandEntry("Fastboot", "Restart", "fastboot -s SERIAL reboot", "Restartovat Android", "Restartuje zařízení z Fastboot do systému.", risk="Restart zařízení"),
            CommandEntry("Fastboot", "Restart", "fastboot -s SERIAL reboot fastboot", "Restart do FastbootD", "Přepne zařízení do userspace FastbootD pro práci s dynamickými oddíly.", risk="Restart zařízení"),
            CommandEntry("Fastboot", "Restart", "fastboot -s SERIAL reboot recovery", "Restart do Recovery", "Restartuje zařízení do Recovery režimu.", risk="Restart zařízení"),
        ]

    def search(self, query: str = "", tool: str = "Vše", category: str = "Vše") -> list[CommandEntry]:
        q = str(query or "").strip().casefold()
        items = self.entries
        if tool and tool != "Vše":
            items = [item for item in items if item.tool == tool]
        if category and category != "Vše":
            items = [item for item in items if item.category == category]
        if q:
            items = [item for item in items if q in " ".join((item.command, item.title, item.explanation, item.example, item.risk)).casefold()]
        return items

    def categories(self, tool: str = "Vše") -> list[str]:
        items = self.entries if tool == "Vše" else [item for item in self.entries if item.tool == tool]
        return sorted({item.category for item in items})
