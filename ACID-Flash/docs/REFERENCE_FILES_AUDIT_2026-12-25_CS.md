# Audit dodaných servisních souborů – 25. 12. 2026

Tento report shrnuje statickou kontrolu souborů dodaných pro ACID FLASH. Nebyly spuštěny žádné APK/EXE, nebyly instalovány ovladače a nebyly provedeny servisní operace na zařízení. SHA-256 identifikuje konkrétní lokální soubor, ale sám nepotvrzuje jeho původ ani bezpečnost.

## Nově dodané soubory

| Soubor | Přímé zjištění | Bezpečné použití v ACID FLASH |
|---|---|---|
| `apeaksoft-android-toolkit-crack-with-license-key-latest.zip` | 52 189 B, 7 položek, pouze metadata, obrázky, SQLite a torrent; žádný instalační payload. SHA-256 `1be2e4fba8852946d421f6cebf224190d2f913e6dc64dccf4bfcece56e870393`. | Evidovat jako neověřený archiv, ne jako funkční software. Oficiální Apeaksoft web je samostatný zdroj; tento ZIP není ověřený instalátor. |
| `apeaksoft-i-phone-eraser-full-crack-latest.zip` | 68 287 B, 7 položek, pouze metadata, obrázky a torrent; žádný instalační payload. SHA-256 `d0e54bcc52041342f989ee7e1da85caa7ca44eba9c764299b15628bab6f32a80`. | Neintegrovat crack. Pro autorizované mazání iOS použít oficiální Apple restore/erase postup. |
| `Back-Button-No-root_v1.13_Romstage.com_.apk` | Package `com.appspot.app58us.backkey`, verze 1.13, min/target SDK 16, overlay permission a Accessibility Service `BackkeyService`; podepisující certifikát uvádí Ogawa Atsushi. SHA-256 `a556fea135f82b0911d5ef52888c2ccd226a96cccec3f14e0b4fdaeb31f4b1a7`. | Inspirace pro navigační a Accessibility diagnostiku. Starý target SDK a přístupnost vyžadují zvláštní opatrnost. |
| `com.huawei.appmarket.2611031417.apk` | Package `com.huawei.appmarket`, verze 16.9.1.300, min SDK 21, target 34, 148 deklarovaných oprávnění, certifikát s identitou Huawei. SHA-256 `db5cf0ffbfbb2b7ab8890d5cc3312caae8595f9df7aa44f41d7a7895069baeeb`. | Pouze Huawei ekosystém/kompatibilita. Oprávnění jako WRITE_SECURE_SETTINGS a privilegované package-management deklarace nejsou pro běžnou aplikaci dostupná. |
| `com.google.android.gsf.login_4.4.2-979340-19_minAPI8(nodpi)_apkmirror.com.apk` | Package `com.google.android.gsf.login`, verze 4.4.2-979340, min SDK 8, target 17, shared UID `com.google.uid.shared`, 50 oprávnění včetně účtových a systémových. SHA-256 `824e2877a71057a28952cef6f09fca6e0f22a9238878c5ac8d680cdaccb85b28`. | Historický systémový komponent; neinstalovat jako běžný APK ani nepoužívat jako FRP řešení. Vyžaduje odpovídající systémový kontext a podpis. |
| `CROM_Serviceunlock_v1.0.4.apk` | Package `com.sec.android.app.kwb`, verze 1.0.4, min/target SDK 19, shared UID `android.uid.system`, Samsung certifikát. DEX obsahuje indicie `CMD_UNLOCK`, IMEI a token request/verification. SHA-256 `97bf1f09b5851ade337f15f84b13112cc467da3c6dd5661e2c33c3cf864a0282`. | Považovat za historický systémový/service komponent, nikoli univerzální odemykač. Žádné automatické generování nebo odesílání servisních tokenů. |
| `Development-setting.apk` | Package `com.android.development_settings`, min SDK 14, target 19, `hasCode=false`, bez vlastního DEX kódu. SHA-256 `0c26b4268180fbe0d695cfb2a4627b698e0b29914f88db3ac43627c61400b746`. | Historická zkratka do Android Developer Settings. ACID FLASH má vlastní allowlist systémových zkratek; tento APK se nebundluje. |
| `droidaide.exe` | PE x86, 2 209 632 B, Authenticode certifikační tabulka přítomna; certifikační subjekt KeysUn Software Co., Ltd. SHA-256 `b74769c02fd3ea975dd87c54f2b82c3df0f0701d5999b3ccac62f761c3843f71`. | Podpis není kryptograficky ověřen. Neinstalovat ani nespouštět bez ověření původu a platnosti podpisu. |
| `FRP_Bypass.apk` | Package `com.rootjunky.frpbypass`, verze 1.0, min SDK 15, target 23, bez deklarovaných runtime oprávnění; název a balíček indikují FRP bypass zaměření. SHA-256 `091f2843337ad47c55703d133dd83e6670d167f5e5a46a026639d39bb2cb6364`. | Archivní reference pouze. Žádná implementace bypassu. Nabídnout detekci FRP a oficiální obnovu účtu / servisní ověření vlastnictví. |
| `Git-2.56.1.2-64-bit.exe` | PE x86-64, 75 244 576 B, Authenticode certifikační tabulka přítomna; řetězec uvádí Johannes Schindelin a Microsoft Code Signing CA. SHA-256 `4666c08263a3d9e2b2631cc27a4b4b4fac67ce9815470b8fe10219dc09bd8b1f`. | Kandidát pro Windows build prostředí; před instalací ověřit Authenticode a získat instalátor z oficiálního Git for Windows zdroje. |

## Dříve dodané referenční nástroje

