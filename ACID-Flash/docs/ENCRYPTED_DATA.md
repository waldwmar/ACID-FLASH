# Encrypted Data workspace

## ACID VAULT

ACID VAULT is ACID FLASH's own password-protected backup container. It packages a selected folder and encrypts the archive stream with AES-256-GCM. A key is derived from the supplied passphrase with scrypt (`N=32768`, `r=8`, `p=1`). The random salt and nonce are stored in the public header; the archive paths and payload remain encrypted. The header is authenticated as additional authenticated data.

The password is only held for the duration of the operation and is not written to settings, logs or the backup. A wrong password or modified payload fails GCM authentication. The app does not offer a password reset or recovery process. Keep a second copy of the password in a password manager.

Restore writes only into a new, non-existing destination folder. It rejects absolute paths, `..` path components, symbolic and hard links, device nodes, unsupported TAR entries, more than 100,000 files, and more than 20 GiB of expanded file data. The decryptor first creates a temporary plaintext TAR so it can authenticate the complete GCM tag before making restored files visible. The temporary TAR is deleted automatically after the operation, but deletion is not guaranteed secure erasure on SSDs or journaled filesystems. Use full-disk encryption on the PC and a trusted local destination for sensitive data.


## Encrypted Android shared-storage backups

The Android backup workspace offers an encrypted mode. ACID FLASH reads only the existing shared-storage allow-list (photos, downloads, media and selected public WhatsApp media paths), writes a temporary working backup and then wraps that folder in an authenticated ACID VAULT. The persistent output is the `.acidvault` file; the temporary plaintext working folder is removed when the operation finishes.

Restore requires the correct VAULT passphrase. The entire encrypted payload is authenticated before files are exposed to the restore workflow; each file is then checked against the SHA-256 value in the manifest before being pushed to the selected authorized ADB device. Existing target files are skipped, not overwritten. The encrypted device-to-device transfer uses the same process and retains only the encrypted staging VAULT.

The temporary working folder is still plaintext while the backup is being created and while the authenticated restore is being performed. Its automatic deletion is not secure erasure, especially on SSDs, copy-on-write or journaled filesystems. For sensitive material, enable BitLocker or another full-disk encryption solution on the PC and use a trusted destination. This workflow does not access Android app-private data, accounts, credentials or hardware-bound device keys.

## ZIP archives

The ZIP reader supports unencrypted ZIP, legacy ZipCrypto for compatibility, and WinZip AES through `pyzipper`. `pyzipper` is installed by the default `requirements.txt` and collected by PyInstaller for Windows builds. Legacy ZipCrypto is not recommended for creating new archives; use ACID VAULT or a modern AES archive instead.

Extraction is manual rather than calling an archive library's generic `extractall`. It rejects path traversal, absolute paths, symbolic links, duplicate targets, existing output folders, excessive entry counts and more than 20 GiB of uncompressed data. The password is not saved by ACID FLASH.

## 7z AES archives

The 7z integration uses `py7zr` for AES-protected 7z archives. ACID FLASH can create new 7z archives with password encryption and an encrypted header, which hides member names and sizes, and can inspect/extract existing password-protected 7z archives. New archives require a passphrase of at least 10 UTF-8 bytes.

Extraction first validates the archive member list, paths, duplicates, types, and declared expanded size. It then extracts to a temporary directory with symlink extraction disabled, checks the resulting tree and actual file count/size, and only then moves the tree to the chosen new destination. The source archive is not modified and existing output folders are not overwritten.

The current development environment could not fetch `py7zr`; the adapter is covered by mocked API tests only. Real-world encrypted 7z fixtures, password correctness, hidden-header archives and the bundled Windows build still need validation on Windows before treating 7z AES as production-verified.

## Encrypted iTunes / Apple Devices backups

The iOS Backup Inspector detects Apple MobileSync encrypted backups. With the correct backup password, it can use the optional external `pyiosbackup` library to unpack the backup into a separate output directory. The source backup is not intentionally modified, and no password guessing, brute forcing, keychain secret extraction or device-lock bypass is performed.

`pyiosbackup` is licensed under GPL-3.0. It is deliberately not included in the default application bundle. To enable the optional integration in a developer environment:

```powershell
python -m pip install pyiosbackup
```

Review its license and dependency chain before redistributing it with a packaged ACID FLASH build. A successful password check does not guarantee that every database or app artifact from every iOS version can be parsed by third-party tools.

## What the app cannot decrypt

ACID VAULT is not a universal decryption tool. It cannot unlock BitLocker, FileVault, VeraCrypt, Android File-Based Encryption, iOS Data Protection, Secure Enclave-protected material or app-private encrypted databases merely from copied ciphertext. Those systems require the correct credentials, device state and/or hardware-bound keys. A locked Android or iPhone may expose only ciphertext or no data at all. The app will not bypass device passcodes, activation locks, FRP, account checks or other access controls.

## Android device encryption diagnostics

The extended device report reads Android properties such as `ro.crypto.state`, `ro.crypto.type`, `ro.crypto.metadata.enabled`, `ro.crypto.volume.filenames_mode` and `vold.decrypt`. The interpretation is informational and depends on what the Android build exposes; OEM builds may omit or rename properties.

For file-based encryption (FBE), Android separates credential-encrypted (CE) storage from device-encrypted (DE) storage. CE data is normally available only after the user has unlocked the device after boot, while supported DE data can be available during Direct Boot. Modern Android devices may also use metadata encryption. These properties help explain why a raw image or copied `/data` tree can remain unreadable even when the filesystem itself was copied successfully.

ACID FLASH does not retrieve hardware-backed keys, remove a lock screen, brute-force a credential or decrypt CE data from an offline raw image. For owner-authorized recovery, unlock the device normally and create an ADB or official vendor backup while the necessary credentials are available. The report describes properties returned by the device; it is not a cryptographic proof of the implementation.
