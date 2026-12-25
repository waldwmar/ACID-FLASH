# Android Logcat & Bugreport

The **Logcat & Bugreport** workspace provides read-only Android diagnostics over an authorized ADB connection.

## Logcat snapshot

- Reads a bounded snapshot with `adb -s SERIAL logcat -d -t N -v threadtime`.
- Supports 1–10,000 lines and Android log priorities Verbose, Debug, Info, Warning, Error and Fatal.
- Applies optional local tag and text filters.
- Does not clear log buffers or keep a persistent streaming connection.

## Package permissions

The package inspector validates the package identifier and reads `adb shell dumpsys package PACKAGE`. It displays permission-related sections when the device exposes them. It does not grant, revoke or modify permissions.

## AppOps inspection

The AppOps action reads `adb shell cmd appops get PACKAGE` for a validated
package identifier. It shows operation modes exposed by the Android build,
including entries such as camera, microphone, location or background activity
when available. This diagnostic action remains read-only. Runtime permission grant/revoke and
AppOps mode changes are available separately in **Správa zařízení → Oprávnění a
aplikace**, where every operation requires confirmation. Package Manager / AppOps
can still reject changes that exceed the calling identity or the permission's
protection level. Some Android/OEM versions do not expose every AppOps operation.

## Screenshot capture

Captures the current display using `adb exec-out screencap -p` and validates the PNG signature before writing the file. The destination must be a new `.png` file in an existing directory. The operation does not change the device.

## Bugreport ZIP

Bugreport collection uses `adb -s SERIAL bugreport DESTINATION.zip`. The destination must be a new ZIP path in an existing local directory. Existing files are never overwritten. The operation runs in a background worker and may take several minutes.

## Privacy

Android logs and bugreports can contain account names, notification text, device identifiers, app activity and other personal information. Review the report before sharing it. ACID FLASH does not upload reports automatically.

## Scope

These features are diagnostic collection. Administrative package/permission changes and shell operations are described in `DEVICE_MANAGEMENT.md`. No lock bypass or account-protection circumvention is provided.


## Device boot and security status

The security report reads selected `getprop` values for Verified Boot,
bootloader lock, vbmeta device state, verity mode, OEM unlock support and the
Android security patch. It then reads `dumpsys device_policy` and retains lines
that identify Device Owner, Profile Owner, active admin components and lock-task
status. Android manufacturers and OS versions expose different property names
and output formats, so missing values are shown as unknown rather than guessed.

This report does not unlock the bootloader, change OEM unlock settings, remove
device administrators, disable management, bypass FRP or alter Android policy.
A `green` Verified Boot property is a reported state, not a complete forensic
attestation or proof that every part of the device is trustworthy.