| Soubor / skupina | Statický stav | Rozhodnutí |
|---|---|---|
| `Rescue_and_Smart_Assistant_v6.9.3.7.zip` | ZIP obsahuje jeden vnořený 210,9 MB EXE instalátor. | Lenovo/Motorola rescue workflow jako externí reference; neprovádět automatickou instalaci ani spouštění. |
| `MiFlash2020-3-14-0.rar` | RAR signatura; obsah nebyl rozbalen, protože není k dispozici ověřený RAR nástroj. | Xiaomi firmware workflow zůstává modelově specifické; používat oficiální MiFlash zdroj a ověřené ROM. |
| `Magisk-master.zip` | Zdrojový ZIP Magisk; obsahuje build a instalační skripty. | Použít pro dokumentaci a kompatibilitu Magisk, ne kopírovat neověřené binárky do aplikace. |
| `Zygisk-Next-1.5.3-880-22a1bf5-release.zip` | Magisk modul se skripty, binárkami pro různé ABI a SHA sidecary. | Statická kontrola modulu; instalaci ponechat samostatnému potvrzenému workflow. |
| `platform_manifest_twrp_aosp-twrp-12.1.zip` | Manifesty TWRP/AOSP, nikoli hotový recovery image. | Použít pro závislosti a build referenci, ne jako flashovatelný recovery. |
| `platform-tools-latest-windows.zip` | Obsahuje adb.exe, fastboot.exe a pomocné nástroje. | Kandidát pro Platform-Tools manager; ověřovat release/hash z Android Developers. |
| `UniversalAdbDriver-master.zip`, `Minimal_ADB_Fastboot_v1.4.3.zip`, `UsbDk-master.zip` | Ovladače/zdrojové kódy a starší instalační balíčky; některé skripty mění systém nebo stahují další obsah. | Driver preflight, podpis, kompatibilita Windows a rollback. Žádná tichá instalace. |
| `busybox-1.36.1.0.zip` | Android ELF shared libraries pro několik ABI, nikoli Windows CLI. | ABI inspekce; ověřit původ a podpis před nasazením. |
| `vipboot-master.zip` | Zdrojový kód VIP1113 boot helperu a web server konfigurace. | Oddělená embedded/Linux reference, ne obecný Android unlock modul. |
| `Magisk_scripts_module_installer.sh at master · topjohnwu_Magisk` | Browser-saved HTML/Web Archive, nikoli spustitelný shell skript. | Pouze dokumentační reference; pro instalaci modulu používat samostatný ZIP a statickou kontrolu. |
| `DongleManager.7z` | 7-Zip signatura; obsah nebyl rozbalen. | Neznámý servisní dongle software; žádné spuštění. |
| `install_octoplus_FRP_3.1.1.2.exe` | PE x86 instalátor, Authenticode tabulka nebyla staticky nalezena. | Read-only USB diagnostika; žádné FRP bypass operace. |
| `Impactor-windows-arm64-setup.exe` | NSIS bootstrapper PE x86; cílová architektura balíčku není z názvu ověřena. | iOS sideloading reference; Apple signing/provisioning se nepřeskakuje. |
| `h2testw.exe` | PE x86. | Samostatný test úložiště; nesouvisí s odemykáním telefonu. |
| `Dr.Fone v5.3.14.1090 (Premium).apk` | Velký APK s deklarovanými instalačními, logovacími a storage oprávněními; DEX obsahuje transfer/recovery/FRP textové indicie. | Inspirovat bezpečnou zálohu dostupných dat; ne slibovat privátní app-data recovery, dešifrování ani FRP bypass. |
| `Device Policy 172.40.5.apk` | Google Android Device Policy, min SDK 32, target 37, rozsáhlá privilegovaná oprávnění. | Pouze skutečně enrolled Android Enterprise; neodstraňovat MDM z cizích/unmanaged zařízení. |
| `Hidden Settings v1.8.4.apk`, `an1store.apk`, `aptoide.apk`, Uptodown installer | APK s deklaracemi overlay, package install, storage nebo package query podle konkrétní aplikace. | Použít pouze jako referenci; ACID FLASH má vlastní allowlist zkratek a APK Manager. |
| `androidide-v2.7.1-beta-arm64-v8a.apk` | Android IDE pro ARM64, manifest obsahuje MANAGE_EXTERNAL_STORAGE, READ_LOGS, DUMP a WRITE_SECURE_SETTINGS. | Inspirace pro SDK/CLI; neudělovat tato oprávnění automaticky. |
| `com.devwithzachary.completelinuxinstaller_17.apk` | PRoot Linux installer s native PRoot knihovnami. | Inspirace pro Termux/PRoot workspace; žádné privilegované root tvrzení. |

## Inventář souborů

Strojově čitelný inventář všech 33 dodaných referenčních souborů (typ, SHA-256, APK metadata, PE metadata a nálezové kódy) je v `ACID-FLASH-v0.50.0-REFERENCE-FILE-INVENTORY.csv` přiloženém ve vývojovém balíčku.

## Co se přidalo do ACID FLASH

- Nová karta **Nástroje → Kontrola souborů**.
- Read-only inspekce APK, ZIP, PE, RAR, 7z a skriptů.
- SHA-256, metadata APK, oprávnění, AXML, DEX textové indicie, archive traversal, CRC, nested payloads, PE architecture a signature-table metadata.
- Export čitelného lokálního reportu.

## Co se záměrně neimplementuje

FRP/Google Account bypass, Apple Activation Lock bypass, MDM/Knox/finance lock removal, token forgery, identity rewriting, licence cracking, credential/session theft a neautorizované wipe/unlock operace. Bezpečné alternativy jsou stavová diagnostika, oficiální account recovery, autorizované enterprise deprovisioning a vendor-supported restore.
