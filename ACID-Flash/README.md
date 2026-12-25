# ACID FLASH

## Version 0.55.0 - Expanded Service Operations

Lock Service Center can now collect a minimal allowlisted set of read-only ADB/Fastboot evidence directly from a selected device. The collector avoids broad `getvar all` output, writes, resets and account operations; common identifiers are redacted. See `docs/LOCK_EVIDENCE_COLLECTOR.md`.

## Version 0.53.0 - Lock Service Center and Authorized Unlock Diagnostics

- Added timestamped Batterystats snapshot storage with SHA-256 integrity verification, same-device trend analysis, percentage-point-per-hour comparisons, a small GUI chart and CSV export. Results describe reported battery percentage only; they are not physical capacity or current measurements.
- Added opt-in Perfetto capture profiles for UI latency, CPU scheduling and graphics. Before recording, ACID FLASH queries the selected device for its currently advertised atrace categories and skips unavailable profile categories.
- Extended Bugreport Inspector with a structured ANR timeline: merges nearby `am_anr` and `ANR in` evidence, records timestamp/package/PID/reason and associates stack traces by exact PID. Package-only association is used only when exactly one stack is found. No root cause is inferred.
- Added read-only ADB mDNS health checks for server status, backend and connect/pairing service counts. No restart, pairing or reconnect is automatic.
- Added a local CLI capability audit for ADB, Fastboot, Android CLI, SDK Manager, Emulator, scrcpy, idevicerestore and payload-dumper-go. It only runs version/help probes with bounded timeouts and reports capabilities present in each tool's own help output.
- Preserved all v0.51.0 features and previous project history.
- Operator notes: [Battery Trends](docs/BATTERY_TRENDS.md), [Perfetto Profiles](docs/PERFETTO_PROFILES.md), [ANR Timeline](docs/ANR_TIMELINE.md), [ADB mDNS Health](docs/ADB_MDNS_HEALTH.md), [CLI Capability Audit](docs/CLI_CAPABILITY_AUDIT.md) and [v0.52.0 verification status](docs/ROADMAP_v0.52.0_STATUS.md).

## Version 0.51.0 - Device Intelligence, Firmware Lab, USB Lab and Service Token Center

- Added Device Intelligence, a consolidated source-labelled read-only Android diagnostic report with JSON export.
- Added Firmware Lab for OTA payload and IMG inspection, SHA-256 fingerprinting, partition summaries and explicit unsupported-operation warnings.
- Added USB Lab with Windows PnP inventory and a bounded 1 MiB ADB push/pull test, SHA-256 verification and remote temporary-file cleanup. Throughput is explicitly not represented as physical USB link speed.
- Added Service Token Center with OS credential-store detection and a verification action that reuses the existing Google Android Management OAuth refresh flow. Secrets are never displayed or written to settings/logs.
- Added typed provider adapter contracts, conservative OEM unlock capability matrix, iOS Recovery Readiness and a read-only MCP tool manifest.
- Jotform remains an optional external customer portal: sanitized report export is supported; no account or app is created and no credentials are bundled.
- Existing 0.50.0 features and historical documentation are preserved. No universal bootloader, FRP, Activation Lock or MDM bypass is claimed.

## Version 0.50.0 - static inspection of service tools and device artifacts

- Added Live Device Watch using `adb track-devices -l`. Connection-state snapshots are parsed into serial, state and metadata rows; the child process is stopped when the user stops monitoring or closes the application.
- Added a bounded, serial-scoped Perfetto System Trace Recorder. It validates duration and trace categories, records locally, pulls a `.pftrace` file, calculates SHA-256, avoids overwriting existing files and attempts remote temporary-file cleanup. It does not upload traces automatically.
- Added read-only Batterystats capture with `dumpsys batterystats --checkin` and package-scoped `--charged`. CSV/text export never overwrites an existing file. The application does not expose or execute `--reset`.
- Added optional ADB QR pairing through `adb pair --qr`, gated on Platform-Tools 37.0.3 or newer and launched in a separate Windows console. Pairing material is neither captured nor stored by ACID FLASH.
- Extended Bugreport ZIP analysis with bounded evidence for ANR, deadlocks/lock waits, low-memory kills, process lifecycle, wakelocks/power, thermal state, network and broadcast activity. Findings are explicitly heuristic and preserve short source lines as evidence.
- Added separate Perfetto and Batterystats UI panels, non-blocking task execution, local export and lifecycle cleanup for the device watcher.
- Added automated tests for every core feature and the UI workflows. Physical-device validation and a Windows EXE build remain separate verification steps.
- Read [Android diagnostics integration notes](docs/ANDROID_DIAGNOSTICS_0.49.0.md) for command behavior, limits and sources.
- Use **Nástroje → Kontrola souborů** for read-only APK/ZIP/PE/MSI/RAR/7z/script inspection; see [Artifact Inspector](docs/ARTIFACT_INSPECTOR.md) and [the supplied reference-file audit](docs/REFERENCE_FILES_AUDIT_2026-12-25_CS.md).
- **Nástroje → Pokročilé mazání** offers confirmed app-data clearing and Fastboot `-w` for a verified unlocked device. **iOS Diagnostika** adds local-IPSW erase/restore via `idevicerestore`; Apple signing and Activation Lock remain in force. See [Destructive Service Actions](docs/DESTRUCTIVE_SERVICE_ACTIONS.md).

## Version 0.48.1 - ADB server, mDNS discovery and TCP mapping manager

- Added a dedicated ADB connection-management workspace for server status, server start/restart, offline-device reconnection and mDNS checks/discovery.
- Added structured mDNS service results and direct connection to a selected `_adb-tls-connect._tcp` service. Pairing services are explicitly kept separate; selecting one cannot accidentally be treated as a connection endpoint.
- Added device-scoped TCP `forward` and `reverse` mapping creation, listing and selected-entry removal. Mapping creation uses `--no-rebind`; host/device port order is shown in the UI and tested independently.
- All ADB connection-management commands run through the background worker and use argv lists rather than shell strings. Serial identifiers, IP/host endpoints and TCP ports are validated before process execution.
- ADB server restart requires explicit confirmation because it interrupts every ADB client using the shared local server. No `adb tcpip`, bootloader unlock, flash or erase operation is run by this manager.
- Added focused tests for ADB server metadata parsing, lifecycle commands, mDNS parsing/connection, forward/reverse ordering, device scoping, invalid inputs and UI behavior.
- See [ADB connection manager](docs/ADB_CONNECTION_MANAGER.md).

## Version 0.48.0 - live Logcat, Bugreport analysis and before/after comparison

- Added live Android Logcat monitoring for one explicitly selected ADB serial, with priority, tag and text filters. Filters are applied locally; user text is never inserted into a shell command.
- Added a bounded 5,000-line stream buffer that drops oldest output under sustained load and reports the number of skipped lines instead of allowing unbounded memory growth.
- Added start/stop controls. Leaving the Logcat page or closing ACID FLASH stops the ADB logcat process.
- Moved one-shot Logcat snapshots onto the background worker so a slow device cannot freeze the main Tkinter window.
- Added a heuristic Logcat crash analyzer for Java FATAL EXCEPTION, ANR, native crash, watchdog, OutOfMemoryError and permission-denial patterns. It reports process/PID, time, tag and bounded evidence lines without executing log content.
- Added an offline Bugreport ZIP Inspector. It validates archive paths, file counts and expanded sizes, reads the selected report without extracting it, records SHA-256, identifies common device/build fields and counts known crash/ANR/security patterns.
- Added before/after Bugreport comparison: select two ZIPs in order to compare device/build metadata, heuristic crash/ANR counts and diagnostic-section presence. Different identifiable device models/manufacturers/codenames trigger a mismatch warning.
- Added input caps to both analyzers and explicit caveats that heuristic counts are not root-cause diagnosis and an empty finding list is not proof of device health.
- Added 41 tests across stream monitoring, Logcat analysis, Bugreport ZIP inspection, before/after comparison, release metadata and UI integration.
- Logcat output may contain account names, device identifiers, notification text or other private data. Review it before sharing.

