# MAGISK, MAGISKSU, MAGISKBOOT A ZYGISK – český průvodce

Tento návod shrnuje veřejné funkce projektu Magisk a převádí instalační a servisní postupy do češtiny. Názvy menu a příkazů zůstávají v původním tvaru, aby je bylo možné dohledat.

## 1. Co tvoří Magisk

- **MagiskSU** – systém udělování root oprávnění aplikacím. Žádost se potvrzuje v aplikaci Magisk; oprávnění lze později odebrat.
- **Magisk Modules** – moduly rozšiřují nebo upravují chování systému. Často obsahují `module.prop`, `customize.sh`, `post-fs-data.sh`, `service.sh`, `boot-completed.sh`, `system.prop`, `sepolicy.rule` a další soubory.
- **MagiskBoot** – nástroj pro analýzu, rozbalení a opětovné složení Android boot image. Umí pracovat s ramdiskem CPIO, DTB a kompresními formáty.
- **Zygisk** – rozšíření Magisku, které umožňuje modulům načítat kód v procesech aplikací. Používej jen důvěryhodné moduly a ověř jejich kompatibilitu s verzí Magisku/Androidu.
- **Magisk app** – ovládací aplikace pro instalaci, aktualizaci, správu modulů a root oprávnění.

Oficiální repozitář a vydání:
- https://github.com/topjohnwu/Magisk
- https://github.com/topjohnwu/Magisk/releases
- Instalace: https://topjohnwu.github.io/Magisk/install.html
- OTA: https://topjohnwu.github.io/Magisk/ota.html
- Nástroje: https://topjohnwu.github.io/Magisk/tools.html

## 2. Příprava před rootováním

1. Přesně identifikuj model a codename telefonu.
2. Zjisti, zda zařízení používá `boot`, `init_boot`, `vendor_boot` nebo `recovery` pro ramdisk. Samotná verze Androidu nestačí.
3. Ověř oficiální firmware pro přesný build zařízení.
4. Ověř možnost odemknutí bootloaderu u výrobce. Unlock běžně smaže uživatelská data.
5. Zajisti původní obraz příslušného oddílu z firmware stejného buildu.
6. Nikdy nepoužívej patched image vytvořený pro jiné zařízení nebo jiný build.

## 3. Oficiální postup patchování obrazu

1. Nainstaluj oficiální Magisk APK z GitHub Releases.
2. Otevři Magisk a zkontroluj položku Ramdisk.
3. Připrav přesný stock obraz:
   - při ramdisku v bootu obvykle `boot.img`, `init_boot.img` nebo `vendor_boot.img`;
   - bez boot ramdisku se může používat `recovery.img`.
4. V aplikaci Magisk zvol Install → Select and Patch a vyber soubor obrazu.
5. Po dokončení přenes vytvořený `magisk_patched-*.img` do PC.
6. Před zápisem ověř, že obraz patří přesnému telefonu a správnému cílovému oddílu. Proveď zápis jen přes výrobcem podporovaný bootloader/Fastboot postup.
7. Po startu systému otevři Magisk a zkontroluj stav instalace.

**Upozornění:** Patchuj obraz na tom zařízení, na kterém jej chceš použít. Nepřenášej cizí patched image mezi telefony, ani když mají stejný název modelu.

## 4. Magisk Modules

### Instalace
1. Přečti README modulu, zdrojový repozitář, licenci, datum vydání a podporované verze.
2. Prohlédni `module.prop` a skripty.
3. V ACID FLASH použij APK/Module Inspector a zkontroluj hash i varování.
4. Přenes ZIP do telefonu, ale instalaci dokonči až v aplikaci Magisk → Modules → Install from storage.
5. Sleduj výpis instalace. Restartuj až po kontrole, že modul je kompatibilní.

### Vypnutí / odebrání
- Magisk používá stavové značky ve složce `/data/adb/modules/<module_id>/`.
- Značka `disable` vypne modul při dalším startu.
- Značka `remove` naplánuje odebrání modulu při dalším startu.
- ACID FLASH vytváří/odstraňuje pouze tyto značky po ověření root přístupu. Nesmaže modulovou složku ručně a nespouští cizí skripty.
- Pokud systém po modulu nenaběhne, postupuj podle oficiálního recovery/safe-mode postupu konkrétního Magisk buildu.

## 5. MagiskBoot – přehled schopností

MagiskBoot obsahuje tyto hlavní operace (přesná syntaxe se může mezi verzemi měnit; před použitím vždy zkontroluj `magiskboot --help`):

