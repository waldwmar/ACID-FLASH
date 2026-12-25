# TWRP a Android Recovery – český průvodce

## 1. Co TWRP nabízí

TWRP (Team Win Recovery Project) je vlastní recovery prostředí. Podle konkrétního zařízení a buildu může poskytovat:
- instalaci flashable ZIP balíčků;
- zálohování a obnovu vybraných oddílů (např. boot, vendor, data), pokud je daný oddíl podporován;
- wipe/reset a formátování oddílů;
- připojování oddílů (mount), práci se soubory a MTP;
- ADB sideload;
- vestavěný terminál;
- logy a diagnostiku recovery;
- dešifrování uživatelského úložiště, pouze pokud build podporuje konkrétní verzi šifrování;
- správu oddílů a práci s image soubory.

Ne všechny funkce jsou dostupné na každém zařízení. TWRP build musí odpovídat přesnému modelu a codename, rozložení oddílů, Android verzi, kernelu a šifrování.

Oficiální web a zařízení:
- https://twrp.me/
- https://twrp.me/Devices/
- Zdroj recovery: https://github.com/omnirom/android_bootable_recovery
- Manifest: https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp

## 2. Obsah přiloženého manifestu

Nahraný soubor `platform_manifest_twrp_aosp-twrp-12.1.zip` obsahuje:
- `README.md`;
- `default.xml`;
- `twrp-default.xml`;
- `remove-minimal.xml`.

Výchozí manifest připíná AOSP revizi `android-12.1.0_r4` a popisuje velký strom projektů. Větev je `twrp-12.1`. README výslovně upozorňuje, že FDE dešifrování v této větvi není podporováno. Manifest není recovery image a sám neurčuje, že existuje hotový build pro tvůj telefon.

## 3. Sestavení TWRP ze zdrojů

TWRP build se běžně připravuje v Linuxu. Na Windows použij samostatné Linux/WSL2 prostředí; tento projekt automaticky nestahuje stovky repozitářů ani nekompiluje TWRP.

Základní postup podle přiložené větve:
1. Připrav Linux build host s potřebnými nástroji AOSP/Repo, JDK a kompilátorem.
2. Zvol přesný branch manifestu a device tree pro codename.
3. Vytvoř pracovní adresář.
4. Inicializuj Repo:
   `repo init --depth=1 -u https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp.git -b twrp-12.1`
5. Synchronizuj zdroje:
   `repo sync`
6. V pracovním adresáři nastav:
   `export ALLOW_MISSING_DEPENDENCIES=true`
   `source build/envsetup.sh`
   `lunch twrp_<device>-eng`
7. Zvol cíl podle layoutu zařízení:
   - recovery partition: `mka recoveryimage`
   - boot ramdisk: `mka bootimage`
   - vendor_boot ramdisk: `mka vendorbootimage`
8. Zkontroluj výstupní obraz, SHA-256 a přesné umístění cílového oddílu.

ACID FLASH generuje tento skript z codename a targetu, ale nespouští ho a nezaručuje dostupnost device tree.

## 4. Výběr správného recovery obrazu

Před flashováním zkontroluj:
- codename, nikoli jen marketingový název;
- region, variantu a hardwarovou revizi;
- zda existuje samostatný `recovery` oddíl;
- zda recovery ramdisk není součástí `boot` nebo `vendor_boot`;
- A/B sloty a dynamické oddíly;
- Android verzi a kernel;
- verzi FBE/FDE šifrování a podporu dešifrování v konkrétním buildu.

Fastboot `getvar` může naznačit velikost oddílů. Nepotvrzuje však kompatibilitu recovery image. Obraz pro jiný codename může zařízení poškodit.

## 5. ADB Sideload

ADB sideload je vhodný pro flashable ZIP podporovaný recovery:
1. V TWRP zvol Advanced → ADB Sideload.
2. Připoj zařízení k PC.
3. Na PC použij `adb sideload package.zip`.
4. Počkej na konec přenosu a instalační výpis recovery.
5. Zkontroluj log a teprve poté restartuj.

Nezaměňuj ADB sideload za běžné kopírování souborů. Sideload předává balíček recovery instalačnímu mechanismu.

## 6. Záloha, wipe a obnova

- Zálohuj před změnou recovery, ROM, boot image nebo firmware.
- Ověř, že záloha skutečně zahrnuje potřebné oddíly a že je uložena mimo interní data telefonu.
- Wipe Data a Format Data nejsou totéž. Format Data může odstranit šifrovací metadata a všechna uživatelská data.
- Nepředpokládej, že záloha Data bude obnovitelná přes jinou ROM, jinou verzi Androidu nebo jiný recovery build.
- Nikdy nemaž oddíly `persist`, `modem`, `efs`, `metadata` a podobné bez přesného servisního postupu výrobce.

## 7. ACID FLASH integrace

- Manifest Inspector – čte default.xml a počítá zdrojové projekty.
- Build Planner – generuje device-specific `build_twrp.sh`.
- Fastboot Layout Inspector – kontroluje dostupnost recovery/boot/vendor_boot oddílů.
- Boot Image / AVB – analyzuje obraz před jeho použitím.
- Flash Queue – vyžaduje konkrétní cílový oddíl a potvrzení operátora.

Aplikace nespouští automaticky `repo sync`, build nebo flash. Tyto operace musí být samostatně spuštěny až po kontrole přesného device tree.