## Version 0.47.2 - responsive USB diagnostics

- Windows USB Plug-and-Play discovery now runs on the background task worker, so a slow PowerShell query does not freeze the application window.
- The USB page shows an explicit scan state and updates its device table only after the scan completes. Errors are displayed in the page without blocking the GUI.
- A busy service worker is detected before showing the loading state; the page no longer claims a scan is running when another operation prevented it from starting.
- No USB device state or driver package is changed by a diagnostic scan.

## Version 0.47.1 - recovered Root Platform Manager

This release is reconstructed from the verified 0.46.0 source archive and the 0.47.0 feature specification preserved in GitHub history. The missing original 0.47.0 ZIP was not recovered, so this is not claimed to be a byte-for-byte copy of that lost archive.

### Reconstructed in 0.47.1
- Added a unified Root Platform Manager for Magisk, KernelSU and APatch. It detects the provider CLIs on one selected, authorized ADB device and reads shared module metadata from `/data/adb/modules`.
- Added provider-specific module installation, enable/disable, uninstall and undo-uninstall operations. The operator must explicitly select the target provider when more than one is present.
- Module ZIPs are statically inspected for metadata, hashes, unsafe paths, symlinks, archive size and common risky script commands before installation. The app never runs module scripts on Windows; the selected native root CLI executes the installer on the Android device only after explicit confirmation.
- Every device operation is scoped to the selected ADB serial. No automatic reboot is started.
- Added 12 focused Root Platform Manager tests covering provider detection, authorization, confirmation, module actions, archive staging and cleanup.

**Recovery note:** version 0.47.1 preserves the verified 0.46.0 source plus documented 0.47.0 Root Platform Manager functionality reconstructed from the surviving design notes. Other undocumented changes once claimed for 0.47.0 are not assumed or silently invented.

See [source recovery matrix and historical archive inventory](docs/SOURCE_RECOVERY_MATRIX_2026-12-25_CS.md) for the complete 0.36.0/0.46.0 comparison, historical checksums, test evidence and remaining build limitations.

## Version 0.46.0

### Recovery package notes
- [Audit of the newly recovered GitHub snapshot and source history](docs/RECOVERY_AUDIT_2026-12-25_CS.md)
- [Root Platform Manager design: Magisk / KernelSU / APatch](docs/ROOT_PROVIDER_MANAGER.md)
- [Android Root / Recovery / Termux research roadmap](docs/ANDROID_ROOT_RECOVERY_TERMUX_RESEARCH_CS.md)
- [Historical source archive inventory from the 0.36.0 snapshot](docs/LEGACY_SOURCE_ARCHIVES_0.36_SNAPSHOT.md)

The documents above preserve later GitHub research and recovery evidence. They do not change the application version or claim that every proposed feature is implemented.

### Magisk / Zygisk / TWRP / Termux / Android platform
- **Magisk & Zygisk**: inspect MagiskSU and installed modules on one selected rooted ADB device; queue module enable/disable/remove for the next Magisk boot; statically inspect Zygisk Next module metadata, ABI support and embedded SHA-256 files.
- **TWRP & Recovery**: inspect a Repo manifest, check Fastboot recovery/boot/vendor_boot partition presence and generate a codename-specific build script for Linux/WSL.
- **Termux & CLI**: detect Termux and official companion plugins, compare APK signer certificate fingerprints, generate an allowlisted Czech setup script and stage it to Download without executing it.
- **Android Platform AIDL / GBL**: audit `.aidl` and `Android.bp` stable interface markers; inspect GBL release ZIPs and manually assess UEFI / AVB / Fastboot / slot / dynamic-partition requirements.
- Added Czech documentation for Magisk, TWRP, Termux, AIDL and GBL, plus an audit inventory of the uploaded archives.

### Czech manuals
- [Magisk / MagiskBoot / MagiskSU / Zygisk](docs/MAGISK_CZ.md)
- [TWRP / Recovery / build from source](docs/TWRP_CZ.md)
- [Termux / plugins / packages / scripts](docs/TERMUX_CZ.md)
- [AIDL / HAL / GBL / bootloader](docs/ANDROID_PLATFORM_CZ.md)
- [Uploaded reference archive audit](docs/ROOT_RECOVERY_RESEARCH_INVENTORY.md)

**Safety model:** no untrusted ZIP or shell script is executed automatically; module state operations require explicit confirmation and root authorization; TWRP build plans are generated but not run; Termux scripts are copied only; GBL images are inspected but never flashed by the compatibility checker.

## Version 0.45.0

### New in 0.45.0
- Added a searchable external-tool catalogue covering official Xiaomi Community / Mi Unlock, public MiForge projects, Termux ADB, third-party ROM guides, unverified commercial unlock offers and the supplied repository URL that returned 404. Each entry has a trust label, platform, source link, declared capabilities, caveats and an explicit integration policy. The catalogue itself never installs or launches a tool.
- Added a public-source review of MiForge MiUnlockTool: the project requests a Xiaomi-server signature for a device token; Xiaomi still checks the account and mandatory waiting period. The tool advertises saved login sessions, so it is listed as community software with account-session risk, not as an official client or bypass.
- Added **APK Manifest & Component Inspector**. It uses Android SDK `apkanalyzer` or a text manifest to list declared permissions, exported Activity / Service / Receiver / Provider components, intent filters and review warnings. It does not decompile private code, invoke components or inspect runtime app data.
- Added 16 focused tests for catalogue classification/search and manifest parsing, exported-component warnings and `apkanalyzer` process handling.
- No Xiaomi account/FRP/Find Device/waiting-period bypass, private third-party component access or automatic execution of unknown unlock services was added.
- See [Xiaomi external tools catalogue](docs/XIAOMI_EXTERNAL_TOOLS.md) and [APK Component Inspector](docs/APK_COMPONENT_INSPECTOR.md).

## Version 0.44.0

### New in 0.43.0
- Added encrypted, per-package and per-user permission profiles that capture runtime permission grants/revokes and package-scoped AppOps into ACID VAULT files (scrypt + AES-256-GCM).
- Added profile import with a no-write preview, target package/user selection, manifest-aware restore, per-action results and automatic skipping of runtime permissions no longer declared by the target application.
- Capture rejects ambiguous/missing user-specific runtime-permission state rather than mixing another Android user's grants. AppOps unavailability is recorded as a warning; Android/OEM refusals are reported and never bypassed.
- Added 18 focused permission-profile tests covering parsing, work-profile isolation, encrypted round-trip and wrong-password rejection, restore validation, declaration filtering and Package Manager/AppOps outcomes.
- Validation: 592 full-suite tests passed, `compileall` succeeded and the permission-profile GUI section passed an Xvfb smoke test. Physical-device permission restore and Windows installer execution were not performed.
- See [Encrypted Permission Profiles guide](docs/PERMISSION_PROFILES.md).

## Version 0.42.0

