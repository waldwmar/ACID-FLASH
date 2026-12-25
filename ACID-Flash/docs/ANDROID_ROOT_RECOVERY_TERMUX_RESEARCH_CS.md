# Výzkum Android Root, Recovery a Termux – 25. 12. 2026

Tento dokument zachovává pozdější technický výzkum z GitHubu jako podklad pro další vývoj ACID FLASH. Neznamená, že všechny popsané funkce jsou implementovány v aplikaci nebo kompatibilní se všemi zařízeními.

## 1. Magisk

### Ověřené schopnosti a oblasti práce
- MagiskSU spravuje root přístup aplikací.
- Magisk Modules používají systemless modifikace, metadata `module.prop`, instalační a boot skripty, `system.prop` a pravidla SELinux.
- MagiskBoot slouží k rozbalení, analýze, úpravě a opětovnému složení boot image.
- Zygisk poskytuje načítání modulů do procesů aplikací přes veřejné API.
- Patchování `boot`, `init_boot`, `vendor_boot` nebo `recovery` závisí na skutečném umístění ramdisku.
- A/B OTA workflow vyžaduje správné zacházení s původními obrazy, OTA a neaktivním slotem.

### Doporučené funkce ACID FLASH
1. Boot Image Inspector: rozpoznat typ obrazu, hlavičku, ramdisk, kompresi, AVB metadata a pravděpodobný cílový oddíl.
2. Magisk Patch Planner: ověřit, že obraz pochází z firmware pro konkrétní zařízení; nikdy nenabízet obraz patchnutý pro jiný telefon.
3. OTA Slot Assistant: zjistit A/B stav, aktivní slot a připravit plán s explicitním potvrzením před zápisem.
4. Module Static Audit: kontrolovat `module.prop`, skripty, ABI a požadavky na Magisk API; skripty při auditu nespouštět.
5. Zygisk SDK Workspace: veřejné API hlavičky, NDK šablona, ABI kontrola a ukázkový modul.

Poznámka: instalace Magisku obvykle vyžaduje odemčený bootloader a patchování obrazu získaného z firmware daného zařízení. Sdílený patched image z jiného zařízení je nebezpečný.

## 2. KernelSU a APatch

### KernelSU
- Root řešení vyžadující odemčený bootloader.
- Oficiální podpora se soustředí na GKI kernel 5.10+; konkrétní kompatibilita se ověřuje pro dané zařízení a kernel.
- Podporuje moduly a WebUI modulu.
- Metamodule je potřebný pro moduly, které mění soubory v `/system`; není automaticky nutný pro každý modul.

### APatch
- Kernel-based root řešení se systémem APM modulů.
- KPM může běžet v kernel prostoru a má vyšší dopad na stabilitu a bezpečnost.
- Dokumentace rozlišuje Embed a Load; podpora instalace závisí na aktuální verzi.
- SuperKey má mimořádně vysoká oprávnění a nesmí se ukládat do logů ani exportů.

### Doporučené funkce ACID FLASH
- Root Provider Capability Matrix pro porovnání Magisk, KernelSU a APatch podle zařízení, kernelu a architektury.
- Metamodule Check pouze tehdy, když vybraný KernelSU modul upravuje `/system`.
- KPM Risk Inspector pro zdroj, architekturu, hash, požadavky kernelu a režim načtení; nikdy automaticky nenačítat KPM.
- Root Access Audit s možností revokace až po výslovném potvrzení.

## 3. TWRP a recovery build

### Build a údržba
- Základem je device tree a správný `BoardConfig.mk`, ne samotný manifest.
- Manifest určuje sadu projektů a revize synchronizované nástrojem Repo.
- Výstupní obraz a jeho oddíl závisí na zařízení: recovery, boot nebo vendor_boot.
- A/B, dynamické oddíly a fastbootd mění postup instalace; klasický bootloader fastboot nemusí zapisovat dynamické oddíly.
- Testy recovery mají zahrnovat dotyk, ADB, zálohu/obnovu, sideload, šifrování `/data`, mount seznamy, OTG a správný reboot.

