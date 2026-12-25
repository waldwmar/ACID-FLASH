# ACID FLASH – audit obnovy zdrojového kódu

**Datum kontroly:** 25. 12. 2026  
**Ověřený zdrojový základ:** 0.46.0  
**Nově prověřený archiv:** `ACID-FLASH-main.zip` (GitHub snapshot 0.36.0)

## Výsledek

Nově nalezený `ACID-FLASH-main.zip` není novější zdrojový kód. Obsahuje 34 souborů celkem, z toho 29 souborů v `ACID-Flash/`, a metadata aplikace uvádějí 0.36.0. Neobsahuje `src/ui/app.py` ani rozsáhlou většinu core modulů a testů, které jsou v 0.46.0.

Ověřený archiv 0.46.0 zůstává bezpečným základem. Nebyla provedena změna verze aplikace ani přepsání projektu starším snapshotem.

## Ověření 0.46.0

- ZIP: `ACID-FLASH-LAST-VERIFIED-SOURCE-0.46.0.zip`
- Velikost: 575,583 bajtů
- ZIP souborových položek: 196
- ZIP CRC: bez chyby
- SHA-256: `6eb51eb43daa27c7e0be3ed6a8989ab95e15353c1ed3b1e53ef1889b0b42ea68`
- Testy: **670 passed, 76 subtests passed**
- `python -m compileall -q .`: úspěšně
- `src/__init__.py`: `__version__ = "0.46.0"`

Testy byly spuštěny v dostupném Linuxovém prostředí. Nejde o ověření Windows EXE/instalátoru ani o test fyzického zařízení.

## Porovnání nově nalezeného `ACID-FLASH-main.zip`

- 34 souborových položek v ZIPu; 29 projektových souborů v `ACID-Flash/`.
- Projektová metadata a installer jsou stále 0.36.0.
- Chybí `src/ui/app.py`.
- Obsahuje jen malý výběr core modulů a testů.
- Všechny jeho projektové cesty mají odpovídající soubor v 0.46.0; nepřináší žádný nový aplikační modul proti 0.46.0.
- Starší `test_release_metadata.py` má méně kontrol než jeho varianta v 0.46.0; starší verze kontroluje méně integračních funkcí.
- `SOURCE_ARCHIVES.md` v tomto snapshotu je inventář názvů, ne balík skutečných historických ZIP souborů.

## Srovnání s dříve nahranými zdrojovými archivy

Při předchozí kontrole aktivní konverzace byly porovnány archivy 0.32.0, 0.40.0, 0.41.0 a 0.45.0. Ověřený 0.46.0 zahrnoval jejich cesty a novější moduly. Nově nalezený snapshot 0.36.0 proto není náhradou za žádný z novějších archivů.

## Zjištění z GitHubu

- Aktuální `main` má commit `1a532eb2a8dc9fd141b5d6238b4702007e3cc703` a stále obsahuje jen neúplnou aplikaci. `main.py` importuje `src.ui.app`, ale soubor v tree není.
- Větev `recovery/latest-source-0.46.0` také neobsahuje `src/ui/app.py`; její název tedy neznamená, že byl zdroj 0.46.0 do GitHubu obnoven.
- Větev `maintenance/reconcile-2026-12-25` uchovává novější dokumentaci a upravené Windows CI, ale také neobsahuje kompletní aplikační zdroj.
- Commit `6ce4f3c1d755ee7ec6f5952715be507152e0cf3a` pouze změnil text `DOWNLOAD.md`, aby tvrdil, že lokálně existuje 0.47.0 se 199 soubory, 2,048,000 rozbalenými bajty a SHA-256 `08e13d0f7879a57f9117678dd3ebb7e2b015b80324df0b566ad0aeb1af8fd397`. Samotný archiv nebyl v GitHub tree ani v novém nahraném ZIPu, takže tato tvrzení nelze nezávisle ověřit.
- Workflow pro 0.48.0 očekává 200 souborů a SHA-256 `1f32a40b6bb1413ddc2b7efd17094dd8120cd373fb7b2e7943016352fa11c42c`, ale větev `upload/0.48.0` neobsahuje `chunks/0.48.0/part-*.b64`.
- GitHub Releases vrací prázdný seznam. Poslední kontrolovaný Windows Actions run `51703249372` skončil chybou.

## Pozdější technické podklady zachované v balíčku

Z GitHubu byly převzaty a připojeny:

- `ROOT_PROVIDER_MANAGER.md` – návrh jednotné správy Magisk / KernelSU / APatch.
- `ANDROID_ROOT_RECOVERY_TERMUX_RESEARCH_CS.md` – technický výzkum a implementační roadmapa Root / Recovery / Termux.

Tyto dokumenty jsou označené jako návrh/výzkum. Neprokazují, že odpovídající funkce jsou hotové v 0.46.0. Verze 0.46.0 už obsahuje samostatné moduly pro Magisk, TWRP, Termux, AIDL a GBL, ale plnou Root Platform Manager implementaci pro KernelSU/APatch nelze z dostupných zdrojů potvrdit.

## Rozhodnutí

