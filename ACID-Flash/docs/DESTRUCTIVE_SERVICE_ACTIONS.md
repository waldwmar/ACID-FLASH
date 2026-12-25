# Pokročilé servisní mazání

Karta **Nástroje → Pokročilé mazání** obsahuje dvě explicitně potvrzované operace pro autorizované zařízení.

## Vymazání dat jedné Android aplikace

- Cíl: jeden explicitně vybraný ADB serial ve stavu `device`.
- Vstup: validovaný Android package ID.
- Příkaz: `adb -s SERIAL shell pm clear PACKAGE`.
- Potvrzení: přesná fráze `VYMAZAT DATA APLIKACE`.
- Dopad: odstraní lokální data a nastavení daného balíčku; aplikaci neodinstaluje.

## Kompletní Fastboot wipe

- Cíl: jeden explicitně vybraný Fastboot serial.
- Preflight: `fastboot devices -l` a `fastboot -s SERIAL getvar unlocked`.
- Podmínka: bootloader musí výslovně vrátit `unlocked=yes` (nebo ekvivalent `true`/`1`). Neznámý stav je odmítnut.
- Příkaz: `fastboot -s SERIAL -w`.
- Potvrzení: přesná fráze `SMAZAT VSECHNA DATA`.
- Bezprostředně před spuštěním se znovu ověří serial i stav bootloaderu.
- Dopad: Fastboot smaže userdata a cache, pokud je zařízení podporuje. Chování se může lišit podle výrobce.

## Co operace nedělají

- Neodstraňují FRP, Google účet, Activation Lock, MDM, Knox Guard, finance lock ani jiné vlastnické ochrany.
- Neodemknou bootloader, nemění sloty a neflashují firmware.
- Neobcházejí autorizaci ADB/Fastboot.

Před spuštěním musí být provedena záloha. Operace jsou nevratné; ACID FLASH pouze zajišťuje přesný cíl, preflight a explicitní potvrzení, nikoli možnost obnovit smazaná data.

## iOS / iPadOS úplná obnova přes lokální IPSW

Karta **iOS Diagnostika → iOS – úplná obnova / vymazání dat** používá `idevicerestore --erase --udid UDID IPSW`.

- IPSW musí být lokální ZIP kontejner s kořenovým `BuildManifest.plist`; kontrola neprovádí extrakci ani instalaci.
- UDID je vybrané ze zařízení v běžném režimu; dokumentace `idevicerestore` uvádí, že `--udid` funguje pouze v normal mode.
- Potvrzení: přesná fráze `ERASE AND RESTORE IOS`.
- Nepoužívá se `--latest`, custom firmware, alternate signing server, `--ignore-errors` ani `--no-input`.
- Apple stále kontroluje podpis firmware a aktivační stav. Restore **neobchází Activation Lock**, Apple ID ani passcode/ownership policy.
- Doba operace může být dlouhá; aplikace má 3600s timeout a výsledek závisí na modelu, iOS verzi, USB spojení a aktuálním Apple signing status.

Zdroj syntaxe a omezení: [libimobiledevice idevicerestore manual](https://github.com/libimobiledevice/idevicerestore/blob/master/docs/idevicerestore.1) a [projektové README](https://github.com/libimobiledevice/idevicerestore/blob/master/README.md).
