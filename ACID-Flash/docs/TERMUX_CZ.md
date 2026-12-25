# Termux – český průvodce a integrované nástroje

## 1. Co Termux je

Termux je terminálová aplikace a Linux prostředí pro Android. Základní aplikace poskytuje terminál, shell a bootstrap. Balíčky se instalují z projektu `termux/termux-packages`, nikoli přímo ze zdrojů UI aplikace.

Hlavní zdroje:
- App: https://github.com/termux/termux-app
- Packages: https://github.com/termux/termux-packages
- API: https://github.com/termux/termux-api
- Dokumentace: https://termux.dev/
- Správa balíčků: https://github.com/termux/termux-packages/wiki/Package-Management

## 2. Distribuce a podpisy

Termux a jeho pluginy musí být nainstalovány ze stejného distribučního zdroje, protože používají společný `sharedUserId` a stejné podpisové klíče. Nekombinuj například Termux z F-Droid s Termux:API z GitHubu.

Při změně zdroje:
1. Zálohuj Termux data.
2. Zjisti všechny nainstalované Termux pluginy.
3. Postupuj podle oficiálního odinstalačního návodu.
4. Nainstaluj základní aplikaci a všechny pluginy ze stejného zdroje.
5. Obnov data až po ověření verze a podpisů.

ACID FLASH porovnává SHA-256 podpisových certifikátů vybraných APK pomocí Android SDK `apksigner`. Stejný hash je nutná kontrola konzistence, ne záruka bezpečnosti APK.

## 3. Oficiální pluginy Termux

- **Termux:API** – vystavuje vybrané Android API pro skripty (baterie, senzory, notifikace, schránka, kamera, poloha a další podle oprávnění).
- **Termux:Boot** – spouští skripty při startu zařízení. Skripty se ukládají do `~/.termux/boot/` a musí být spustitelné.
- **Termux:Widget** – spouští skripty z widgetu; uživatelské zástupce obvykle umísťuje do `~/.shortcuts/` a `~/.shortcuts/tasks/`.
- **Termux:Tasker** – integrace s Taskerem/automatizací; povol jen příkazy, kterým rozumíš.
- **Termux:Float** – plovoucí terminálové okno.
- **Termux:Styling** – témata a písma terminálu.

Termux:API vyžaduje instalaci doprovodné aplikace i balíčku `termux-api` uvnitř Termuxu. Android si stále vyžádá oprávnění pro citlivé API.

## 4. První kroky v terminálu

Aktualizace seznamu balíčků a prostředí:
```bash
pkg update
pkg upgrade
```

Instalace běžných nástrojů:
```bash
pkg install git python openssh curl wget vim nano
```

Úložiště Androidu:
```bash
termux-setup-storage
```
Po schválení oprávnění je sdílené úložiště dostupné obvykle přes `~/storage/shared`.

Základní systémové cesty:
- `$HOME` – domovská složka uživatele Termux;
- `$PREFIX` – prefix balíčků (obvykle `/data/data/com.termux/files/usr`);
- `$TMPDIR` – dočasné soubory aplikace.

## 5. Praktické pracovní profily

### Vývoj a skripty
```bash
pkg install python git clang make cmake
```
Používej virtuální prostředí Pythonu a nedávej vlastní skripty do `$PREFIX`, pokud to není nutné.

### SSH server
```bash
pkg install openssh
sshd
whoami
```
Termux SSH běžně používá port 8022. Omez síťový přístup, nastav heslo/klíče a server vypínej, když jej nepotřebuješ.

### Linux distribuce přes proot
```bash
pkg install proot-distro
proot-distro list
```
`proot-distro` poskytuje userspace prostředí, ne skutečné root oprávnění ani plnou virtualizaci kernelu.

### Termux:API
Po instalaci aplikace Termux:API a balíčku `termux-api` lze používat příkazy jako:
- `termux-battery-status`
- `termux-clipboard-get`
- `termux-notification`
- `termux-camera-info`
- `termux-wifi-connectioninfo`

Přístup k poloze, SMS, kontaktům, mikrofonu, kameře a dalším datům používej jen s potřebným Android oprávněním a jasným účelem.

## 6. Automatizace

- Termux:Boot: ukládej skripty do `~/.termux/boot/`, přiděl práva `chmod +x` a otestuj ruční spuštění před aktivací při startu.
- Termux:Widget: ukládej ověřené skripty do `~/.shortcuts/`; pro delší úlohy lze použít `~/.shortcuts/tasks/`.
- Termux:Tasker: povol jen konkrétní příkazy a aplikacím, kterým důvěřuješ.
- Termux:Float: slouží k terminálové práci v plovoucím okně, nikoli k rootu.

## 7. ADB a Termux

Termux může používat vlastní balíčky ADB/fastboot nebo klienta z komunitního repozitáře. U externích instalačních skriptů vždy:
1. Otevři skript jako text.
2. Ověř, odkud stahuje binární soubory.
3. Zkontroluj GPG klíč/repozitář, pokud se přidává APT zdroj.
4. Nepouštěj `curl | sh` bez kontroly obsahu.
5. Udržuj Android SDK Platform-Tools a Termux balíčky aktuální.

## 8. ACID FLASH integrace

- Detekce Termux a oficiálních pluginů na ADB zařízení.
- Porovnání APK podpisových certifikátů pro kontrolu jednotného zdroje.
- Český balíčkový katalog a generátor `setup.sh`.
- Přenos skriptu do Download; ACID FLASH jej nikdy nespouští automaticky.
- Kontrola, zda jsou pluginy dostupné a jejich verze zjistitelná.
