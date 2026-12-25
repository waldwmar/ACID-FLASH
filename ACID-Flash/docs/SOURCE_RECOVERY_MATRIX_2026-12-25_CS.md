# ACID FLASH – matice obnovy zdrojů a historie archivů

**Datum:** 25. 12. 2026  
**Aktuální lokální vývojová verze:** 0.48.0 (základ 0.47.2; GitHub upload pozastaven)  
**Základ:** ověřený kompletní zdroj 0.46.0

## 1. Co bylo nalezeno v COMPLETE GITHUB PACKAGE

Tři nahrané soubory `ACID-FLASH-COMPLETE-GITHUB-PACKAGE.zip`, `...-1.zip` a `...-2.zip` jsou bajtově totožné:

- SHA-256: `be42b4119f7b6ebff876ac5e506b1ad7c9f9de0f7e686248483573cd79e21edb`
- Velikost: 5,216,548 bajtů
- ZIP položek: 188 souborů; CRC kontrola prošla
- `project/`: 137 souborů skutečného projektu 0.36.0
- `source-archives/`: 49 souborů, tedy 28 historických archivů (`.zip` / `.tar.xz`) a 21 SHA-256 sidecarů
- Zbývající 2 soubory: importovací skript a instrukce k importu

`ACID-Flash-v0.36.0-source.zip` uvnitř má 137 souborů a SHA-256 `d040a6d7a816fa3b895e0c533cbd959833e28cb25b8d18743aff7b3708f14803`. Archiv `.tar.xz` obsahuje rovněž 137 souborů. Oba archivy a adresář `project/` mají přesně stejné relativní cesty a identický obsah všech souborů.

## 2. Porovnání zdrojového stromu 0.36.0 a 0.46.0

Porovnání proběhlo podle relativních cest a bajtového obsahu:

| Výsledek | Počet |
|---|---:|
| Soubory ve 0.36.0 | 137 |
| Soubory ve 0.46.0 | 196 |
| Cesty ve 0.36.0, které chybí ve 0.46.0 | **0** |
| Cesty společné, identický obsah | 123 |
| Cesty společné, obsah změněný | 14 |
| Nové cesty přidané do 0.46.0 | 59 |

Žádná cesta z projektu 0.36.0 nechybí ve zdroji 0.46.0. Změněných 14 souborů bylo prověřeno; změny obsahují doplnění dávkové instalace APK, přísnější ochrany bootloaderu, nové nastavení cest nástrojů, permission profiles a odpovídající UI/testy/metadata.

## 3. Ověření testů

| Zdroj | Výsledek |
|---|---|
| 0.36.0 | `473 passed, 46 subtests passed`; `compileall` úspěšný |
| 0.46.0 | `670 passed, 76 subtests passed`; ZIP CRC a SHA-256 úspěšné |
| 0.47.1 rekonstruovaná | `683 passed, 76 subtests passed`; `compileall` úspěšný; přesný příkaz CI `python -m unittest discover -s tests -v` také úspěšný |
| 0.47.2 rekonstruovaná | `689 passed, 76 subtests passed`; `compileall` úspěšný; šest nových GUI regresních testů pro neblokující USB diagnostiku |
| **0.48.0 lokální vývoj** | Živý Logcat, offline crash/ANR analyzer, Bugreport ZIP Inspector a porovnání dvou Bugreportů; 730 testů + 80 subtestů a Xvfb smoke test úspěšné. GitHub zápisy pozastaveny. |

Nová Root Platform Manager obrazovka byla vykreslena v Tkinter/Xvfb smoke testu. Testy root CLI používají simulované výstupy; nebyly provedeny operace na fyzickém Android zařízení.

## 4. Historické zdrojové archivy z balíčku

Vnořený `source-archives/` obsahuje 28 historických archivů od 0.1.0 do 0.36.0 a 21 souborů SHA-256. U všech 28 ZIPů prošla kontrola ZIP CRC. U 20 souborů odpovídá přiložený checksum vypočtenému SHA-256. Jeden sidecar neodpovídá přiloženému souboru:

- `ACID-Flash-v0.9.1.zip`: přiložený sidecar uvádí `6961bcfc9c82139d722d5fde6f3223bd8133c777b51d8b6793dc775f25c3b046`, ale samotný archiv má `0dbf631612f0fe2cf65625e3f53eafa779f4989566c042fef397292f4fda4a6f` (viz úplný manifest v preservation balíčku). Originál i sidecar jsou zachovány beze změny a označeny jako neshoda.

Sedm dalších historických archivů nemá v balíčku odpovídající SHA sidecar. Nejsou přepisovány ani opatřovány smyšleným původním checksumem; preservation manifest uvádí jejich nově vypočtené SHA-256.

Navíc byly zachovány samostatně nahrané zdrojové archivy 0.40.0, 0.41.0, 0.45.0 a 0.46.0. Duplikáty 0.45.0 a 0.46.0 mají shodné SHA-256, proto je v preservation balíčku vždy jedna kopie každého unikátního souboru.

