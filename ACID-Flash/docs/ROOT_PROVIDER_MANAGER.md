# Root Platform Manager (Magisk, KernelSU, APatch)

Jednotná ADB obrazovka rozpozná Magisk, KernelSU a APatch na konkrétním autorizovaném zařízení. Více nalezených správců vyžaduje ruční volbu cíle.

## Společný seznam modulů

Správci používají kompatibilní modulovou strukturu `/data/adb/modules`. ACID FLASH čte `module.prop` a příznaky `disable`, `remove` a `update`; při inventarizaci nespouští instalační skripty.

## Příkazy podle správce

| Operace | Magisk | KernelSU | APatch |
|---|---|---|---|
| Instalace | `magisk --install-module ZIP` | `ksud module install ZIP` | `apd module install ZIP` |
| Zapnout/vypnout | modulové stavové příznaky | `ksud module enable/disable ID` | `apd module enable/disable ID` |
| Odebrat/vrátit | stavový příznak | `ksud module uninstall/undo-uninstall ID` | `apd module uninstall/undo-uninstall ID` |

Verze CLI a podporované příkazy se mohou lišit. ACID FLASH používá nativní příkaz vybraného správce a nesnaží se tiše nahradit příkaz jiného správce.

## Instalace modulu

1. Vyber autorizované ADB zařízení a načti root providery.
2. Zvol přesně jednoho cílového správce.
3. Vyber modulový ZIP.
4. Provede se statická inspekce metadat, cest, symlinků, velikosti skriptů, hashů a rizikových vzorů.
5. Zkontroluj varování a SHA-256.
6. Po výslovném potvrzení se ZIP přenese do `/data/local/tmp/` a předá nativnímu CLI správce.
7. Zkontroluj výstup instalátoru a stav modulu. Restart se nespouští automaticky.

Statická kontrola není antivirus a nedokazuje bezpečnost modulu. Instalační skripty běží na Androidu s vysokými oprávněními a mohou změnit systém, SELinux, síť nebo bootovací proces. Před instalací si připrav stock boot image a ověřenou cestu obnovy.

## Rozdíly

- Magisk poskytuje MagiskSU, MagiskBoot, moduly a vestavěný Zygisk.
- KernelSU má vlastní CLI, soft reboot a metamodule architekturu pro overlay `/system`; metamodule je potřebný jen u modulů, které systémové soubory skutečně přepisují.
- APatch poskytuje APM, KernelPatch a vlastní CLI. Novější verze používají ověřování podpisu manageru; starší SuperKey instalace mohou vyžadovat postupnou migraci.
- KernelSU a APatch nemají vestavěný Zygisk. Zygisk Next je samostatný projekt a musí se kontrolovat zvlášť podle kompatibility a licence.

## Omezení a bezpečnost

- Root shell musí povolit uživatel na telefonu; ACID FLASH sám root neuděluje.
- Modul se neinstaluje bez explicitního potvrzení a na pozadí se nestahuje.
- Modulové skripty se na Windows nespouštějí.
- Úspěšný návrat CLI nezaručuje kompatibilitu s každou ROM nebo jádrem.
- Nepoužívej ZIP určený pro jiného správce, pokud jeho autor výslovně neuvádí kompatibilitu.

**Stav implementace:** původní 0.47.0 archiv nebyl obnoven. Funkce specifikované v tomto dokumentu byly znovu implementovány v ACID FLASH 0.47.1 na základě ověřeného zdrojového kódu 0.46.0 a dochované specifikace. Nová implementace má vlastní testy; její příkazy a chování je nutné dále ověřovat na konkrétních verzích Magisk, KernelSU a APatch a na fyzických zařízeních.
