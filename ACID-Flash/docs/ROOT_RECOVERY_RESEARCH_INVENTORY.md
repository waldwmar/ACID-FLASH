# Audit nahraných referenčních souborů – Magisk / TWRP / Zygisk / SuperSU

Tento dokument zaznamenává, co bylo skutečně přiloženo v původním požadavku a co z toho lze bezpečně použít.

| Soubor | Obsah | Stav |
|---|---|---|
| `Magisk-master.zip` | 624 položek, zdrojový archiv Magisk: app, native, scripts, docs, build files, GPLv3 licence | Zdrojový kód k analýze; ACID FLASH přebírá jen nezávislé integrace a návody |
| `platform_manifest_twrp_aosp-twrp-12.1.zip` | 5 souborů, Repo manifest a README; AOSP revize `android-12.1.0_r4` | Manifest pro Android 12.1/TWRP 12.1, nikoli recovery image |
| `Zygisk-Next-1.5.3-880-22a1bf5-release.zip` | 102 položek, module.prop, instalační skripty, binární soubory pro ABI | Release modul; analyzován bez spouštění a bez redistribuce |
| `Magisk_scripts_module_installer.sh at master · topjohnwu_Magisk` | MHTML uložená stránka (`From: Saved by Blink`, `Snapshot-Content-Location` na GitHub blob) | Není to standalone shell skript; skutečný zdroj je upstream `scripts/module_installer.sh` |

## Závěry z repozitářů

- `topjohnwu/Magisk`: veřejný zdroj MagiskSU, Magisk Modules, MagiskBoot a Zygisk. V README je uvedena GPLv3 licence pro Magisk a submoduly.
- `minimal-manifest-twrp/platform_manifest_twrp_aosp`: přiložená větev je `twrp-12.1`; README uvádí build přes AOSP Repo, `repo sync`, `lunch twrp_<device>-eng` a cíl `recoveryimage`, `bootimage` nebo `vendorbootimage`. README větve uvádí, že FDE decryption není podporováno.
- `omnirom/android_bootable_recovery`: README odkazuje na TWRP compile guide; zjištěná větev v repozitáři je historická `android-9.0`.
- `Dr-TSNG/ZygiskNext`: README popisuje samostatnou implementaci Zygisk pro Magisk/KernelSU. Upozorňuje na minimální verze a vypnutí built-in Zygisk. Aktuální upstream README dále uvádí omezení úprav a redistribuce pro novější release řadu; ACID FLASH proto tento projekt nepřebaluje a neodvozuje licenci pro každé historické release bez samostatného ověření.
- `termux/termux-app`: Android terminál a userspace Linux environment. Pluginy musí být podepsány stejným klíčem/pocházet ze stejného zdroje.
- `termux/termux-packages`: receptury a patch soubory pro balíčky Termux.
- `termux/termux-api`: Android API dostupné ze skriptů; vyžaduje doprovodnou aplikaci stejného podpisového zdroje.
- `flyskywhy/install-supersu`: README popisuje ADB SuperSU instalaci pro Allwinner A40i; není to univerzální metoda.
- `khadas/supersu`: README cesta v daném repozitáři nebyla dostupná; integrace je pouze referenční.
- `source.android.com` AIDL/GBL/bootloader dokumentace je použita pro statický audit a preflight, ne pro automatické flashování.

## Zásady integrace ACID FLASH

1. Neznámé ZIP/Shell skripty se nespouštějí automaticky.
2. Instalace Magisk modulu se dokončuje v aplikaci Magisk po kontrole uživatelem.
3. Změny stavu modulů se provádějí přes omezené a ověřené Magisk marker soubory.
4. TWRP build skript je pouze generován; build a flash zůstávají samostatné operace.
5. Termux setup skript je pouze vygenerován/přenesen; nespouští se přes ADB.
6. AIDL/GBL audity jsou statické a nedokazují certifikaci ani plnou kompatibilitu hardwaru.