### New in 0.42.0
- Added **Fastboot Flash Queue** inside Flash Engine for a reviewed sequence of up to 32 individual partition images on one selected device.
- Added whole-queue preflight: every image is checked for file existence, supported image type, SHA-256, explicitly selected partition / A-B slot, current Fastboot or FastbootD mode, unlocked bootloader status, and device-reported target partition capacity.
- The queue rejects duplicate expanded partition targets and refuses a queue if any step fails preflight. It does not infer a partition order or select a firmware set automatically.
- Execution is sequential and serial-scoped. The existing FlashExecutor rechecks device presence, bootloader unlock state, mode, partition size and image SHA-256 immediately before every write.
- The queue stops on the first failure and reports completed, failed and skipped steps. It never automatically switches Fastboot/FastbootD, changes active A/B slot, wipes userdata, or attempts an automatic rollback.
- Validation: 16 dedicated Flash Queue tests, 573 full-suite tests, Python compile check and a Tk GUI smoke test passed. Physical device flashing remains unverified in this environment.
- See [Fastboot Flash Queue guide](docs/FASTBOOT_FLASH_QUEUE.md).


A clean-room Windows Android service/flashing suite prototype inspired by the
workflow categories of Leaf Flasher. This project does not include copied Leaf
Flasher source code or assets.

## Version 0.41.0

### New in 0.41.0
- Added a dedicated Android Debloater workspace, inspired by the workflow concepts of Universal Android Debloater Next Generation without copying its Rust application code.
- Added user/profile-aware system-package inventory that detects the active foreground Android user (including OEMs with nonstandard `pm list users` flags), plus filters by UAD-NG removal level / source / package state, search and Czech package descriptions.
- Added explicit manual download and local caching of the UAD-NG community package database; no network request or device inventory upload occurs at application startup.
- Added review-before-change operations using `pm uninstall -k --user`, `pm disable-user --user`, `pm enable --user` and `cmd package install-existing --user`. No root is required.
- Added protection for core Android services and common launchers / keyboards, UAD dependency checks, additional typed confirmation for Expert / Unsafe / unknown packages, CSV selection export and per-user state snapshots with restore.
- The Debloater acts only on preinstalled system packages; user-installed apps remain in APK Manager. Android / OEM policy refusals are reported rather than bypassed.
- Validation: 21 dedicated Debloater tests, 557 full-suite tests, Python compile check and a GUI smoke test; live behavior still depends on the connected device's Android Package Manager and OEM policies.
- See [Android Debloater guide](docs/DEBLOATER.md) and [UAD-NG attribution](NOTICE-UAD-NG.md).

## Version 0.40.0

### New in 0.40.0
- Added multi-device APK deployment for one APK or a validated split APK set. Operators can select up to 16 authorized ADB targets, preflight all devices before the first install, and receive a separate success/failure result for each device.
- Batch deployment runs sequentially to avoid competing installs over shared USB bandwidth. A device-specific failure is recorded and does not hide the remaining device results.
- The default user / replacement / downgrade / manifest permission / test-APK options are preserved from APK Manager and shown in the confirmation prompt.
- Full suite: 536 test cases passed; Python compilation passed. Physical multi-device deployment and Windows installer packaging still require a Windows runner and connected devices.

## Version 0.39.0

### New in 0.39.0
- Added a dedicated scrcpy workspace for Android screen mirroring and interactive control over USB or an already-paired wireless ADB connection.
- Added explicit selection of the scrcpy executable, version probe, exact ADB serial targeting, configurable resolution / FPS / video bitrate / codec, audio forwarding toggle, optional screen-off mode and recording.
- ACID FLASH only terminates the scrcpy process it launched. It does not kill unrelated scrcpy sessions or disable ADB.
- scrcpy is an external dependency. Download it only from the official Genymobile project; no third-party executable is bundled.
- Full suite: 529 test cases passed. Live scrcpy control requires the official binary and an authorized Android device.

## Version 0.38.0

### New in 0.38.0
- Added APK/device compatibility preflight using Android SDK Build-Tools `aapt`, connected-device API level, ABI list and `pm list features`.
- Added cryptographic APK signature verification through `apksigner verify --verbose --print-certs`, including signer certificate SHA-256 fingerprints when available.
- Added Android App Bundle (`.aab`) workflow: validate the bundle, use official `bundletool build-apks --connected-device --device-id=...`, validate the generated `.apks` archive, and install the matching APK splits onto the selected authorized device.
- Added a bounded app launch smoke test: verify installation, launch the package, diff new logcat output without clearing the device log buffer, and detect common Java crash / native fatal signal / ANR markers.
- The compatibility preflight is advisory, not a proof of runtime compatibility. The smoke test is a short launch check, not full test automation.
- Full suite: 515 test cases passed; Python compilation and GUI smoke checks passed. Live Android device and Windows emulator validation remain separate hardware checks.

## Version 0.37.0

### New in 0.37.0
- Added a dedicated Android SDK & Emulator workspace. It discovers the installed Android SDK root, Android CLI / legacy `sdkmanager`, Platform-Tools, `avdmanager` and the Android Emulator.
- Added explicit, operator-confirmed SDK package installation and update flows for Platform-Tools, Emulator, an Android API platform and an x86_64 Google APIs / Play Store system image. SDK licences are not accepted silently.
- Added AVD listing and creation, Android Emulator start / boot-complete detection, cold boot, optional virtual-device data wipe, emulator-only shutdown and hardware-acceleration checks.
- Set Android 17 (API 37) as the default emulator image while keeping the API level editable for compatibility testing.
- Added a shared APK workflow for physical ADB devices and running emulators: APK integrity / manifest inspection, package-ID display, serial-scoped install / update, and launching the installed app.
- Added optional Google Android CLI APK deployment with delta installation and an exact `--device` target. ADB remains the compatibility fallback; test-only APKs use ADB's `-t` switch.
- Retained the existing APK Manager's split APK, XAPK and bundletool `.apks` workflows for physical devices.
- The Windows emulator uses Google's `emulator.exe` directly. The new Android CLI's `android emulator` command is not used because Google's current documentation lists that command as disabled on Windows.
- Validation: 495 unit tests passed, Python compile checks passed, and the Android SDK / Emulator page passed a Tk GUI smoke test under Xvfb. A live Windows emulator and physical-device run are not claimed until tested on Windows hardware.
- See [Android SDK / Emulator guide](docs/ANDROID_RUNTIME.md), [APK compatibility / signature checks](docs/APK_COMPATIBILITY.md), [App Bundle deployment](docs/APP_BUNDLE_DEPLOYMENT.md) and [APK smoke testing](docs/APP_SMOKE_TEST.md).

## Version 0.36.0

### New in 0.36.0
- Added a Service Providers workspace for Octoplus FRP Tool, Chimera Tool and UnlockTool, with searchable high-level capability summaries, USB service modes, licence prerequisites and vendor update links.
- Added local Windows EXE selection / launch for each provider, without shell invocation or guessed command-line arguments.
- Added persistent provider executable paths and tests for provider discovery, validation, launching and settings persistence.
- Added `docs/PROVIDER_CONNECTORS.md` describing the current launcher boundary and future documented API/SDK adapter contract. Public vendor notes describe model-specific server operations, but no public reusable API/SDK was established; the operations remain vendor-owned and are not represented as native ACID FLASH operations.
- Validation: 473 unit tests passed; source compile, provider-page GUI smoke test and extracted-archive tests passed.

## Version 0.35.0

