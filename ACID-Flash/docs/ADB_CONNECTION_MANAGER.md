# Správce ADB serveru, mDNS a TCP mapování

## Přehled

Verze 0.48.1 přidává do **Správa zařízení → ADB server & porty** samostatný panel pro operace nad lokálním ADB serverem, nalezení Wireless Debugging služeb a správu TCP přesměrování. Nejde o nový server na telefonu: ADB používá na počítači klient/server architekturu a lokální ADB server standardně poslouchá na TCP portu 5037.

## ADB server

- **Stav serveru** používá `adb server-status` a rozpoznává `version`, `mdns_enabled` a `mdns_backend`. Tato diagnostika závisí na verzi Platform-Tools. Při nepodporované verzi se zobrazí chyba nástroje; starší verze nejsou automaticky přepisovány ani downgradovány.
- **Spustit** používá `adb start-server`.
- **Restartovat** používá `adb kill-server` následované `adb start-server`. UI předem vyžaduje potvrzení, protože restart ovlivní ostatní ADB klienty na počítači.
- **Znovu připojit offline** používá `adb reconnect offline`; není to univerzální oprava stavu `unauthorized` a nenahrazuje potvrzení RSA klíče na telefonu.

## mDNS / Wireless Debugging

- **Ověřit mDNS** používá `adb mdns check`.
- **Vyhledat ADB služby v síti** používá `adb mdns services` a rozpozná TLS connect a pairing služby.
- Přímé připojení je povoleno pouze pro `_adb-tls-connect._tcp` a provádí `adb connect <endpoint>`.
- `_adb-tls-pairing._tcp` se nepřipojuje příkazem `adb connect`. Párování používá samostatný pairing endpoint a kód zobrazený Androidem; stávající karta Bezdrátové ADB nadále obsluhuje ruční `adb pair`.
- Zařízení i počítač musí být na stejné síti a uživatel musí zapnout Wireless Debugging a autorizovat párování v Androidu. Funkce nehledá ani neobchází vypnuté ladění.

## TCP forward a reverse

| Směr | Význam | Příklad |
|---|---|---|
| `forward` | lokální port počítače → port/socket zařízení | `adb -s SERIAL forward --no-rebind tcp:6100 tcp:7100` |
| `reverse` | port zařízení → lokální port počítače | `adb -s SERIAL reverse --no-rebind tcp:8080 tcp:3000` |

- Seznam forward pravidel se načítá z `adb forward --list` a filtruje podle přesného sériového čísla.
- Seznam reverse pravidel používá `adb -s SERIAL reverse --list`; parser respektuje pořadí device-remote a host-local v odpovědi ADB.
- Přidávání používá `--no-rebind`, aby existující pravidlo nebylo tiše přepsáno.
- UI dovoluje odstranit vybranou položku po potvrzení. Mazání všech pravidel není vystaveno jako běžné tlačítko.

## Navazující Fastboot část aplikace

Fastboot nepoužívá stejný trvale běžící hostitelský server jako ADB, proto do ADB server panelu nepřidáváme falešný „Fastboot server“. Stávající Fastboot část ACID FLASH už nabízí kontrolu připojených zařízení, read-only `getvar` report včetně vlastního `getvar all`, detekci bootloader/FastbootD režimu, A/B slotů a potvrzované Fastboot akce. Tato verze se soustředí na chybějící ADB connection-management vrstvu a zachovává samostatné Fastboot workflow bez duplicitních příkazů.

## Technická a bezpečnostní omezení

- Příkazy se spouštějí jako seznam argumentů přes `subprocess.run`, nikoli přes shell.
- Sériová čísla jsou omezena na povolenou znakovou sadu a porty na rozsah 1–65535.
- Operace běží na pozadí a mají časové limity, aby neblokovaly Tkinter.
- Výpis mDNS obsahuje lokální IP adresy a názvy zařízení; před sdílením jej zkontroluj.
- Správce nepovoluje `adb tcpip`, automatické odemykání bootloaderu, flash, erase ani jiné změny oddílů.
- Připojení je možné pouze k TLS connect službě inzerované ADB; nalezení služby samo o sobě neuděluje oprávnění k zařízení.

## Ověření

Cílené testy pokrývají parsování server metadata, server lifecycle, mDNS seznam a endpoint validaci, oddělení pairing/connect služeb, scoping serialu, forward/reverse pořadí portů a odmítnutí neplatných vstupů. GUI smoke test ověřuje skutečné vykreslení nové karty a mDNS tabulky v Tkinteru. Fyzické připojení telefonu a reálné přesměrování portů musí být ještě ověřeno na Windows počítači s Android Platform-Tools.

## Oficiální reference

- Android Debug Bridge: https://developer.android.com/tools/adb
- SDK Platform-Tools release notes: https://developer.android.com/tools/releases/platform-tools
- AOSP ADB man page: https://android.googlesource.com/platform/packages/modules/adb/+/refs/heads/master/docs/user/adb.1.md