1. Zachovat 0.46.0 jako ověřený aplikační základ.
2. Zachovat novější výzkumnou a návrhovou dokumentaci v tomto balíčku.
3. Nepřebírat staré `0.36.0` metadata, zkrácené testy ani staré importovací skripty.
4. Nevydávat 0.47.0 ani 0.48.0 bez skutečného zdrojového archivu a jeho ověření.
5. GitHub `main` nepřepisovat neúplným zdrojovým snapshotem.

## Zbývající blokace k plné nejnovější verzi

Pro ověření a začlenění všech případných změn 0.47.0 je stále potřeba samotný archiv 0.47.0, nikoli jen jeho název, hash v textu nebo GitHub README. Pokud se nepodaří dohledat, lze pozdější funkce z dokumentace samostatně implementovat a testovat, ale nesmějí být zpětně vydávány za obsah původního 0.47.0.


## Aktualizace po rekonstrukci 0.47.1

Následující výsledky doplňují původní audit. Původní 0.47.0 ZIP zůstává nedostupný, ale jeho doložená funkce Root Platform Manageru byla nově implementována na ověřeném základu 0.46.0. Aktuální kandidát aplikace je proto označen **0.47.1 reconstructed**, nikoli jako obnovený původní 0.47.0.

- Přidán `src/core/root_platform_manager.py`, testy `tests/test_root_platform_manager.py` a samostatná UI obrazovka Root Platform Manager pro Magisk, KernelSU a APatch.
- Verze aplikace a instalačních metadat je sjednocena na 0.47.1.
- Aktuální plná sada: **683 passed, 76 subtests passed**; `compileall` a přesný CI příkaz `python -m unittest discover -s tests -v` prošly.
- Nová Root Platform Manager UI obrazovka se úspěšně vykreslila v Tkinter/Xvfb smoke testu.
- Nalezený COMPLETE GITHUB PACKAGE obsahuje 137 souborů projektu 0.36.0 plus 28 historických archivů a 21 SHA-256 sidecarů. ZIP 0.36.0 i TAR.XZ obsahují shodných 137 souborů odpovídajících přesně projektovému stromu.
- Porovnání 0.36.0 → 0.46.0: 0 chybějících cest, 59 nových cest, 14 upravených a 123 identických souborů.
- Historická evidence je zachována. Jeden starý sidecar 0.9.1 neodpovídá svému ZIPu; sedm archivů nemá sidecar. Nic nebylo potichu opravováno.

**Stále neprovedeno:** Windows PyInstaller/Inno Setup build, instalace na Windows a ověření root příkazů na fyzickém Android zařízení. GitHub `main` nebyl přepsán. Kompletní matice je v `SOURCE_RECOVERY_MATRIX_2026-12-25_CS.md`.


## Aktualizace po verzi 0.47.2

Rekonstruovaný kandidát byl posunut na **0.47.2**. Verze navazuje na 0.47.1 a opravuje odezvu USB diagnostiky: Windows Plug-and-Play dotaz nyní běží mimo hlavní Tkinter vlákno ve stávající frontě úloh na pozadí. Přidáno bylo šest GUI regresních testů. `compileall`, `unittest` (689 testů), `pytest` (689 passed, 76 subtests) a Xvfb smoke test prošly.

Tato aktualizace nemění historické závěry o původním ZIPu 0.47.0 ani o neúplném GitHub `main`. Windows EXE/Inno Setup build a test na fyzickém Android zařízení nebyly provedeny. Podrobnější protokol verze 0.47.2 je v kořenovém `RECOVERY-NOTES.md` a vývojovém reportu mimo zdrojový archiv.


## Lokální vývoj 0.48.0 – 25. 12. 2026

Na základě 0.47.2 byl přidán živý ADB Logcat monitor. Sledování je serial-scoped, používá validovanou prioritu, aplikuje tag/text filtry lokálně, omezuje výstupní frontu na 5 000 řádků a ukončuje proces při Stop, navigaci mimo stránku nebo zavření aplikace. Jednorázový Logcat snapshot je nyní asynchronní. Doplněn offline heuristický analyzátor crash/ANR/native/OOM/watchdog/permission událostí s limity vstupu a 22 novými testy. GitHub upload je uživatelem pozastaven; změna zůstává pouze v lokálním zdrojovém stromu.


## Lokální vývoj 0.48.0 – stav po doplnění Bugreport compare

Verze 0.48.0 nyní obsahuje živý Logcat, offline heuristickou analýzu crash/ANR, offline Bugreport ZIP Inspector a porovnání dvou Bugreportů před/po. Porovnávač hlásí změny metadat a rozpoznaných počtů událostí, přidané/odebrané diagnostické sekce a upozorní na identitu zařízení, pokud se známý model/výrobce/codename liší. Ověření: `compileall`, **730 unittest testů**, `pytest` **730 passed / 80 subtests** a GUI smoke test v Xvfb. GitHub zápisy jsou pozastaveny; žádný nový commit ani upload této verze nebyl proveden. Windows build a fyzické Android testy zůstávají neprovedené.