### New in 0.35.0
- Added a dedicated Remote Operations workspace focused on owner-authorized remote lock, managed passcode reset, reboot, wipe and enterprise release workflows.
- Added Google Find Hub and Google Account Recovery launchers for personal devices. The app explains that Find Hub erase does not remove the previously synced Google Account / FRP requirement.
- Added an ADB helper that opens Android account settings on an already-authorized device; account removal must be confirmed by the owner in the device UI.
- Added Google Android Management API support using a selected service-account JSON key and an enterprise ID. The UI lists only devices already enrolled in that enterprise and exposes LOCK, RESET_PASSWORD, REBOOT, WIPE and RELINQUISH_OWNERSHIP according to reported management mode and ownership.
- Added explicit WIPE handling for FRP reset data: preserve is the default; omitting PRESERVE_RESET_PROTECTION_DATA is allowed only for a Google-reported company-owned device managed by the configured enterprise. Personally-owned work-profile WIPE removes only the managed profile.
- Added typed device-ID confirmation for destructive enterprise operations, redaction of reset passwords from returned command metadata, persistence of only the service-account file path and enterprise ID, and validation tests for ownership / management-mode gates.
- Removed the unrelated Service Center workspace from the primary navigation. It remains in the source tree but is not part of the main workflow.
- Full suite: 466 tests passed; the Remote Operations page was smoke-tested under Xvfb. Live Google API actions require the user's own Enterprise configuration and were not called during tests.

## Version 0.34.0 (retained module, de-emphasized)

### New in 0.34.0
- Added the Professional Service Center workspace for repair intake, buyback, trade-in, pawn-device intake and technical inspection records. It is no longer shown in the primary navigation in 0.35.0.
- Added ADB/Fastboot identity prefill, IMEI Luhn check-digit validation, duplicate serial/IMEI warnings and a 35-point phone inspection checklist.
- Added ticket statuses, technician assignment, cosmetic grading, repair notes, labour/parts costing, photo/document attachments with SHA-256, external screening evidence records and append-only audit history.
- Added printable HTML inspection reports, including clear distinctions between internal checklist results, paid-provider screening and independent certification.
- Local database and evidence attachments live under `%APPDATA%\ACIDFlash\ServiceCenter`.

## Version 0.33.0

### New in 0.33.0
- Extended OTA Payload Dumper from full-only reconstruction to supported delta reconstruction when matching original partition images are provided.
- Added `SOURCE_COPY` and legacy `MOVE` operations, including source-extent bounds, source block-count matching, optional per-operation source hashes and `old_partition_info` image-size / SHA-256 verification.
- Added `ZERO` operation reconstruction according to the AOSP payload minor-version requirements.
- The GUI now accepts a folder containing original `partition.img` / `partition.bin` source images and uses it to mark eligible delta partitions for extraction.
- Source images are revalidated immediately before extraction; final target partition SHA-256 is checked before atomic publication.
- `DISCARD`, BSDIFF / SOURCE_BSDIFF, PUFFDIFF, BROTLI_BSDIFF, ZUCCHINI and LZ4 diff operations remain clearly unsupported; no approximate image is produced.
- Improved Magisk flash preflight: the selected boot / init_boot / vendor_boot / recovery partition must be reported as present and non-zero by the selected Fastboot serial, and the patched image must fit its reported capacity before flash.
- Full suite: 434 tests and 46 subtests passed; unittest, compileall and GUI smoke tests passed under Xvfb.

## Version 0.32.0

### New in 0.32.0
- Redesigned the main workspace after the Leaf Flasher workflow: grouped searchable navigation, a persistent selected-device header, clearer task cards and a compact service status footer. No Leaf Flasher code or artwork is copied.
- Added five vivid colour palettes (Lime, Aurora, Violet, Sunset and Ocean), manual theme switching and an optional timed palette rotation. The current theme and auto-rotation preference persist between launches.
- Added an OEM-aware Bootloader & Root workspace. It inspects Android/Fastboot unlock state, sends the standard or documented legacy unlock request for supported generic Fastboot devices, and explains OEM-specific routes for Samsung Download Mode, Xiaomi Mi Unlock and other manufacturers. The phone must still show and accept the physical unlock prompt; unlocking normally wipes user data.
- Added an expanded Magisk workflow: inspect the Android build, stage the matching stock boot image to the phone, install and launch a selected Magisk APK after validating its package ID (`com.topjohnwu.magisk`), discover available boot / init_boot / vendor_boot / recovery partitions in Fastboot, pull the same-device patched image and flash it to the selected supported partition. APK package ID is checked, but the APK signature is not cryptographically verified by this module; use the official Magisk release source.
- Added a device-specific Dial Codes catalogue with universal and known vendor entries, search, details and copy-to-clipboard. Codes are displayed only and are never dialled automatically; availability depends on model, firmware, region and dialer.
- Added a searchable Czech ADB / Fastboot command reference with category/tool filters, examples, explanations and impact/risk labels.
- Added OEM unlock recommendation and end-to-end ADB → Fastboot unlock tests, Fastboot partition discovery tests, UI navigation/theme smoke coverage and full regression validation. Full suite: 423 unit tests and 46 subtests passed; GUI smoke test passed under Xvfb.

## Version 0.31.0

### New in 0.31.0
- Added a Super Image Comparison workspace: compare two AOSP `lpdump` metadata reports and identify added, removed and changed logical partitions, group membership, readonly attributes, extent layouts, group capacity and metadata properties.
- Added separate slot selectors for both images, Android sparse super support via the configured `simg2img.exe`, and CSV export of all partition, group and super-metadata differences.
- Added a metadata parser with logical partition size calculation from AOSP extent sectors, group-capacity parsing and block-device size reporting. This comparison is read-only and never modifies either source image.
- Added validation, identical-image and change-detection tests. Full suite: 392 tests and 46 subtests.

## Version 0.30.0

### New in 0.30.0
- Added an AOSP `lpadd` workspace action to add a new logical partition or replace an existing partition's contents in a local `super.img` copy.
- Added `lpdump` preflight and postflight checks for existing partition names and group names. The requested group must exist, additions cannot silently duplicate a partition, and replacements must target an existing partition.
- Added sparse-super handling through the existing `simg2img` path for metadata inspection, temporary-directory budgeting for sparse source and input images, configurable temporary storage, and explicit free-space reporting.
- `lpadd` edits a staged copy only. The original source image is hash-checked before and after the operation; the output is published only after `lpdump` confirms the new metadata and SHA-256 is calculated.
- Added persistent `lpadd.exe` path configuration, add / replace and read-only options, optional image input for metadata-only partitions, plus tests for command generation, invalid inputs, group and partition-to-group checks, no-overwrite behavior, source preservation and failed postflight validation. Full suite: 387 tests and 46 subtests.

## Version 0.29.0

### New in 0.29.0
- Added a Dynamic Super Image Builder powered by AOSP `lpmake`: define logical partitions, group size limits, metadata slots, alignment and super device size, then build a sparse Fastboot super image or metadata-only image locally.
- Added per-partition image mapping, sparse input size inspection, readonly attributes, custom super name, force-full-image, auto slot suffixing and Virtual A/B metadata options.
- Added preflight validation for partition/group names, duplicate definitions, group capacity, exact device capacity, image-vs-partition size and AOSP alignment requirements. Build output is staged and published only after non-empty output and SHA-256 verification; no phone is flashed.
- Added tests for lpmake command generation, input validation, group sizing, sparse and metadata-only outputs, failure cleanup and no-overwrite handling. Full suite: 372 tests and 42 subtests.

## Version 0.28.0

