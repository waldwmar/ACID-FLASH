# Výzkum Android Root, Recovery a Termux – 25. 12. 2026

Tento dokument shrnuje veřejnou dokumentaci ověřenou při výzkumu ACID FLASH. Jde o technický podklad pro další vývoj, nikoli o tvrzení, že všechny uvedené nástroje jsou kompatibilní se všemi zařízeními.

## 1. Magisk

### Ověřené schopnosti
- MagiskSU: správa root přístupu aplikací.
- Magisk Modules: systemless modifikace přes adresáře modulů, metadata `module.prop`, instalační skripty, boot skripty, `system.prop` a pravidla SELinux.
- MagiskBoot: rozbalení, analýza, úprava a opětovné složení boot image; podpora běžných kompresních formátů.
- Zygisk: načítání modulů do procesů aplikací přes veřejné API.
- Patching boot/init_boot/vendor_boot/recovery podle skutečného umístění ramdisku.
- A/B OTA workflow: obnovení původních obrazů, instalace OTA a instalace Magisku do neaktivního slotu.

### Doporučené funkce ACID FLASH
1. Boot Image Inspector: rozpoznat typ obrazu, hlavičku, ramdisk, kompresi, AVB metadata a pravděpodobný cílový oddíl.
2. Magisk Patch Planner: zkontrolovat, zda uživatel vybral obraz z odpovídajícího firmware a zařízení; nikdy nenabízet obraz patchnutý pro jiný telefon.
3. OTA Slot Assistant: zjistit A/B stav, aktivní slot a připravit průvodce aktualizací. Před zápisem zobrazit přesný plán.
4. Module Static Audit: kontrolovat `module.prop`, `customize.sh`, `service.sh`, `post-fs-data.sh`, `action.sh`, ABI a požadavky na Magisk API. Skripty nespouštět při auditu.
5. Zygisk SDK Workspace: veřejné API hlavičky, NDK build šablona, ABI kontrola a ukázkový modul.

Poznámka: Magisk dokumentace výslovně vyžaduje odemčený bootloader a patchování obrazu získaného z firmware daného zařízení. Sdílený patched image z jiného zařízení je nebezpečný.

## 2. KernelSU a APatch

### KernelSU
- Root řešení vyžadující odemčený bootloader.
- Oficiální podpora se soustředí na GKI kernel 5.10+; konkrétní kompatibilita se ověřuje v Manageru.
- Podporuje moduly a WebUI modulu.
- Metamodule je potřebný pro moduly, které mění soubory v `/system`; ostatní funkce modulů mohou fungovat bez něj.

### APatch
- Kernel-based root řešení a systém APM modulů.
- KPM může běžet v kernel prostoru a má vyšší dopad na stabilitu a bezpečnost.
- Dokumentace rozlišuje Embed a Load; podle aktuálního KPM návodu není univerzální Install workflow implementován.
- SuperKey má mimořádně vysoká oprávnění a nesmí být ukládán do logů ani exportů.

### Doporučené funkce ACID FLASH
- Root Provider Capability Matrix: porovnat Magisk, KernelSU a APatch podle zařízení, kernelu, architektury a způsobu instalace.
- Metamodule Check: upozornit na chybějící metamodule pouze tehdy, když vybraný KernelSU modul upravuje `/system`.
- KPM Risk Inspector: zobrazit zdroj, architekturu, hash, kernel požadavky a způsob načtení; nikdy automaticky nenačítat KPM.
- Root Access Audit: vypsat aplikace s uděleným SU přístupem a umožnit revokaci po výslovném potvrzení.

## 3. TWRP a recovery build

### Build a údržba
- Základem je device tree a správný `BoardConfig.mk`, ne samotný manifest.
- Manifest určuje sadu projektů a revize, které se synchronizují nástrojem Repo.
- Výstupní obraz a jeho oddíl závisí na konkrétním zařízení: recovery, boot nebo vendor_boot.
- A/B, dynamické oddíly a fastbootd mění postup instalace; klasický bootloader fastboot nemusí umět zapisovat dynamické oddíly.
- Funkční testy recovery musí zahrnovat dotyk, ADB, zálohu/obnovu, sideload, šifrování /data, mount seznamy, OTG a správný reboot.