- `unpack` – rozbalení Android boot image na kernel, ramdisk, DTB a další sekce.
- `repack` – složení obrazu z rozbalených souborů a původního obrazu.
- `verify` – kontrola AVB 1.0 podpisu.
- `sign-avb1` – podpis AVB obrazu; použití cizího/obecného klíče není náhradou OEM release podpisu.
- `sign-chromeos` – podpis ChromeOS boot obrazu.
- `extract` – vytažení oddílu z `payload.bin`.
- `hexpatch` – nahrazení binárního vzoru.
- `cpio` – výpis, přidání, odstranění a úprava položek ramdisku.
- `dtb` – výpis a kontrola DTB/fstab uzlů.
- `split` – rozdělení kernelu a DTB v podporovaných formátech.
- komprese/dekomprese – podpora obvyklých formátů jako gzip, lz4, lzma, xz a bzip2.

Pravidla:
- Pracuj s kopií image, nikoli s originálem.
- Zaznamenej SHA-256 vstupu i výstupu.
- Neměň AVB/vbmeta příznaky bez znalosti řetězce důvěry, modelu a důsledků pro data.
- ACID FLASH nepodepisuje produkční firmware cizím klíčem a bez souhlasu uživatele nic neflashuje.

## 6. OTA aktualizace s Magiskem

Magisk dokumentuje postup pro A/B zařízení. Před použitím:
- ověř A/B sloty;
- vypni automatické aktualizace, abys mohl řídit pořadí;
- nepřepisuj ručně read-only oddíly `/system` a `/vendor`, jinak se může zneplatnit verifikační řetězec;
- podle oficiálního návodu obnov stock obrazy před OTA;
- po dokončení OTA, ale před restartem, lze v Magisku použít Install to Inactive Slot (After OTA);
- restartuj až přes obrazovku OTA.

Tento návod je primárně testovaný na Pixelech. U jiných OEM se postup liší.

## 7. Zygisk Next

Přiložený ZIP `Zygisk-Next-1.5.3-880-22a1bf5-release.zip` je instalovatelný Magisk modul, nikoli zdrojový kód celé Magisk/Zygisk větve. Obsahuje `module.prop`, instalační skripty a binární soubory pro více ABI.

README ZIP uvádí:
- Magisk minimálně `26402` a vypnutý vestavěný Zygisk;
- pro KernelSU minimálně `10940` a KernelSU Manager/ksud `11575`;
- nesmí běžet více root implementací současně.

ACID FLASH analyzuje ZIP a kompatibilitu, ale nepřebaluje ani nemodifikuje binární soubory Zygisk Next. Před instalací ověř aktuální licenci a pravidla distribuce upstream projektu.

## 8. SuperSU – historické a zařízení specifické nástroje

- `flyskywhy/install-supersu` podle README používá ADB instalaci SuperSU pro Allwinner A40i (ARMv7) a má konkrétní instalační/revert skripty. Není to univerzální root metoda pro moderní telefony.
- `khadas/supersu` je veřejný repozitář, ale odkazovaný README nebyl dostupný.
- SuperSU a Magisk nekombinuj jako dvě souběžné root implementace. Před migrací ověř způsob úplného odstranění původního řešení.

## 9. Nahrané soubory a jejich stav

- `Magisk-master.zip`: zdrojový archiv repozitáře Magisk; zahrnuje app, native nástroje, skripty, dokumentaci a GPLv3 licenci.
- `Zygisk-Next-1.5.3-880-22a1bf5-release.zip`: release modul, ne celý zdrojový strom.
- Soubor pojmenovaný `Magisk_scripts_module_installer.sh at master · topjohnwu_Magisk` je MHTML uložená webová stránka GitHubu (hlavička `From: Saved by Blink`), nikoli samostatný spustitelný `.sh` soubor. Příslušný upstream zdroj je `https://github.com/topjohnwu/Magisk/blob/master/scripts/module_installer.sh`.

## 10. ACID FLASH integrace

- Magisk Module ZIP Inspector – metadata, SHA-256 a heuristická kontrola skriptů.
- MagiskSU workspace – načtení stavu Magisku a modulů; zapnutí/vypnutí/odebrání přes stavové značky.
- Zygisk ZIP audit – ID, verze, ABI, minimální verze a hash.
- Rooting Workflow – příprava/patche image a kontrola oddílů.
- Boot Image / AVB – statická inspekce boot image a AVB metadat.

Změny root stavu vyžadují výslovný souhlas a autorizovaný ADB + MagiskSU root přístup.
