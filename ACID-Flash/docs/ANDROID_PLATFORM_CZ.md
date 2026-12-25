# Android Platform – AIDL, HAL, bootloader a GBL

## 1. AIDL a Binder IPC

Android Interface Definition Language (AIDL) definuje IPC rozhraní mezi procesy. AIDL není samo o sobě veřejné API pro běžné aplikace; platforma může AIDL použít za SDK API.

Pro stabilní rozhraní mezi odděleně aktualizovanými komponentami a HAL na hranici `system` / `vendor` používej **Stable AIDL**:
- typy mají být strukturované;
- definice rozhraní používá build modul `aidl_interface`;
- pro HAL přes hranici system/vendor se používá `@VintfStability`;
- `aidl_interface` uvádí `stability: "vintf"`;
- API verze se sledují v `versions_with_info` a příslušných snapshots;
- kompatibilitu testuj pomocí VTS, zejména `vts_treble_vintf_vendor_test`.

AIDL má Java, NDK a CPP backend. Pro vendor HAL se doporučuje NDK backend a systémová `libbinder`; při návrhu Stable AIDL HAL se řiď aktuální dokumentací.

Oficiální dokumentace:
- https://source.android.com/docs/core/architecture/aidl
- https://source.android.com/docs/core/architecture/aidl/stable-aidl
- https://source.android.com/docs/core/architecture/aidl/aidl-hals
- https://source.android.com/docs/core/architecture/hal

## 2. AIDL audit v ACID FLASH

Statický kontrolní modul čte `.aidl` a `Android.bp`:
- hledá `@VintfStability`;
- hledá `stability: "vintf"`;
- kontroluje, zda je ve build souboru rozpoznané verzování;
- označí podezřelé AIDL v cestách `vendor`, `hardware` a `hal`, pokud chybí stabilní anotace;
- vypíše soubory a nálezy.

Audit není kompilátor AIDL, nečte běžící Binder služby a nemůže rozhodnout, zda konkrétní rozhraní musí být stable. To musí určit architektura projektu.

## 3. Android bootloader a bezpečné odemknutí

AOSP dokumentace uvádí:
- zařízení musí podporovat odemykání bootloaderu;
- `get_unlock_ability` musí být 1;
- obvykle se zapíná OEM unlocking v Developer options;
- po příkazu `fastboot flashing unlock` musí zařízení zobrazit varování a vyžádat fyzické potvrzení;
- odemknutí provádí factory data reset, aby se zabránilo neoprávněnému čtení dat;
- stav UNLOCKED snižuje ochranu Verified Boot a umožňuje flashování neoficiálních obrazů.

Oficiální dokumentace:
- https://source.android.com/docs/core/architecture/bootloader/locking_unlocking
- https://source.android.com/docs/security/features/verifiedboot/device-state

ACID FLASH má bootloader preflight; nepřeskakuje OEM schválení, fyzické potvrzení ani factory reset. U Xiaomi platí ještě vlastní účetní a časová pravidla výrobce.

## 4. Generic Bootloader (GBL)

Generic Bootloader je standardizované řešení bootloaderu. Obsahuje:
- základní Android boot logiku, boot mode detection a načtení kernelu;
- Fastboot protokol;
- volitelná OEM/vendor rozšíření;
- UEFI protocol handlery;
- podporu AVB, slot selection a OS konfigurace.

Podmínky nasazení:
- firmware musí splňovat UEFI požadavky;
- musí implementovat Android Verified Boot;
- musí podporovat boot modes a Fastboot;
- musí umět A/B slot selection;
- musí fungovat s dynamickými oddíly a userdata v `super`;
- musí umět OEM úpravy kernel command line, DTB a bootconfig.

AOSP uvádí, že od Androidu 16 se pro nová zařízení na ARM64 silně doporučuje nasadit nejnovější Google-certified GBL. Toto doporučení není pokyn k flashování GBL do libovolného existujícího telefonu.

Oficiální dokumentace:
- https://source.android.com/docs/core/architecture/bootloader/generic-bootloader
- https://source.android.com/docs/core/architecture/bootloader/generic-bootloader/gbl-dev
- https://source.android.com/docs/core/architecture/bootloader/generic-bootloader/gbl-release-builds

## 5. GBL release balíky

Oficiální release archive může obsahovat:
- `signed-gbl-img-<BUILD_ID>.zip` – Google-certified signed production image;
- `gbl_aarch64_prod.pdb` – symboly pro debug certifikovaného production buildu;
- `gbl_aarch64_dev.efi` – nepodepsaný developerský EFI app pro bring-up/debug;
- `gbl_aarch64_dev.pdb` – debug symboly;
- `manifest_<BUILD_ID>.xml` – připnutý manifest pro reprodukci buildů.

Předchozí release na stejné release větvi je při vydání nového nahrazován/deprecován. Používej aktuální certifikovaný build pro cílovou Android verzi a board.

## 6. GBL preflight v ACID FLASH

ACID FLASH kontroluje:
- zda ZIP obsahuje signed production GBL image;
- zda je přítomen manifest a zda lze přečíst počet projektů;
- zda balík obsahuje i developerský EFI image;
- SHA-256 archivu;
- ručně doložené požadavky cílového zařízení (UEFI, AVB, Fastboot, slot selection, dynamic partitions, OEM extensions).

Statická kontrola ZIP nepotvrzuje kryptografický podpis ani certifikaci obrazu. Kompatibilita vyžaduje dokumentaci výrobce/partnera pro konkrétní board. Tento modul GBL neflashuje.
