# Shared Android data backup and restore

## Backup

1. Enable USB debugging on the Android device and authorize this computer.
2. Open **Záloha a obnova dat** and select the online, authorized ADB device.
3. Select the shared-storage folders to copy.
4. Choose an existing folder on the PC as the destination and confirm.

ACID FLASH creates a timestamped `ACID-FLASH-backup_<serial>_<timestamp>` folder. The folder contains the selected Android directories and `acid-flash-data-backup.json`. The manifest records the source serial, selected-folder outcomes, file sizes and SHA-256 hashes.

## Restore

1. Select the target authorized ADB device.
2. Choose the `acid-flash-data-backup.json` manifest from a prior ACID FLASH backup.
3. Review the target and confirm the restore.

Each local file is checked against its manifest SHA-256 before transfer. The app creates missing directories below the selected standard shared-storage folders and uses ADB push with an existence check. Existing files are skipped, not overwritten. A backup from one device can be restored to another, but Android apps may not recognize app-specific files without their own import workflow.

## Scope and limitations

Supported shared folders: `DCIM`, `Pictures`, `Movies`, `Music`, `Download`, `Documents`, `Recordings` and `Ringtones`, all under `/sdcard`. Optional WhatsApp and WhatsApp Business media profiles support the newer `Android/media/.../Media` path and legacy `/sdcard/WhatsApp.../Media` path. Select only the profile whose directory is present. Availability depends on Android version, OEM behavior, storage permissions and the device's ADB shell access. Missing or inaccessible folders are reported rather than silently treated as backed up.

This feature is a file-copy backup, not forensic data recovery. It does not search unallocated storage, recover deleted content, copy private `/data/data` application directories, export account credentials, decrypt protected backups, or bypass a lock / MDM / FRP / Activation Lock. It does not back up the complete phone image.

The JSON manifest is a local integrity record, not a digital signature or proof of authenticity. Keep the backup folder safe and do not edit the manifest or file contents before restore.


## WhatsApp media profiles

Optional profiles support the public media directories used by WhatsApp and WhatsApp Business on newer and older Android storage layouts. The newer WhatsApp path is `Android/media/com.whatsapp/WhatsApp/Media`; older installations may still use `WhatsApp/Media`. WhatsApp Business uses the `com.whatsapp.w4b` media directory on newer Android versions. [Path reference](https://dognas.app/blog/whatsapp-filling-your-phone-free-up-space/). They copy only files below the public `Media` directory, for example received photos, videos, audio and documents when those files are present and readable. The profile does not access message databases, encryption keys, app-private data, account information or deleted content.

The newer and legacy paths are separate checkboxes because devices and app versions may use different layouts. Only select the profile whose directory is present on the device. Restore writes files back under the exact selected profile path and skips files that already exist. Android storage permissions and OEM restrictions may make a path unavailable.


## Transfer between two Android devices

1. Connect both phones to the same PC and authorize the computer on each phone.
2. Open **Záloha a obnova dat** and refresh the source/target device selectors.
3. Choose two different authorized ADB devices and select the folders to migrate.
4. Choose an existing PC folder for the staging backup and confirm the transfer.

ACID FLASH first creates the same timestamped backup used by the normal backup workflow. It then verifies each local file against the SHA-256 manifest and pushes it to the target below the corresponding shared-storage folder. Existing target files are skipped and never overwritten. The intermediate backup remains on the PC, including its manifest, so the user can inspect it or retry a restore separately.

This is a user-file migration, not a complete phone clone. It does not transfer installed apps with their private data, device settings, accounts, credentials, protected app databases, messages, or deleted files. WhatsApp profiles migrate only readable public media. Android app-specific import workflows may still be required on the target device.
