# Changelog

## 0.55.0
- Rozšířeno Pokročilé servisní mazání o explicitně potvrzovaný Fastboot erase vybraných podporovaných oddílů s blokací FRP/ownership oddílů.
- Přidáno ovládání restartu autorizovaného Android zařízení do systému, recovery a bootloaderu.
- Přidáno otevření nativního Android nastavení účtů; změny účtů a autentizaci provádí vlastník přímo v systémovém UI.
- Zachován Fastboot flash, Fastboot -w, mazání dat aplikace a iOS erase/restore z předchozích verzí.
- Přidány testy nových servisních operací.

## 0.55.0
- Added live read-only ADB/Fastboot lock-evidence collection to Lock Service Center.
- Restricted collection to a fixed command allowlist; no generic `getvar all`, writes, resets, flashes, reboots or account operations.
- Added output redaction, timeouts, authorization attestation gate, documentation and tests.


## 0.53.0
- Added Lock Service Center for evidence-based FRP, Apple Activation Lock, MDM/Knox, finance, carrier/SIM and bootloader status diagnostics.
- Added authorization attestation and JSON service report export.
- Added official recovery guidance for account owners, OEMs, enterprise administrators and carriers.
- Explicitly excludes authentication bypass, MDM/Knox removal without administrator release, finance-lock defeat and credential circumvention.


## 0.52.0 – 2026-12-25
- Added timestamped Batterystats JSON snapshots with SHA-256 validation, same-device battery percentage trend analysis, percentage-point-per-hour intervals, GUI visualization and CSV export.
- Added three opt-in Perfetto profiles (UI Lag, CPU Scheduler, Graphics) filtered against categories reported by the selected Android device before recording.
- Added structured ANR timeline extraction from `am_anr` and `ANR in` evidence, including PID/reason/timestamp and exact-PID stack association in Bugreport Inspector.
- Added read-only ADB mDNS health summary for server metadata, backend, discovered TLS connect and pairing services.
- Added bounded, read-only local CLI version/help audit for Android platform and service tools.
- Fixed backward-compatible Perfetto UI rendering when a recording result does not expose optional category metadata; hardened Battery Trend input validation and older checkin row detection.
- Validation: 850 pytest/unittest tests passed, 96 subtests passed, compileall and Xvfb GUI section smoke passed. Physical device and Windows packaging verification remain separate.

## 0.51.0 – 2026-12-25
- Added Device Intelligence consolidated source-labelled diagnostics and JSON export.
- Added Firmware Lab orchestration for OTA/IMG inspection, SHA-256 and structured reports.
- Added USB Lab bounded ADB transfer test with SHA-256 validation and cleanup.
- Added Service Token Center using OS credential storage and existing Google OAuth refresh flow.
- Added documented provider adapter contract, conservative OEM unlock matrix, iOS Recovery Readiness and read-only MCP tool manifest.
- Preserved existing 0.50.0 functionality; no universal OEM/FRP/Activation Lock bypass claims.


## 0.50.0 – Statická kontrola servisních souborů a referenčních nástrojů

- Přidána karta **Nástroje → Kontrola souborů** pro APK, ZIP, PE/EXE, RAR, 7z a instalační skripty.
- Přidána read-only analýza Android binary XML manifestů bez povinného Android SDK.
- Přidány kontroly APK oprávnění, target SDK, sharedUserId, exportovaných komponent a Accessibility Service.
- Přidány statické DEX indicie pro token/IMEI, FRP/účet a erase/wipe řetězce; výstup je výslovně označen jako indicie, ne důkaz.
- Přidána kontrola ZIP CRC, traversal cest, duplicit, symlinků, kompresních poměrů a vnořených payloadů.
- Přidána statická PE architektura a detekce Authenticode tabulky; ve Windows se stav podpisu ověřuje přes `Get-AuthenticodeSignature` bez spuštění cílového EXE.
- Přidána karta **Pokročilé mazání**: explicitně potvrzené `pm clear` pro jednu aplikaci a Fastboot `-w` po ověření serial a unlocked stavu.
- iOS Diagnostika nově nabízí úplný erase/restore z lokálního IPSW přes `idevicerestore --erase --udid`; IPSW manifest se ověřuje před spuštěním, Apple signing a Activation Lock zůstávají v platnosti.
- Přidán audit všech nových referenčních souborů včetně Apeaksoft ZIPů, CROM, FRP_Bypass, GSF Login, Huawei AppGallery, DroidAide a Git instalátoru.
- Validace 0.50.0: 802 pytest/unittest testů, 96 subtestů, compileall a GUI smoke test prošly.
- Žádný dodaný APK/EXE nebyl spuštěn ani nainstalován. Žádné FRP/Activation Lock/MDM bypass nebo crack funkce nebyly přidány.

## 0.49.0 – ADB live monitoring, Perfetto, Batterystats and advanced Bugreport analysis

- Live Device Watch, Perfetto System Trace Recorder, read-only Batterystats History, QR Wireless Pairing and advanced Bugreport Analyzer.
- Background operations with bounded runtime, output limits and process cleanup.
- Validation: 780 pytest tests, 94 subtests, 780 unittest tests and GUI smoke test passed.
