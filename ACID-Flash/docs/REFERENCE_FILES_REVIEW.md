# User-supplied reference files: review notes

The following user-supplied files were inspected as input artifacts only; none was executed or installed on a device.

- `an1store.apk`, `aptoide.apk`, `apk-installer-by-uptodown-0-2-65.apk`, `androidide-v2.7.1-beta-arm64-v8a.apk`, `Device Policy 172.40.5 (11005880).apk`, and `Hidden Settings v1.8.4 (Premium).apk` are APK containers. ACID FLASH already has APK inspection / deployment workflows. This update adds its own allowlisted Android Settings Shortcuts rather than bundling or redistributing those APKs.
- `AndroidManifest.xml` is a plain XML Android manifest with a single launcher activity and label `acidnatvoumamu`; it is not a Xiaomi unlock tool.
- `DongleManager.7z` has a 7-Zip archive signature. Its inner payload was not imported or executed; its relevance and provenance need separate inspection with a trusted archive utility.
- `h2testw.exe` is a Windows PE executable. It was not run and is unrelated to Xiaomi account authorization or bootloader unlocking.
- `Magisk_scripts_module_installer.sh at master · topjohnwu_Magisk` is a browser-saved HTML/Web Archive, not an executable shell script. It was not run. Use the Magisk Module ZIP Inspector on a real module ZIP instead.

ACID FLASH does not bundle third-party APKs, DLLs, driver packs, EXEs or shell scripts from these attachments. An app package or executable should be obtained from its original publisher and reviewed before installation.