### New in 0.28.0
- Added a Boot Image / AVB workspace for AOSP `unpack_bootimg.py` and `avbtool.py`: inspect and unpack boot, recovery and vendor_boot images including kernel, ramdisk, DTB, vendor ramdisk fragments and bootconfig.
- Added AVB `info_image`, `verify_image` with optional expected PEM key / chained partition metadata, and SHA-256 vbmeta digest calculation. Verification reports the actual avbtool result and does not silently treat missing reference images as success.
- Added persistent Python, `unpack_bootimg.py` and `avbtool.py` tool paths, background operations, safe new-folder extraction and report export. Existing source images remain unchanged.
- Added tests for AOSP command construction, image magic detection, extraction staging, symlink rejection, AVB verification failures and tool-path persistence.

## Version 0.27.0

### New in 0.27.0
- Added a Dynamic Partitions / `super.img` workspace for AOSP `lpdump` metadata inspection, partition-name discovery and selected logical partition extraction through `lpunpack`.
- Added live device-side slot and `super` discovery through serial-scoped ADB read commands, with a fallback to an already-installed `su` provider when normal shell access cannot read block metadata.
- Added Android sparse image detection and optional `simg2img` conversion before extraction, including conversion of multiple super image fragments supported by AOSP `lpunpack --image`.
- Added persistent paths for `lpdump`, `lpunpack` and `simg2img`, plus a dedicated UI page, background tasks, staging validation and no-overwrite publication of extracted partitions.
- Added tests for AOSP command construction, sparse metadata inspection and extraction, multiple super fragments, slot and serial validation, partial device reports and extraction cleanup. The full suite passes 348 tests and 30 subtests.

## Version 0.26.0

### New in 0.26.0
- Re-audited device administration to remove unnecessary application-level gates. Package, permission and AppOps operations can target system or user-installed applications and a selected Android user; the device reports actual OS/policy refusals.
- Added Android user/profile rename, guest mark-for-deletion, current/max user capacity, full per-user restriction inspection and set/clear controls using the Android Package Manager.
- Added APK install targeting for all users or one selected Android user, with operator-selectable replace, test-package, runtime-permission grant and debuggable-downgrade flags.
- Expanded custom Fastboot partition labels to 128 characters and permit uppercase, dot and hyphen characters in addition to the usual labels.
- Added operator-selected read-only Fastboot `getvar` queries, including `getvar all` and vendor-specific variables, alongside the standard device summary.
- Expanded automated coverage to 332 tests, including user restrictions/profile operations, per-user APK installation, custom Fastboot names and custom getvar validation.

### New in 0.25.0
- Expanded the iPhone/iPad workspace from diagnostics to actual service controls through libimobiledevice: pair/validate/unpair, app inventory, signed IPA install/uninstall, restart/sleep/shutdown, Recovery, TIFF screenshot, Developer Mode and Developer Disk Image management, process list, crash-report export and bounded syslog capture.
- Added Android XAPK import with archive-path validation, base/split manifest checks and OBB transfer.
- Added Google bundletool `.apks` installation with device-specific split selection, explicit serial selection and configured Java / bundletool paths.
- Added persistent `bundletool-all.jar` and Java executable settings; settings updates now preserve previously selected optional tool paths.
- Updated APK Manager and service documentation to match the expanded package and iOS controls.

### New in 0.24.0
- Added Windows Driver Manager through built-in PnPUtil: enumerate third-party driver packages, add/install a selected INF, install all INF packages from a folder tree, export OEM driver packages, and remove a published `oemNN.inf` package.
- Added direct PnP control of the selected USB device: rescan, restart, enable and disable by exact Instance ID.
- Added Fastboot temporary boot of a selected `.img` / `.bin` image, plus custom partition erase and format controls. FRP-related partition names are excluded from these generic maintenance operations.
- Added automatic Android users / work-profile discovery for permission grants, AppOps and package administration; manual numeric user IDs remain accepted.
- Added USB PnP device controls for re-scan, restart, enable and disable against the exact selected USB Instance ID.
- Added explicit controls for removal with `/uninstall` and optional `/force`; the force path is always separately selected and confirmed. Windows remains responsible for driver signature validation, device matching, administrator access and Code Integrity.
- The USB workspace now combines live device diagnostics and Windows driver-store administration. No third-party driver is silently downloaded or trusted.
- Added automated tests for Windows PnP commands, selected-device controls, Fastboot maintenance commands, and Android user/profile parsing. The complete suite contains 279 tests.

## Version 0.23.0

### New in 0.23.0
- Removed the shared-storage-only path filter from ADB File Manager. It can browse, pull, push, create, rename/move and delete any absolute Android path visible to the selected shell identity; optional root/su mode uses an already available root provider. Overwrite is an explicit operator option.
- Expanded Android device administration: package actions now include install-existing, suspend and unsuspend, while AppOps accepts Android-namespaced operation names. Existing grant/revoke, root shell and package controls remain serial-scoped.
- Replaced Flash Engine's preview-only flow with confirmed Fastboot image writing. It accepts known partition suggestions or custom partition names, rechecks serial, unlock state, Fastboot/FastbootD mode, partition size and image SHA-256 immediately before writing, and executes in a background worker. FRP/activation-protection partitions remain unsupported targets.
- Added official Fastboot bootloader unlock/lock, legacy OEM unlock/lock, A/B slot switching and reboot targets, each with a destructive-action confirmation and device-side OEM confirmation where supported.
- Added 7 Fastboot-control tests and expanded the complete test suite to 250 tests.

## Version 0.22.0

### New in 0.22.0
- Added Advanced ADB / Root / Shell workspace: inspect shell UID, test existing `su`, request `adb root` / `adb unroot`, request `adb remount`, and run a serial-scoped user shell or `su -c` command after an explicit per-command confirmation.
- Added Android permission administration: `pm grant` / `pm revoke` for the selected package and Android user, plus AppOps mode changes through `cmd appops set`.
- Removed ACID FLASH's third-party-only gate for force-stop and package administration. The UI can force-stop, enable, disable, clear data, or remove a package for a selected Android user, including preloaded packages where Android permits it.
- Expanded ADB File Manager from `/sdcard` only to arbitrary absolute device paths. It now supports optional existing `su` access, privileged TAR export, push, create-directory, rename/move and deletion after explicit confirmation.
- Added no-overwrite / overwrite choice and root-mode indicator to file operations. Android still decides whether the current shell or root identity can access protected paths.

### New in 0.21.0
- Added optional iPhone/iPad USB diagnostics through `idevice_id`, `ideviceinfo` and `irecovery`: USB device discovery, selected system information keys and read-only Recovery / DFU detection. ECID, IMEI and nonce values from Recovery output are filtered out. No activation, account, passcode or device security state is changed. The tools are optional and are not bundled.

### New in 0.20.0
- Added a read-only Android Package Inspector with full package inventory, APK paths, UIDs, user/system classification, package version, Min/Target SDK, installer, enabled state, requested permissions and explicitly granted permissions. Inventory can be exported to CSV; older Package Manager implementations fall back when `pm list packages -f -U` is unavailable.

### New in 0.19.0
- Added a standalone Fastboot Diagnostika workspace with a standard read-only `fastboot getvar` summary, operator-selected vendor-specific `getvar` queries and `getvar all`, bootloader / FastbootD state interpretation and selected partition-size hints. Unsupported variables and per-query timeouts do not discard the rest of the report. It never flashes, erases, unlocks, locks or changes slots.