### Doporučené funkce ACID FLASH
1. TWRP Device Tree Validator: kontrola codename, BoardConfig, fstab, recovery fstab, device.mk a kompatibility větve.
2. Recovery Test Checklist: interaktivní testovací protokol po prvním bootu recovery.
3. Recovery Image Inspector: porovnání image typu a cílového oddílu s výpisem fastboot/getprop.
4. Fastbootd Router: rozpoznat dynamické oddíly a vyžadovat přechod do fastbootd, pokud je pro daný oddíl potřeba.
5. Repo Build Workspace: generovat opakovatelné `repo init`, `repo sync`, `lunch` a build příkazy z explicitně zadané větve a codename.

## 4. Termux

### Ověřené vlastnosti
- Termux je terminál a Linux prostředí; definice balíčků jsou v samostatném repozitáři termux-packages.
- Pluginy zahrnují API, Boot, Float, Styling, Tasker a Widget.
- Termux a jeho pluginy musí být instalovány ze stejného zdroje podpisu. Nemíchat APK z F-Droid, GitHub a jiných distribučních kanálů.
- Termux:Boot spouští uživatelské skripty při startu zařízení; Widget zpřístupňuje skripty na domovské obrazovce; Tasker integruje automatizace.
- Na novějších Android verzích mohou být dlouho běžící procesy ukončovány systémem kvůli limitům procesů a spotřebě CPU.

### Doporučené funkce ACID FLASH
1. Termux Source Signature Checker: porovnat podpisy instalovaných pluginů před aktualizací nebo instalací.
2. Package Repository Doctor: diagnostikovat nedostupné APT repozitáře a vypsat bezpečné opravy.
3. Termux:Boot Script Manager: kontrolovat skripty, oprávnění, shebang a syntaxi bez automatického spuštění.
4. ADB over Termux Wizard: kontrola Android verze, bezdrátového ADB párování, portu a stavu autorizace.
5. Termux Environment Export: export seznamu balíčků a uživatelských skriptů bez exportu tokenů a tajných klíčů.

## 5. Nejvyšší priorita pro další implementaci

| Priorita | Funkce | Důvod |
|---|---|---|
| P0 | Boot Image Inspector | Snižuje riziko zápisu obrazu do nesprávného oddílu |
| P0 | Fastbootd / Dynamic Partition Router | Zabraňuje použití bootloader fastboot tam, kde je nutný fastbootd |
| P1 | Root Provider Capability Matrix | Zamezí doporučení nekompatibilního root řešení |
| P1 | Module Static Audit | Kontrola rizikových skriptů a metadat bez jejich spuštění |
| P1 | Termux Signature Checker | Zamezí nekompatibilnímu mixu podpisů pluginů |
| P2 | TWRP Device Tree Validator | Zrychlí přípravu recovery buildů |
| P2 | Recovery Test Checklist | Zlepší ověřování neoficiálních recovery |

## 6. Primární zdroje

- Magisk – projekt a vydání: https://github.com/topjohnwu/Magisk
- Magisk – instalace: https://topjohnwu.github.io/Magisk/install.html
- Magisk – vývoj modulů: https://topjohnwu.github.io/Magisk/guides.html
- Magisk – nástroje: https://topjohnwu.github.io/Magisk/tools.html
- Magisk – OTA: https://topjohnwu.github.io/Magisk/ota.html
- Zygisk sample/API: https://github.com/topjohnwu/zygisk-module-sample
- KernelSU – FAQ: https://kernelsu.org/guide/faq.html
- KernelSU – moduly a WebUI: https://kernelsu.org/guide/module.html
- APatch – APM: https://apatch.dev/apm-guide
- APatch – KPM: https://apatch.dev/kpm-usage-guide
- TWRP – jak se stát maintainerem a testovací checklist: https://twrp.me/faq/OfficialMaintainer.html
- TWRP – oficiální web: https://twrp.me/
- Termux – instalace a podpisy: https://github.com/termux/termux-app
- Termux – balíčky: https://github.com/termux/termux-packages
- AOSP – fastbootd: https://source.android.com/docs/core/architecture/bootloader/fastbootd
- AOSP – dynamické oddíly: https://source.android.com/docs/core/ota/dynamic_partitions/implement

Dokument je výzkumný podklad. Verze, podporované Android API, kernel a device tree se mohou měnit; před implementací konkrétního zařízení je nutné ověřit jeho aktuální firmware a veřejnou dokumentaci.
