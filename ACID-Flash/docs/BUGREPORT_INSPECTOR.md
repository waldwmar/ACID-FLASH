# Android Bugreport ZIP Inspector

ACID FLASH 0.48.0 can inspect an Android bugreport ZIP that was created on the **Logcat & Bugreport** page or supplied from another authorized diagnostic session. Inspection runs locally in the background task worker.

## What it reads

The inspector selects a `bugreport*.txt` member when present (otherwise the largest suitable `.txt` member), then reads it in memory. It extracts common model, manufacturer, codename, Android release, SDK, build fingerprint, build ID and security-patch fields. It reports whether common diagnostic sections are present (battery, thermal service, RAM, disk statistics, connectivity, device policy, System Log and Event Log).

The inspector also counts occurrences of common patterns: Java `FATAL EXCEPTION`, ANR, native fatal signal / tombstoned crash, `OutOfMemoryError`, permission denial / `SecurityException`, and watchdog. These counts are heuristic and may include repeated log lines. They do not prove root cause.

## Archive validation

- ZIP must be non-empty and no larger than 512 MB.
- No more than 20,000 archive entries are accepted.
- Total declared expanded file size is limited to 256 MB.
- The selected text report is limited to 100 MB.
- Absolute paths, `..` path traversal, colon-containing path components and symlink/special file entries are rejected.
- The archive is not extracted to disk and no script, binary or other archive entry is executed.
- SHA-256 is calculated for the exact ZIP file inspected.

## Privacy and limitations

Android bugreports can include serial numbers, account identifiers, app usage, network details, notification content, process and package names, and system logs. The report shows only selected build metadata and issue counts, but the original ZIP remains sensitive. Review and redact it before sharing.

The inspector is a local parser, not a complete Android bugreport parser. Different Android and OEM versions expose different text layouts. Missing fields are shown as `Nezjištěno`; the inspector does not guess. A report without known error patterns is not proof that the device is healthy.


## Porovnání dvou reportů před / po

Na stránce **Logcat & Bugreport** lze vybrat přesně dva ZIP soubory v pořadí: nejprve výchozí stav (před opravou / změnou), potom nový stav. Oba reporty se načtou stejným bezpečným inspektorem na pozadí a porovná se:

- změna rozpoznaných metadat zařízení a buildu,
- rozdíl počtu známých chybových vzorů včetně znaménka (kladně = více výskytů v druhém reportu),
- diagnostické sekce, které přibyly nebo zmizely,
- neshoda modelu, výrobce nebo codename, pokud lze obě identity určit.

Porovnání je heuristické. Různý počet řádků neprokazuje regresi ani opravu a stejné modelové označení samo o sobě nedokazuje, že reporty pocházejí ze stejného fyzického zařízení. Originální ZIP soubory zůstávají nezměněné a nic se neodesílá na internet.