### New in 0.18.0
- Added a read-only Android network diagnostics panel with IP addresses, routes, Wi-Fi, Android Connectivity, DNS resolver properties and short ICMP probes to distinguish common connectivity symptoms.
- Added strict host validation and fixed, serial-scoped ADB commands; individual command timeouts are reported without discarding the rest of the report.
- Added read-only AppOps inspection for a selected package using `cmd appops get`; ACID FLASH does not grant, revoke or modify app-op modes.
- Added Android boot/security status inspection for Verified Boot, bootloader lock properties, vbmeta/verity, OEM unlock properties and Device Owner/Profile Owner / active admin lines. It is read-only and does not remove management or bypass device locks.

### New in 0.17.0
- Added Android 11+ Wireless debugging pairing / connect / disconnect with host and port validation, one-time pairing code handling and serial-safe ADB discovery.
- Added read-only process monitor, foreground activity viewer, package details and per-package memory diagnostics.
- Added user-confirmed reboot controls for Android System, Recovery, Bootloader and FastbootD.
- Added read-only device health diagnostics for battery, thermal service, RAM, storage, IP routes/interfaces and Wi-Fi.
- Added bounded Android screen recording to MP4 (5–120 seconds), file signature validation, no-overwrite protection and cleanup of the temporary device-side recording.

### New in 0.16.0
- Added a dedicated Logcat & Bugreport workspace: bounded, serial-scoped Android log snapshots with priority/tag/text filters.
- Added Android package permission inspection using read-only `dumpsys package` output.
- Added explicit, user-confirmed Android bugreport ZIP collection with no-overwrite behavior and a warning that reports may contain personal data.
- Added direct PNG screenshot capture through `adb exec-out screencap -p`, with PNG signature validation and no-overwrite behavior.
- Bugreport collection runs in the background; no device data is erased or changed.

### New in 0.15.0
- Added encrypted Android shared-storage backups: selected public folders are pulled to a temporary workspace, packaged into an authenticated AES-256-GCM ACID VAULT, and the plaintext working folder is automatically removed.
- Added restore from encrypted Android data backups after password verification and GCM authentication; each file still gets SHA-256 verification before transfer to the phone, and existing device files are skipped.
- Added device-to-device migration with an encrypted `.acidvault` staging artifact instead of a persistent plaintext intermediate backup.
- Added encrypted-backup preflight to reject weak/short passwords before reading phone data.

### New in 0.14.0
- Added password-protected 7z AES archive creation, including header encryption so file and folder names are protected.
- Added password-protected 7z AES inspection and extraction using `py7zr`; extraction is staged in a temporary directory, path-checked, size-limited, and rejects symbolic links, special entries, duplicates and overwrites.
- Extended Android encryption diagnostics with FBE/FDE type, metadata-encryption and `vold.decrypt` properties plus a cautious CE/DE explanation.
- Hardened archive paths against Windows reserved names, alternate data streams and trailing dots/spaces.

### New in 0.13.0
- Added ACID VAULT: password-protected backup container using AES-256-GCM and scrypt key derivation. It encrypts the archive contents, including paths, and verifies authentication before extraction.
- Added safe ZIP extraction for regular ZIP / ZipCrypto and WinZip AES archives when `pyzipper` is installed. It rejects path traversal, symbolic links, duplicate paths, oversized archives and overwrites.
- Added optional known-password decryption of encrypted Apple MobileSync backups through `pyiosbackup`. The original backup remains unchanged; no password guessing or lock bypass is attempted. `pyiosbackup` is GPL-3.0 and is not bundled by default.
- Added a dedicated Šifrovaná data workspace and a password-protected restore workflow.

### New in 0.12.0
- Device-to-device transfer for two simultaneously authorized ADB devices. The source is copied into a local integrity-checked ACID FLASH backup, then restored to the target using the same fixed shared-storage allow-list. The intermediate backup is retained on the PC.
- Transfer preflight rejects identical source/target serials and invalid folder selections. Existing target files are skipped, never overwritten.

### New in 0.11.0
- Optional WhatsApp and WhatsApp Business public-media backup profiles for newer and legacy shared-storage paths. Only media files are copied; private chats, databases, keys and credentials are excluded.
- Automatic discovery of valid local iTunes / Apple Devices backup folders in common Windows locations; incomplete and symlinked folders are skipped.
- Split APK set installation: parses binary Android manifests, confirms matching package IDs, exactly one base APK and unique split names, then uses serial-scoped `adb install-multiple -r` after explicit confirmation.
- ADB app launcher: starts a selected installed package with Android’s `LAUNCHER` category after checking that the package exists on the chosen device.

### New in 0.10.0
- Guided Android shared-storage backup for DCIM, Pictures, Movies, Music, Download, Documents, Recordings and Ringtones.
- Versioned JSON backup manifest with per-file size and SHA-256 fingerprints.
- Restore from a manifest with path validation, SHA-256 verification and strict no-overwrite behavior.
- Background execution through the existing ADB transfer worker.
- iOS Backup Inspector for local unencrypted iTunes / Apple Devices backups: read-only metadata and Manifest.db index, search, CSV export and selected-file export with SHA-256.
- Read-only BusyBox / `su` path checks and heuristic USB interface labels for Qualcomm 9008, MediaTek Preloader/BROM, Samsung, Apple Recovery/DFU and Unisoc.


### Release hardening in 0.9.2
- Central application version metadata.
- Per-user rotating log file at `%LOCALAPPDATA%\ACIDFlash\logs\acid-flash.log` (or the platform user-data directory).
- Unhandled GUI callback exceptions are recorded to the log and shown with the log path.
- Windows x64 GitHub Actions workflow builds the portable package and Inno Setup installer, and publishes SHA-256 checksums as workflow artifacts.

### Professional Service Center
- Local repair, buyback, trade-in, pawn-device intake and inspection tickets; IMEI validation; duplicate-device warnings; 35-point phone checklist; technician assignment; status workflow; grading; labour/parts costs; evidence attachments; externally sourced risk-check records; append-only local audit history; HTML report export.
- Paid IMEI / blacklist providers and certified erasure engines are not bundled. Provider results can be recorded with provider/reference details; integration requires a valid business account/API agreement.