## 5. Co znamená verze 0.47.1

GitHub historie obsahuje specifikaci Root Platform Manageru pro Magisk, KernelSU a APatch, ale původní archiv 0.47.0 není dostupný. Dochované GitHub commity uvádějí 199 souborů, 2,048,000 rozbalených bajtů a SHA-256 `08e13d0f7879a57f9117678dd3ebb7e2b015b80324df0b566ad0aeb1af8fd397`; to je metadata tvrzení, nikoli obnovený zdrojový ZIP.

Verze 0.47.1 proto není označena jako původní 0.47.0. Vychází z ověřeného 0.46.0 a znovu implementuje doložené funkce Root Platform Manageru:

- detekce Magisk / KernelSU / APatch CLI na vybraném autorizovaném ADB zařízení;
- čtení `module.prop` a stavových příznaků z `/data/adb/modules`;
- provider-specific instalace, zapnutí/vypnutí, odebrání a vrácení odebrání;
- explicitní výběr správce při více nalezených providerech;
- statická kontrola ZIP, potvrzení před instalací, serial-scoped ADB a bez automatického restartu.

Jiné nedoložené změny připisované 0.47.0 nejsou automaticky považovány za existující funkce.

## 6. Aktualizace 0.47.2 – USB diagnostika

Verze 0.47.2 navazuje na rekonstruovaný základ 0.47.1. Windows Plug-and-Play dotaz stránky USB diagnostiky byl přesunut z hlavního Tkinter vlákna do existujícího background workeru. Stránka zobrazuje stav načítání, výsledek po dokončení úlohy a chybu bez změny ovladačů nebo USB zařízení. Bylo přidáno šest GUI regresních testů. Xvfb smoke test ověřil vykreslení stránky a asynchronního callbacku; vlastní Windows PnP dotaz je nutné ověřit na Windows 10/11.

## 7. Limity ověření

- Windows EXE / Inno Setup instalátor nebyl vytvořen: aktuální pracovní prostředí je Linux a PyInstaller není nainstalovaný.
- GitHub `main` nebyl přepsán. Jeho zdrojový strom je stále neúplný.
- Není ověřena kompatibilita každého root provider CLI na fyzických zařízeních a různých verzích Magisk / KernelSU / APatch.
- Statická kontrola root modulů není antivirus; potvrzená instalace spouští instalační skripty na samotném Android zařízení s root oprávněním.


## 8. Aktualizace 0.48.0 – živý Logcat

Verze 0.48.0 přidává živé sledování Android Logcat pro jeden explicitně vybraný ADB serial. Úroveň priority předává ADB, textový a tag filtr se aplikují lokálně bez vkládání uživatelského vstupu do shell příkazu. Výstupní fronta má limit 5 000 řádků; při přetížení odstraňuje nejstarší řádky a oznámí počet přeskočených řádků. Ovládání Start/Stop zastavuje proces ADB při opuštění stránky nebo zavření aplikace. Jednorázové načtení Logcat běží také na background workeru. Offline analyzátor rozpoznává známé vzory Java crash, ANR, native crash, watchdog, OOM a odmítnutí oprávnění; používá vstupní limity a výslovně neoznačuje neznámý výpis za zdravý stav. Bugreport ZIP Inspector kontroluje cesty, počet souborů a rozbalenou velikost, čte textový report bez extrakce, vypočítá hash a shrne build metadata, diagnostické sekce a známé vzory chyb. Přidáno 33 testů pro stream, analyzátory, UI a metadata.

Tato verze je pouze lokální vývojový kandidát. Nebyla nahrána do GitHubu a nebyla testována na fyzickém Android zařízení v této relaci.


## 9. Lokální vývoj 0.48.0 – Bugreport porovnání

K dříve přidanému živému Logcat monitoru, offline analyzátoru a ZIP Inspectoru bylo doplněno porovnání dvou Bugreportů v pořadí před/po. Porovnává změny build metadat, rozpoznané počty událostí a přítomnost diagnostických sekcí. Při odlišné rozpoznané identitě modelu, výrobce nebo codename zobrazí varování. Analýza obou ZIPů probíhá na background workeru, soubory se pouze čtou a nejsou extrahovány.

Aktuální lokální kontrola: `python -m compileall -q .`, `python -m unittest discover -s tests -v` (**730 tests OK**), `python -m pytest -q` (**730 passed, 80 subtests passed**) a Xvfb GUI smoke test všech tří funkcí. Nových 41 testů v 0.48.0 zahrnuje 8 stream monitor, 9 Logcat analyzer, 9 Bugreport Inspector, 8 Bugreport comparison, 6 UI callback a 1 release metadata test.

Tato verze je pouze lokální; podle pokynu uživatele nedošlo k žádnému nahrávání ani commitu na GitHub. Windows EXE/Inno Setup build a ověření na fyzickém Android zařízení nebyly provedeny.
