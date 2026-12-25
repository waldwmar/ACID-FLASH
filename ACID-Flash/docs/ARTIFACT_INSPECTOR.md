# Statická kontrola souborů a servisních nástrojů

## Účel

Karta **Nástroje → Kontrola souborů** provádí lokální, read-only kontrolu souborů APK, ZIP, PE/EXE, MSI/OLE, RAR, 7z a běžných instalačních skriptů. Soubor nespouští, neinstaluje, neposílá na internet a archivy nerozbaluje do pracovního adresáře.

## Kontroly

- SHA-256 a základní typ souboru podle signatury.
- APK: AndroidManifest.xml (textový i binární AXML), package/version, min/target SDK, deklarovaná oprávnění, sharedUserId, exportované komponenty a Accessibility Service.
- APK: vybrané DEX textové indicie (např. FRP, token/IMEI, account, erase/wipe). Jde pouze o textové indikátory, nikoli důkaz implementované funkce.
- ZIP/APK: počet položek, CRC, duplicitní cesty, traversal cesty, symlinky, kompresní poměry a vnořené spustitelné payloady.
- Skripty: vybrané příkazy pro síťové stahování, přímé předávání staženého obsahu interpreteru, mazání disků/oddílů, reset zařízení a změny bezpečnostních nastavení Windows.
- PE: architektura a přítomnost Authenticode certifikační tabulky. Ve Windows navíc `Get-AuthenticodeSignature` ověřuje stav podpisu přes systémové trust APIs a vrací Subject podepisujícího; cílový EXE se nikdy nespouští. Na jiných OS zůstává stav „Not checked (Windows only)“.
- RAR/7z: detekce signatury. Obsah se bez ověřeného archivačního nástroje neotevírá.

## Bezpečnostní limity

- Výsledek není antivirový sken, reputační verdikt ani certifikace bezpečnosti.
- Citlivé oprávnění samo o sobě neznamená malware.
- Chybějící `META-INF/*.RSA` v APK neznamená, že APK nemá podpis: může používat v2/v3 blok. Platnost podpisu vyžaduje samostatné ověření.
- Přítomnost Authenticode tabulky neznamená platný nebo důvěryhodný podpis.
- Statické řetězce mohou být mrtvý kód, knihovna nebo text UI.
- FRP / Activation Lock / MDM bypass, crackování licencí, obcházení autentizace a neautorizované odemykání nejsou implementovány.

## Limity vstupu

- Maximální velikost vstupního souboru: 2 GiB.
- Maximální počet položek archivu: 25 000.
- Maximální součet rozbalených velikostí: 3 GiB; při překročení se obsahový sken zastaví.
- Android manifest: 4 MiB.
- Jeden skript: 1 MiB.

## Interpretace

`high` znamená, že je nutná ruční kontrola před jakýmkoli použitím (např. path traversal nebo neověřený crack/bypass původ). `warning` popisuje rizikovou schopnost nebo indicii. `info` je informativní omezení skenu. Žádný stupeň není automatický malware verdict.