### Working features
- APK Manager: list installed packages, inspect package metadata, validate APK ZIPs and calculate SHA-256, install/update single or validated split APK sets using ADB, launch selected installed apps, and remove packages for the selected Android user after explicit confirmation (subject to Package Manager policy).
- Local Firmware Manager: recursive catalogue for ZIP/7Z/TAR/TAR.GZ/TGZ/IMG/payload.bin, streaming SHA-256 fingerprinting, CSV export and handoff to existing analyzers.
- ADB File Manager for arbitrary absolute device paths: browse folders, Pull / Push, create folders, rename / move and delete with explicit confirmation; optional root-mediated access is available where `su` works.
- Installed package list export to UTF-8 CSV and APK backup for readable base/split APK files with a per-file `backup-manifest.csv`.
- ACID VAULT encrypted backup/restore using AES-256-GCM and scrypt; safe ZIP / WinZip AES and 7z AES archive creation/extraction; optional known-password decryption of encrypted iTunes backups.
- Shared-storage backup, restore and direct device-to-device migration for common user folders and optional WhatsApp / WhatsApp Business media directories, with a retained PC staging backup, JSON manifest and SHA-256 verification.
- Extended Android diagnostics and administration: read-only system reports plus user-confirmed package, permission, AppOps and shell controls. Root shell is used only when `su` or `adb root` is already available.
- Extended read-only Android diagnostics: build fingerprint, ABI, Verified Boot, FBE/FDE and metadata-encryption hints, battery, storage, display size/density, SELinux runtime mode, BusyBox path and `su` binary presence (not proof of granted root).
- Guarded Recovery ADB Sideload: ZIP structure inspection, known OTA/Recovery marker detection, explicit target serial, confirmation dialog and background ADB transfer.
- Read-only Windows USB/PnP diagnostics for present USB/Android/ADB/MTP/Fastboot/WinUSB interfaces, with heuristic labels for Qualcomm 9008, MediaTek Preloader/BROM, Samsung, Apple Recovery/DFU and Unisoc interfaces.
- Recovery ADB discovery recognizes the `sideload` state from `adb devices`.
- Dark desktop UI with workspace navigation.
- Android 11+ Wireless debugging pairing, connect and disconnect with host/port validation and no stored pairing code.
- Read-only process list, foreground activity viewer, package metadata and per-package memory diagnostics.
- User-confirmed ADB reboot into System, Recovery, Bootloader or FastbootD.
- Hardware and network snapshot for battery, thermal service, RAM, storage, routes, interfaces and Wi-Fi.
- Bounded Android screen recording to MP4 with file validation and temporary remote-file cleanup.
- Read-only ADB, Recovery ADB, Fastboot and FastbootD device discovery.
- Reads Android properties and selected Fastboot variables.
- Fixed read-only diagnostics and text report export.
- ROM ZIP/TAR inspection and explicit metadata-based device checks.
- Platform Tools ZIP import, tool path selection and persistent settings.
- OTA `payload.bin` inspection, partition operation analysis and supported full OTA reconstruction.
- Direct OTA ZIP input: streams one unambiguous `payload.bin` member to a private temporary path without extracting arbitrary archive entries.
- Full OTA extraction supports `REPLACE`, `REPLACE_BZ`, and `REPLACE_XZ`; operation blobs and final SHA-256 are checked when the manifest provides them.
- IMG format recognition for Android boot image, AVB vbmeta, Android Sparse Image, ext filesystem, EROFS, DTB and common compressed streams.
- Android Sparse IMG to RAW IMG conversion with streaming writes, RAW/FILL/DONT_CARE/CRC32 handling, whole-image CRC32 checks, and SHA-256 output digest.
- Curated searchable device/codename catalogue with exact codename and model/alias matching.
- Flash Engine performs a serial-scoped Fastboot preflight and can execute a second-confirmed image write after revalidating the target device and image.
- Automated core tests for ADB/Fastboot parsing, wireless pairing validation, process monitoring, device controls, hardware diagnostics, bounded screen recording, archive inspection, OTA parsing/extraction, sparse conversion, database lookup, Sideload ZIP checks, USB PnP parsing, file manager path protections, APK handling, per-user administration and custom Fastboot getvar (332 tests in this source version).

### Not implemented / limitations
- Fastboot `flashall`, vendor-specific ROM scripts, automatic device-specific partition mapping and automatic firmware compatibility certification are not implemented. Individual image writes, official bootloader controls, slot switching and reboot targets are available in Flash Engine.
- OTA Payload Dumper supports payload major version 2 and complete full payloads (`minor_version=0`) using `REPLACE`, `REPLACE_BZ` and `REPLACE_XZ`. Legacy major version 1, delta payloads, and source-dependent or other operation types are not extracted. One compressed operation is limited to 256 MiB.
- OTA vendor signature verification is not implemented. Final partition SHA-256 is checked only when the manifest provides it.
- OTA ZIP import accepts one `payload.bin` member, refuses ambiguous or encrypted members, and limits the uncompressed payload to 64 GiB.
- Sparse IMG conversion supports Android Sparse format version 1 and expands `DONT_CARE` chunks as zero bytes. Default expanded output limit is 64 GiB. It is not a filesystem repair or compatibility validator.
- The device database is a curated starter selection sourced from the public LineageOS Device Wiki, not a complete catalogue or guarantee of current builds. Exact device codename/model matches do not guarantee ROM compatibility.
- IMG Analyzer is a read-only format/header check, not a complete filesystem, AVB, boot-image, signature, or device-compatibility validator.
- Platform Tools are imported from a ZIP downloaded manually from Google's official page. The app does not download them automatically.
- ROM matching is only a metadata pre-check. It does not validate anti-rollback, firmware base, region, partition layout, bootloader version, dynamic partition constraints, or all installer logic.
- ADB Sideload invokes the real `adb -s SERIAL sideload PACKAGE.zip` command after explicit confirmation. It checks ZIP structure and known OTA/Recovery markers, but does not verify the package signature, full compatibility or recovery's final installation result.
- USB Driver Manager uses Windows PnPUtil to add/install, enumerate, export and remove third-party driver packages, and to rescan/restart/enable/disable the selected USB device. It does not silently download drivers or override Windows signature / Code Integrity policy. Driver-specific OEM repair packages and vendor-specific diagnostic suites are not bundled.
- APK Manager installs a single `.apk`, individually selected split `.apk` files, `.xapk` containers (including OBB transfer), and Google bundletool `.apks` sets with device-specific APK selection. The `.apks` workflow requires external bundletool and a compatible Java runtime (JDK 17+ recommended). APK publisher certificate trust is not independently checked; Android Package Manager performs install-time signature and compatibility checks. Package administration is not limited to third-party apps; Android Package Manager may reject protected or policy-managed packages. The module does not provide app-data backup/restore.
- The Android Storage Inspector report is read-only. Actual mount/unmount or filesystem changes can be issued explicitly from the ADB / Root / Shell workspace when the device identity and mount policy permit them; they are not automatic operations in the inspector.
- Firmware Manager is a local file index only; it does not download firmware, validate publisher signatures, or establish device compatibility. SHA-256 provides a file fingerprint, not authenticity. The scan is limited to 5,000 supported files.
- ADB File Manager accepts arbitrary absolute Android paths and supports optional existing-su root mode for browse/pull/push/mkdir/rename/delete. Device permissions, SELinux and mount policy still apply. Existing destinations are protected by default; overwrite can be explicitly enabled.
- APK backup copies readable APK files only. It does not back up application data, accounts, credentials or protected content. Some APK paths may be unreadable to the ADB shell user; split APKs remain separate. Restore/install compatibility is not guaranteed.
- iOS Backup Inspector reads local Apple MobileSync backups. Unencrypted modern `Manifest.db` backups are browsable directly. Encrypted backups can be unpacked only with their correct user-supplied password and the optional external `pyiosbackup` package (GPL-3.0); the dependency is not bundled by default. Legacy `Manifest.mbdb` parsing is not implemented. Export is limited to data files actually present in the selected backup.
- Shared-storage backup copies only accessible files from selected public user folders and optional WhatsApp / WhatsApp Business media directories. It does not recover deleted files, copy private application databases, restore accounts or credentials, or bypass Android scoped-storage / permissions. Restore verifies SHA-256 and skips files that already exist; it does not overwrite.
- Dedicated diagnostic reports remain read-only by design; write/admin controls are available separately in Správa zařízení, Flash Engine, Správce souborů and USB Driver Manager. The ADB / Root / Shell tab accepts operator-entered commands, including commands that modify the device. Some Android/OEM builds omit properties or commands, which are reported as unavailable.
- Wireless ADB requires Android Wireless debugging support (normally Android 11+) and manual entry of the phone's pairing and connection ports. The temporary pairing code is passed to the local `adb pair` process argument and may be observable by a local administrator while that process runs; it is not saved by ACID FLASH.
- Process and hardware diagnostics depend on Android/OEM `ps`, `dumpsys`, `ip` and `/proc` output. Missing or restricted output is reported as unavailable. Confirmed Force-stop can target user or system packages; Android may reject protected services, and stopping core packages can disrupt the UI.
- Screen recording requires the device's `screenrecord` command and enough shared storage. The temporary device file is removed on a best-effort basis; local MP4 recordings may contain sensitive screen content.
- Reboot controls send explicit `adb reboot` targets after confirmation. A successful command response does not prove that the device reached the selected mode. Fastboot reboot, slot and bootloader controls are available separately in Flash Engine.