### Doporučené funkce ACID FLASH
1. TWRP Device Tree Validator pro codename, BoardConfig, fstab a kompatibilitu větve.
2. Recovery Test Checklist po prvním bootu recovery.
3. Recovery Image Inspector pro kontrolu image typu a cílového oddílu.
4. Fastbootd Router pro rozpoznání dynamických oddílů a potřebného režimu.
5. Repo Build Workspace pro opakovatelné příkazy `repo init`, `repo sync`, `lunch` a build.

## 4. Termux

### Ověřené vlastnosti
- Termux je terminál a Linux prostředí; definice balíčků jsou v samostatném repozitáři `termux-packages`.
- Pluginy zahrnují API, Boot, Float, Styling, Tasker a Widget.
- Termux a jeho pluginy musí být instalovány ze stejného zdroje podpisu. Nemíchat APK z F-Droid, GitHub a jiných distribučních kanálů.
- Termux:Boot spouští uživatelské skripty při startu; Widget zpřístupňuje skripty na domovské obrazovce; Tasker integruje automatizace.
- Na novějších Android verzích mohou být dlouho běžící procesy ukončovány systémem.

### Doporučené funkce ACID FLASH
1. Termux Source Signature Checker pro porovnání podpisů instalovaných pluginů.
2. Package Repository Doctor pro diagnostiku repozitářů.
3. Termux:Boot Script Manager pro kontrolu skriptů a oprávnění bez automatického spuštění.
4. ADB over Termux Wizard pro bezdrátové ADB párování, port a autorizaci.
5. Termux Environment Export bez exportu tokenů a tajných klíčů.

## 5. Priorita další implementace

| Priorita | Funkce | Důvod |
|---|---|---|
| P0 | Boot Image Inspector | Snižuje riziko zápisu obrazu do nesprávného oddílu |
| P0 | Fastbootd / Dynamic Partition Router | Rozlišuje bootloader fastboot a fastbootd |
| P1 | Root Provider Capability Matrix | Zamezí doporučení nekompatibilního root řešení |
| P1 | Module Static Audit | Kontrola rizikových skriptů bez spuštění |
| P1 | Termux Signature Checker | Zamezí mixu pluginů s různými podpisy |
| P2 | TWRP Device Tree Validator | Zrychlí přípravu recovery buildů |
| P2 | Recovery Test Checklist | Zlepší ověřování neoficiálních recovery |

## 6. Primární zdroje uvedené v původním výzkumu

- Magisk: https://github.com/topjohnwu/Magisk
- Magisk instalace: https://topjohnwu.github.io/Magisk/install.html
- Magisk vývoj modulů: https://topjohnwu.github.io/Magisk/guides.html
- Magisk nástroje: https://topjohnwu.github.io/Magisk/tools.html
- Magisk OTA: https://topjohnwu.github.io/Magisk/ota.html
- Zygisk sample/API: https://github.com/topjohnwu/zygisk-module-sample
- KernelSU FAQ: https://kernelsu.org/guide/faq.html
- KernelSU moduly: https://kernelsu.org/guide/module.html
- APatch APM: https://apatch.dev/apm-guide
- APatch KPM: https://apatch.dev/kpm-usage-guide
- TWRP maintainer checklist: https://twrp.me/faq/OfficialMaintainer.html
- TWRP: https://twrp.me/
- Termux: https://github.com/termux/termux-app
- Termux balíčky: https://github.com/termux/termux-packages
- AOSP fastbootd: https://source.android.com/docs/core/architecture/bootloader/fastbootd
- AOSP dynamické oddíly: https://source.android.com/docs/core/ota/dynamic_partitions/implement

Verze, Android API, kernel a device tree se mění. Před implementací konkrétního zařízení je nutné ověřit jeho aktuální firmware a veřejnou dokumentaci.

**Stav v tomto balíčku:** výzkumný a návrhový podklad z pozdější dokumentace GitHubu. Není to důkaz hotové implementace v ACID FLASH 0.46.0.
