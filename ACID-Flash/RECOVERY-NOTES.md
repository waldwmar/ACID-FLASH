# ACID FLASH – recovery notes

Aktuální lokální vývojový kandidát: **0.50.0**, navazující na lokálně ověřený zdrojový kandidát 0.48.1. GitHub zápisy jsou pozastavené; všechny další změny zůstávají lokální.

- Základ: ověřený úplný zdroj 0.46.0.
- Porovnání s úplným projektem 0.36.0: 137/137 starších cest zůstává; žádná cesta z 0.36.0 nechybí ve 0.46.0.
- Historická evidence: zachováno 28 starších archivů a 21 SHA-256 sidecarů z COMPLETE GITHUB PACKAGE; neodpovídající checksumy jsou označeny, neopraveny potichu.
- Implementována doložená funkce Root Platform Manager pro Magisk, KernelSU a APatch.
- 0.47.2: přesun Windows USB PnP dotazu z hlavního Tkinter vlákna do background workeru; přidané načítání, chybový stav a regresní testy.
- 0.48.0: přidáno živé ADB Logcat sledování s filtry, omezeným bufferem, start/stop ovládáním a ukončením procesu při opuštění stránky; jednorázový Logcat snapshot byl přesunut na background worker.
- 0.48.0: přidán offline heuristický analyzátor Java crash / ANR / native crash / watchdog / OOM / permission-denial událostí s limity vstupu; doplněno 22 testů (8 monitor + 8 analyzátor + 6 UI).
- Základ 0.47.2: **689 passed, 76 subtests passed**; `python -m compileall -q .` prošel.
- Historická validace 0.48.0: **730 unittest testů**, `pytest`: **730 passed, 80 subtests passed**; `compileall` prošel.
- Přidáno 41 testů ve 0.48.0: 8 stream monitor, 9 Logcat analyzer, 9 Bugreport Inspector, 8 Bugreport comparison, 6 UI callbacks a 1 release metadata test.
- Xvfb smoke test: vykreslil Logcat stránku, otevřel Logcat report, Bugreport ZIP report i porovnání dvou Bugreportů; ukončení UI proběhlo čistě.
- 0.48.1: přidán ADB server status/start/restart, mDNS vyhledávání a TLS connect, zařízení-scoped forward/reverse TCP mapování; změny vyžadují explicitní potvrzení, kde dochází k přerušení spojení.
- 0.49.0: přidán Live Device Watch (`adb track-devices -l`) s řízeným ukončením procesu a detekcí neočekávaného konce streamu.
- 0.49.0: přidán Perfetto Recorder s 1–300s limitem, allowlistem kategorií, lokálním `.pftrace`, SHA-256, ochranou proti přepsání a pokusem o vzdálený úklid.
- 0.49.0: přidán read-only Batterystats checkin/charged capture a CSV/text export. Destruktivní `--reset` není dostupný.
- 0.49.0: přidáno QR Wireless Pairing pro Platform-Tools 37.0.3+ ve Windows samostatné konzoli; párovací údaje ACID FLASH nečte ani neukládá.
- 0.49.0: Bugreport Inspector nyní uvádí omezené důkazní úryvky pro ANR/deadlock, low-memory kills, procesní historii, wakelocky, thermal, network a broadcast vzory. Heuristiky nejsou potvrzením příčiny.
- 0.49.0 validace: **780 pytest testů a 94 subtestů**, unittest **780 testů**, `compileall` a Xvfb smoke test nové karty Správa zařízení prošly.

Původní archiv 0.47.0 se nepodařilo získat. Verze 0.47.1 je nová rekonstrukce na základě ověřeného 0.46.0 a doložené 0.47.0 specifikace, nikoli bitově obnovený původní archiv.

Windows EXE / Inno Setup build a testy na fyzickém Android zařízení zatím nebyly provedeny. GitHub `main` nebyl přepsán; podle pokynu uživatele jsou všechny další zápisy na GitHub pozastavené.

Podrobnosti 0.49.0: `docs/ANDROID_DIAGNOSTICS_0.49.0.md`. Podrobnosti obnovy: `docs/SOURCE_RECOVERY_MATRIX_2026-12-25_CS.md`, `docs/RECOVERY_AUDIT_2026-12-25_CS.md`, `docs/USB_DIAGNOSTICS.md`, `docs/LIVE_LOGCAT.md` a `docs/BUGREPORT_INSPECTOR.md`.

- 0.50.0: přidána karta Kontrola souborů pro APK/ZIP/PE/MSI/RAR/7z a skripty; SHA-256, binární AXML/manifest, oprávnění, DEX indicie, archive traversal/CRC, vnořené payloady a Windows Authenticode ověření bez spuštění cílového EXE.
- 0.50.0: přidán audit nově dodaných Apeaksoft, CROM, FRP_Bypass, GSF Login, Huawei AppGallery, DroidAide a Git souborů.
- 0.50.0: přidána karta Pokročilé mazání pro potvrzené `pm clear` a Fastboot `-w` po kontrole serial/unlocked; FRP, Google účet, Activation Lock a MDM zůstávají nedotčeny.
- 0.50.0: iOS Diagnostika podporuje úplnou obnovu lokálního IPSW přes `idevicerestore --erase --udid`; kontroluje BuildManifest.plist a vyžaduje potvrzovací frázi. Activation Lock ani Apple signing se neobchází.
- 0.50.0 validace: **802 pytest testů a 96 subtestů**, unittest **802 testů**, `compileall` a Xvfb smoke test obou nových karet prošly.
- Žádné dodané APK/EXE nebylo spuštěno; FRP/Activation Lock/MDM bypass ani licenční crack nebyly přidány.