See [docs/IOS_DEVICE_SERVICE.md](docs/IOS_DEVICE_SERVICE.md), [docs/DEVICE_MANAGEMENT.md](docs/DEVICE_MANAGEMENT.md), [docs/ENCRYPTED_DATA.md](docs/ENCRYPTED_DATA.md), [docs/REFERENCE_TOOLS.md](docs/REFERENCE_TOOLS.md), [docs/IOS_BACKUP_INSPECTOR.md](docs/IOS_BACKUP_INSPECTOR.md), [docs/DEVICE_DATA_BACKUP.md](docs/DEVICE_DATA_BACKUP.md), [docs/APK_MANAGER.md](docs/APK_MANAGER.md), [docs/FIRMWARE_MANAGER.md](docs/FIRMWARE_MANAGER.md), [docs/ADB_SIDELOAD.md](docs/ADB_SIDELOAD.md), [docs/USB_DIAGNOSTICS.md](docs/USB_DIAGNOSTICS.md), [docs/ADB_FILE_MANAGER.md](docs/ADB_FILE_MANAGER.md), [docs/APP_BACKUP.md](docs/APP_BACKUP.md) and [docs/EXTENDED_DIAGNOSTICS.md](docs/EXTENDED_DIAGNOSTICS.md) for workflow details and limitations.

## Requirements
- Windows 10/11 x64
- Python 3.10+ (Python 3.12 recommended)
- `cryptography` for the ACID VAULT format
- `pyzipper` for WinZip AES ZIP archives (installed by `requirements.txt`)
- `py7zr` for encrypted 7z AES archives (installed by `requirements.txt`)
- Optional Google bundletool `bundletool-all.jar` and a compatible Java runtime (JDK 17+ recommended) for `.apks` APK Set installation
- Optional libimobiledevice / libirecovery command-line tools for iPhone/iPad servicing
- Optional external iOS encrypted-backup integration: `pyiosbackup` (GPL-3.0; install separately and review license before redistribution)
- `google-auth[requests]` for authorized Android Enterprise remote operations via Android Management API

## Run on Windows
```powershell
py -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
python main.py
```

Open **Nastavení → Android SDK Platform-Tools → Otevřít oficiální stažení**.
Download the Windows Platform-Tools ZIP from Google's page, then use
**Importovat stažený ZIP**.

Official source: https://developer.android.com/tools/releases/platform-tools

## Run tests
```powershell
python -m unittest discover -s tests -v
```

## Build on Windows
```powershell
pip install pyinstaller
pyinstaller --noconfirm --clean --windowed --name ACID-Flash main.py
```

Or run `build_windows.bat`. It runs tests, creates a portable ZIP, and creates the Inno Setup installer when Inno Setup 6 is installed. Build Windows executables on Windows, not Linux. See [docs/WINDOWS_BUILD.md](docs/WINDOWS_BUILD.md) for the automated GitHub Actions build. The workflow runs on pull requests, pushes to the main branches, version tags, and manual dispatch.

## Application logs

The application keeps a rotating local log in `%LOCALAPPDATA%\ACIDFlash\logs\acid-flash.log` on Windows. The log stays on the computer and is not uploaded automatically.

## Encrypted data and limitations

ACID VAULT uses scrypt (N=32768, r=8, p=1) and AES-256-GCM. A wrong password or modified ciphertext fails authentication. The password is not stored. A temporary plaintext TAR is used during restore so the GCM authentication tag can be verified before extracted files are exposed; use full-disk encryption on the PC for sensitive data. The encrypted Android backup workflow also stages selected shared-storage data in a temporary working folder, encrypts it into an ACID VAULT and removes the working folder when complete. Temporary-file deletion is not guaranteed secure erasure on SSDs or journaled filesystems. The vault is a new ACID format, not a BitLocker, FileVault, Android FBE, iOS Data Protection or third-party container unlocker. Password loss means the ACID VAULT cannot be recovered.

ZIP extraction rejects unsafe paths, symbolic links, duplicate targets, overwrites, more than 100,000 entries and more than 20 GiB uncompressed content. WinZip AES uses `pyzipper`; legacy ZipCrypto is supported for compatibility but is not recommended for creating new archives. 7z AES creation, inspection and extraction use `py7zr`; newly created archives encrypt both file contents and headers. The development environment used for this source snapshot could not download `py7zr`, so the 7z adapter is unit-tested with a mocked API and still needs verification against real encrypted 7z fixtures on Windows.

Encrypted Apple backups are decrypted only with the correct password provided by the owner. The optional `pyiosbackup` package is GPL-3.0; install and review its license separately before redistributing it with a packaged application. ACID FLASH does not guess passwords, extract keychain secrets, bypass device passcodes or unlock a device. Android and iOS device-level encryption remains protected by OS/hardware keys and device unlock state; copying ciphertext from a locked device does not make it readable.

## Safety architecture
Device-changing operations are available through serial-scoped ADB, root/su and
Fastboot controls. They include arbitrary shell commands, package and permission
administration, AppOps, file operations on device paths visible to the current
identity, ADB sideload, APK installation, confirmed Fastboot image writes,
bootloader unlock/lock, A/B slot selection and reboot targets. Remote Operations
uses Google Find Hub for personal-device owner workflows and Android Management
API for devices that were already enrolled into an enterprise. Google Enterprise
WIPE can clear FRP reset data only when the authenticated enterprise manages a
Google-reported company-owned device; this is official deprovisioning, not a
consumer FRP bypass. FRP, Google account, MDM, Knox Guard, finance-lock and Apple
Activation Lock bypasses are not supported. See [docs/REMOTE_OPERATIONS.md](docs/REMOTE_OPERATIONS.md).


## Windows x64 build

Run `build_windows.bat` on a Windows 10/11 x64 computer with Python 3.12. The script creates a local virtual environment, installs dependencies, compiles the source, runs the test suite, and builds the portable application with PyInstaller. When Inno Setup 6 is installed, it also builds `ACID-FLASH-Setup-0.38.0-x64.exe`.

The GitHub Actions workflow in `.github/workflows/windows-build.yml` performs the same tests and packaging on a GitHub-hosted Windows runner and uploads the output as a 30-day workflow artifact.

A successful package build does not replace testing ADB, Wireless debugging, screenrecord, Recovery Sideload, MTP, USB drivers, Fastboot, or firmware compatibility on physical Android devices. Fastboot write operations require the actual device to be unlocked and are not yet validated on physical test devices in this development environment.

### Lock Service Center (0.53.0)

Version 0.55.0 expands the Advanced Service Erase page with explicit Fastboot partition erase, Android system/recovery/bootloader restart, and a launcher for Android's native account settings. Account credentials and account changes remain in the official on-device UI. Existing Fastboot flash, Fastboot `-w`, app-data clearing, and iOS erase/restore workflows remain available. All destructive operations require device-scoped validation and explicit confirmation.
Evidence-based diagnostics for FRP, Apple Activation Lock, MDM/Knox, finance restrictions, carrier/SIM locks and bootloader state. Includes official owner/OEM/administrator/carrier resolution guidance and sanitized JSON service reports. It does not bypass authentication, activation, MDM, finance or account controls. See `docs/LOCK_SERVICE_CENTER.md`.
