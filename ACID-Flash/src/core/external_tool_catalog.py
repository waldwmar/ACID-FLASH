"""Catalogue of official and third-party Android/Xiaomi service tools.

This is a read-only reference registry. It never downloads, installs, launches,
submits credentials to, or invokes a listed provider. Trust labels describe the
source/review status, not a guarantee that a binary is safe.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class ExternalToolEntry:
    key: str
    name: str
    category: str
    trust: str
    platform: str
    source_url: str
    project_url: str
    license: str
    summary: str
    capabilities: tuple[str, ...]
    caveats: tuple[str, ...]
    integration: str


_ENTRIES = (
    ExternalToolEntry(
        key="xiaomi-community",
        name="Xiaomi Community – žádost o oprávnění",
        category="Oficiální Xiaomi",
        trust="OFICIÁLNÍ ZDROJ",
        platform="Android / Web",
        source_url="https://new.c.mi.com/cz/post/10115",
        project_url="https://new.c.mi.com/global/",
        license="Oficiální služba Xiaomi",
        summary="Oficiální komunitní kanál pro žádost o oprávnění k odemčení podporovaných zařízení HyperOS.",
        capabilities=("Žádost o oprávnění", "Stav účtu a schválení", "Pokyny pro HyperOS"),
        caveats=(
            "Schválení je na straně Xiaomi a závisí na aktuální politice, regionu účtu/zařízení a výsledku žádosti.",
            "Aplikace ACID FLASH nepřebírá ani nevyplňuje přihlašovací údaje Xiaomi.",
        ),
        integration="Přímý odkaz na oficiální stránku; žádost probíhá výhradně v Xiaomi Community.",
    ),
    ExternalToolEntry(
        key="mi-unlock-official",
        name="Mi Unlock – oficiální PC nástroj",
        category="Oficiální Xiaomi",
        trust="OFICIÁLNÍ ZDROJ",
        platform="Windows",
        source_url="https://en.miui.com/unlock/download_en.html",
        project_url="https://en.miui.com/unlock/download_en.html",
        license="Vlastnický software Xiaomi",
        summary="Oficiální Windows nástroj Xiaomi pro odemčení bootloaderu po splnění podmínek účtu a zařízení.",
        capabilities=("Mi Account přihlášení v klientu Xiaomi", "Fastboot zařízení", "Oficiální unlock flow"),
        caveats=(
            "Odemčení obvykle vymaže uživatelská data a snižuje bezpečnost zařízení.",
            "Použij pouze binární soubor stažený z oficiální domény Xiaomi.",
        ),
        integration="ACID FLASH může spustit lokálně vybraný klient; nečte jeho okno, heslo ani session.",
    ),
    ExternalToolEntry(
        key="miforge-miunlocktool",
        name="MiForge MiUnlockTool",
        category="Komunitní open-source",
        trust="VEŘEJNÝ ZDROJ – KOMUNITNÍ",
        platform="Windows / macOS / Linux / Termux",
        source_url="https://github.com/MiForge/MiUnlockTool",
        project_url="https://github.com/MiForge/MiUnlockTool",
        license="Apache-2.0 (metadata repozitáře)",
        summary="Python CLI pro získání Xiaomi serverem podepsané hodnoty encryptData(deviceToken). Není to lokální generátor oprávnění.",
        capabilities=("Fastboot deviceToken", "Požadavek na Xiaomi backend", "Oddělený CLI proces"),
        caveats=(
            "Dokumentace nástroje uvádí ukládání login session; přihlašovací údaje a session nesdílej.",
            "Xiaomi server stále kontroluje účet, oprávnění a povinnou čekací lhůtu.",
            "Veřejný zdrojový kód ani počet hvězdiček nejsou bezpečnostní audit ani záruka binárního souboru.",
        ),
        integration="Pouze volitelné externí spuštění uživatelem nainstalovaného CLI. Bez automatické instalace nebo předávání tokenů z ACID FLASH.",
    ),
    ExternalToolEntry(
        key="miforge-mitool",
        name="MiForge MiTool",
        category="Komunitní open-source",
        trust="VEŘEJNÝ ZDROJ – KOMUNITNÍ",
        platform="Windows / macOS / Linux / Termux",
        source_url="https://github.com/MiForge/MiTool",
        project_url="https://github.com/MiForge/MiTool",
        license="Apache-2.0 (repozitář uvádí licenční soubor)",
        summary="Python CLI pro Xiaomi workflow; repozitář uvádí bootloader unlock, flash fastboot ROM a další obslužné příkazy.",
        capabilities=("Xiaomi CLI", "Fastboot ROM workflow", "Termux podpora"),
        caveats=(
            "Může provádět destruktivní flash operace. Před použitím je nutná kontrola konkrétního příkazu a jeho cílů.",
            "Není oficiální software Xiaomi a neobchází serverové požadavky na oprávnění.",
        ),
        integration="Pouze odkaz na veřejný zdroj; ACID FLASH nástroj automaticky neinstaluje ani nespouští.",
    ),
    ExternalToolEntry(
        key="miforge-mitools-android",
        name="MiForge MiTools (Android aplikace)",
        category="Komunitní open-source",
        trust="VEŘEJNÝ ZDROJ – KOMUNITNÍ",
        platform="Android + USB/OTG",
        source_url="https://github.com/MiForge/MiTools",
        project_url="https://github.com/MiForge/MiTools",
        license="Licenci ověř v aktuálním repozitáři a vybraném releasu",
        summary="Android aplikace deklarovaná autorem pro Xiaomi bootloader workflow, fastboot ROM a Mi Assistant přes USB.",
        capabilities=("Android USB/OTG", "Fastboot ROM", "Mi Assistant mode"),
        caveats=(
            "ACID FLASH neinstaluje ani nepřebaluje cizí APK.",
            "Před instalací ověř release, zdroj, podpis APK a požadovaná oprávnění.",
        ),
        integration="Odkaz na veřejný zdrojový kód; bez přístupu k neveřejným komponentám aplikace.",
    ),
    ExternalToolEntry(
        key="termux-adb",
        name="nohajc/termux-adb",
        category="Komunitní open-source",
        trust="VEŘEJNÝ ZDROJ – ZVÝŠENÁ OPATRNOST",
        platform="Android / Termux",
        source_url="https://github.com/nohajc/termux-adb",
        project_url="https://github.com/nohajc/termux-adb",
        license="MIT (repozitář)",
        summary="Upravené ADB a Fastboot nástroje pro ovládání jednoho Android zařízení z jiného zařízení v Termuxu bez rootu.",
        capabilities=("ADB přes USB/OTG", "Fastboot přes USB/OTG", "Termux balíček"),
        caveats=(
            "Dodávaný install.sh přidává třetí APT repozitář, instaluje jeho veřejný GPG klíč, aktualizuje Termux a instaluje balíček.",
            "Nespouštěj vzdálený skript přímo přes curl | bash bez přečtení a ověření zdroje.",
        ),
        integration="Katalog a odkaz na skript; automatické spuštění nebo přidání APT repozitáře je vypnuté.",
    ),
    ExternalToolEntry(
        key="miuirom-mi-flash-unlock",
        name="MIUIROM – Mi Flash Unlock informace",
        category="Třetí strana / informační web",
        trust="NEOFICIÁLNÍ – NEOVĚŘENÝ MIRROR",
        platform="Web",
        source_url="https://miuirom.org/updates/mi-flash-unlock",
        project_url="https://miuirom.org/updates/mi-flash-unlock",
        license="Nezjištěno",
        summary="Třetí strana s návody a odkazy k Xiaomi nástrojům.",
        capabilities=("Informační stránka", "Odkazy na nástroje"),
        caveats=(
            "Není to oficiální doména Xiaomi.",
            "ACID FLASH nepoužívá zrcadlené EXE/ovladače; pro Mi Unlock vede na oficiální web Xiaomi.",
        ),
        integration="Pouze informační odkaz. Binární soubory se z tohoto webu nestahují.",
    ),
    ExternalToolEntry(
        key="instant-unlock-provider",
        name="MiBootloaderUnlock – placená instant unlock služba",
        category="Externí komerční služba",
        trust="NEOVĚŘENÁ SLUŽBA – NEDOPORUČENO PRO AUTOMATIZACI",
        platform="Web / vzdálená služba",
        source_url="https://mibootloaderunlock.com/",
        project_url="https://mibootloaderunlock.com/",
        license="Komerční služba třetí strany",
        summary="Provozovatel tvrdí, že nabízí vzdálené Xiaomi bootloader unlock služby a uvádí čas 15–25 minut. Toto tvrzení nebylo nezávisle ověřeno.",
        capabilities=("Provozovatelem inzerované remote unlock služby", "Placené služby"),
        caveats=(
            "Není to oficiální kanál Xiaomi. Web nabízí placený unlock i účet s přiděleným oprávněním.",
            "Nepředávej heslo Mi účtu, 2FA kód, session cookie, deviceToken, vzdálený přístup ani osobní údaje neověřenému poskytovateli.",
            "ACID FLASH službu nevolá, neodesílá požadavky, neautomatizuje formulář a nepomáhá obejít serverové kontroly.",
        ),
        integration="Tato stránka se nevolá z ACID FLASH; žádné API, remote-control, formulář ani unlock automatizace.",
    ),
    ExternalToolEntry(
        key="matvel-miunlockappproved",
        name="Matvel007/MiUnlockAppproved (uživatelem dodaný odkaz)",
        category="Neověřený / nedostupný zdroj",
        trust="NEDOSTUPNÝ – 404 PŘI KONTROLE",
        platform="Neznámá",
        source_url="https://github.com/Matvel007/MiUnlockAppproved",
        project_url="https://github.com/Matvel007/MiUnlockAppproved",
        license="Nezjištěno",
        summary="Zadaná adresa během kontroly nevrátila veřejný GitHub repozitář; může jít o překlep, smazaný nebo soukromý projekt.",
        capabilities=(),
        caveats=(
            "Obsah ani identitu projektu nelze ověřit. Žádný kód ani binární soubor nebyl stažen.",
            "Soukromý repozitář nebo neveřejné části nelze zkoumat bez výslovného přístupu a oprávnění.",
        ),
        integration="Neintegrováno. Záznam slouží pouze k vysvětlení, proč odkaz není aktivní nástroj.",
    ),
    ExternalToolEntry(
        key="python-downloads",
        name="Python – oficiální Windows downloads",
        category="Oficiální upstream runtime",
        trust="OFICIÁLNÍ ZDROJ",
        platform="Windows",
        source_url="https://www.python.org/downloads/windows/",
        project_url="https://www.python.org/downloads/",
        license="Python Software Foundation License",
        summary="Oficiální distribuce Pythonu potřebná pro některé komunitní CLI a lokální build ACID FLASH.",
        capabilities=("Python runtime", "Windows installer"),
        caveats=("Používej stabilní verzi odpovídající požadavku daného nástroje; verzi ověř v jeho pyproject.toml / dokumentaci."),
        integration="Odkaz na oficiální download; ACID FLASH nestahuje ani neinstaluje Python bez souhlasu.",
    ),
)


class ExternalToolCatalog:
    """Searchable local catalogue; it does not execute external entries."""

    def __init__(self, entries: Iterable[ExternalToolEntry] | None = None):
        self.entries = tuple(entries if entries is not None else _ENTRIES)
        keys = [entry.key for entry in self.entries]
        if len(keys) != len(set(keys)):
            raise ValueError("External tool catalogue contains duplicate keys.")

    def get(self, key: str) -> ExternalToolEntry:
        for entry in self.entries:
            if entry.key == key:
                return entry
        raise KeyError(key)

    def search(self, query: str = "", trust: str | None = None,
               category: str | None = None) -> list[ExternalToolEntry]:
        terms = [part.casefold() for part in str(query or "").split() if part]
        results: list[ExternalToolEntry] = []
        for entry in self.entries:
            if trust and entry.trust != trust:
                continue
            if category and entry.category != category:
                continue
            haystack = " ".join((
                entry.key, entry.name, entry.category, entry.trust, entry.platform,
                entry.summary, entry.license, *entry.capabilities, *entry.caveats,
            )).casefold()
            if all(term in haystack for term in terms):
                results.append(entry)
        return results

    @property
    def categories(self) -> tuple[str, ...]:
        return tuple(sorted({entry.category for entry in self.entries}, key=str.casefold))

    @property
    def trust_levels(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(entry.trust for entry in self.entries))
