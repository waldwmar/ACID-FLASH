# Reference tools supplied for ACID FLASH

This document separates observations made directly from the supplied files from capabilities described by public product pages. Installers and APKs were inspected as archives / static PE or ELF data only; none of the supplied executables or APKs was launched.

## Static observations from the supplied files

| Supplied file | Directly observed | Implementation consequence |
|---|---|---|
| `Dr.Fone v5.3.14.1090 (Premium).apk` | 237 MiB APK; package ID `com.wondershare.drfoneapp`. Static DEX/resource identifiers include phone-to-PC and phone-to-phone transfer, WhatsApp transfer/backup/recovery, deleted-data recovery, and iOS/Android repair workflows. Native libraries include `libWhatsappTransfer.so`, `libAndroidAppleService.so` and `librecovery.so`. These names indicate code/features present, not proof that each workflow works in this APK build. The APK was not installed or executed. | Inspired scoped phone data management. ACID FLASH backs up accessible shared-storage folders and optional WhatsApp public media; it does not claim private app-data, chat-database decryption, deleted-file recovery or system repair. |
| `install_octoplus_FRP_3.1.1.2.exe` | PE32 Windows GUI installer. Static version strings identify `Octoplus FRP Tool Setup` and `Octoplus FRP Tool`. | Read-only USB classification was expanded for Qualcomm 9008 and MediaTek Preloader/BROM. No FRP bypass or account-lock removal is implemented. |
| `Impactor-windows-arm64-setup.exe` and `Impactor-windows-x86_64-setup.exe` | Two separate Windows setup files. Their PE bootstrapper is a 32-bit NSIS installer; the filenames identify their intended package variants, but the embedded application architecture was not independently verified. | They are retained as a future reference for an optional iOS/iPadOS sideloading module. No IPA signing or Apple-account workflow is implemented in this Android-focused release. |
| `busybox-1.36.1.0.zip` | Contains `libbusybox.so` shared libraries for `riscv64`, `armeabi-v7a`, `x86`, `arm64-v8a` and `x86_64`. ELF headers were checked on the included architecture variants. It does not contain a standalone Windows executable. | ACID FLASH checks whether a BusyBox command is already present on an Android device. The supplied archive is not blindly installed or bundled. |
| `iphone-data-recovery.exe` | PE32 Windows GUI installer with Inno Setup strings. Embedded metadata contains both `Apeaksoft iPhone Data Recovery` and `ProductName=imyPass iPhone Data Recovery`, plus an imyPass update URL. The branding is inconsistent and the feature set was not verified from the installer alone. | The iOS Backup Inspector is implemented against the documented local Apple backup format, not by executing or reusing this installer. |
| `apk-installer-and-launcher.zip` | ZIP contains one `APKLnchrSetup.exe` installer. The archive timestamp is 2013-05-25. The application payload was not installed or run. | APK installation and launching through ADB are provided by ACID FLASH APK Manager, including manually selected base + split APK files, `.xapk` extraction/OBB transfer and device-specific `.apks` installation through Google bundletool. |

## Publicly described capabilities used as inspiration

- Wondershare Dr.Fone publicly describes Android/iOS backup, restore and recovery functions. These advertised functions do not imply that every feature is possible through ordinary ADB access; protected app data and encrypted backups remain out of scope. [Dr.Fone toolkit](https://drfone.wondershare.de/buy/drfone-full-toolkit-1.html) · [iPhone data recovery](https://drfone.wondershare.com/data-recovery-iphone.html)
- Octoplus publicly describes device service operations including FRP reset through specialized device modes. ACID FLASH uses only the diagnostic value of identifying USB service interfaces and does not implement the reset/bypass functions. [Octoplus FRP Tool](https://octoplusbox.com/en/products/octoplus-frp-tool-dongle/)
- Impactor publicly describes iOS/iPadOS/tvOS application sideloading. This remains a separate future iOS module because Apple signing and provisioning are distinct from Android ADB installation. [Impactor project](https://github.com/claration/impactor)
- BusyBox is a multi-call Unix utility suite, but the supplied ZIP contains Android shared libraries rather than an immediately usable Windows CLI. [BusyBox](https://busybox.net/)
- The APK Installer and Launcher listing describes ADB-based installation from Windows; the supplied archive itself only contains its installer. [Listing](https://apk-installer-and-launcher.en.softonic.com/)

## Safety boundaries

ACID FLASH does not implement FRP / Google account bypass, Activation Lock bypass, MDM removal, password/keybag cracking, covert access to protected app directories, or unauthorized device unlocking. Diagnostics do not claim that a device is unlocked merely because an executable such as `su` is present.


## Additional files supplied on 25 December 2026

The later upload batch is documented in full in [REFERENCE_FILES_AUDIT_2026-12-25_CS.md](REFERENCE_FILES_AUDIT_2026-12-25_CS.md). Highlights: the two Apeaksoft "crack" ZIPs contain metadata/images/torrent only, not installers; `FRP_Bypass.apk` is a legacy FRP-labelled APK and is not integrated; `CROM_Serviceunlock_v1.0.4.apk` is a legacy Samsung-signed `com.sec.android.app.kwb` package with static IMEI/token/unlock strings and system shared UID; the Google GSF Login APK is an old system component with shared UID and legacy target SDK; Huawei AppGallery is vendor-specific and declares many privileged permissions; DroidAide has an Authenticode certificate table naming KeysUn Software but the signature was not cryptographically validated; the Git installer certificate chain names Johannes Schindelin and Microsoft but likewise requires local Authenticode verification.

ACID FLASH 0.50.0 adds a read-only Artifact Inspector to inspect these and future files locally. It does not execute or install them.
