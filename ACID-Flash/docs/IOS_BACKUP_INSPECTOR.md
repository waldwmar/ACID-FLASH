# iOS Backup Inspector

## Open a backup

The inspector reads a local iTunes / Apple Devices backup directory. Select the device-specific folder containing `Info.plist` and `Manifest.plist`; newer backups also contain `Manifest.db`.

The inspector displays basic device metadata and reads the `Files` table in `Manifest.db` using a read-only SQLite connection. Search the file index by domain or relative path, export the index to CSV, or export one selected data file. Individual exports are written to a new destination and receive a SHA-256 digest. Existing output files are never overwritten.

## Encryption and format limits

`Manifest.plist` is checked for `IsEncrypted` before opening `Manifest.db`. Unencrypted modern backups can be browsed directly. Encrypted backups can be unpacked to a separate destination only when the owner supplies the correct iTunes / Apple Devices backup password and the optional external `pyiosbackup` integration is installed. The original source backup is not intentionally modified. No password guessing, brute forcing, keychain secret extraction, Activation Lock removal or device/account security bypass is performed. `pyiosbackup` is GPL-3.0 and is not included in the default application bundle; review its license before redistributing it with ACID FLASH. Older backups that use `Manifest.mbdb` instead of `Manifest.db` are not currently supported.

This is a backup browser/exporter, not live-device recovery or undelete software. It can only export files that are present in an accessible local backup. Decrypting an encrypted backup requires the password; having the backup files alone is insufficient. A backup may omit data that was not included by Apple's backup policy or by the source application. Exported files are raw backup contents; application-specific interpretation may require another viewer.

## Technical format notes

Modern backups use `Manifest.db`, a SQLite database with a `Files` table mapping a 40-character `fileID` to `domain`, `relativePath`, flags and a binary property-list metadata blob. Data files are stored under a two-character prefix directory matching the beginning of `fileID`. These details are described in the iOS backup format references below.

References: [Manifest.db and Manifest.plist format](https://www.iosforensics.app/en/artifacts/backup-manifest), [iOS backup format overview](https://theapplewiki.com/wiki/ITunes_Backup), [iOS backup file layout](https://dariusf.github.io/blog/ios-backups/).


## Automatic discovery

The inspector can search the common local Apple MobileSync backup locations used by iTunes and Apple Devices on Windows, including the roaming-profile and user-profile locations. It checks candidate folders for valid `Info.plist`, `Manifest.plist` and, for unencrypted backups, `Manifest.db` metadata. Incomplete folders and symlinked candidates are skipped. The newest modified valid backup folder is preselected; users can still choose another backup manually.
