# Encrypted Permission Profiles

ACID FLASH can save the runtime-permission state and package-scoped AppOps state for one installed Android application and one Android user. The profile is stored as an `.acidvault` file using the existing ACID VAULT format (scrypt key derivation and AES-256-GCM authenticated encryption). Passwords are not persisted.

## Create a profile

1. Connect the phone with an authorized ADB session.
2. Open **Správa zařízení → Oprávnění a aplikace**.
3. Select the device, Android user ID and exact package ID.
4. Choose **Exportovat šifrovaný profil** and select a new `.acidvault` filename.
5. Enter and confirm a passphrase of at least 10 UTF-8 bytes.

The manager verifies that the package is installed for the chosen Android user, reads `dumpsys package` and extracts the user-specific `runtime permissions` section. It also reads AppOps through `cmd appops get --user USER PACKAGE`, with a legacy `appops get` fallback. If the device does not expose a user-specific runtime-permission section, the export fails closed rather than accidentally recording another user's state. If AppOps is unavailable, the profile records a warning and includes the runtime permissions that were successfully captured.

## Preview and restore

1. Select the destination device and Android user ID.
2. Choose **Načíst ACID VAULT profil**, select the `.acidvault` file and enter its passphrase. Loading a profile does not change the phone.
3. Review the package, source device, Android release, user, permission counts and AppOps count.
4. Choose **Náhled a obnovit profil** and confirm the target.

Restore first confirms that the package is installed for the target user and reads the target package manifest through `dumpsys package`. Only runtime permissions still declared by the target app are sent to Package Manager using `pm grant` or `pm revoke --user USER PACKAGE PERMISSION`. Permissions absent from the target app's manifest are skipped and reported. AppOps are applied with the target user explicitly selected. Each action reports applied, failed or skipped; Android and OEM policy remain authoritative and may reject an operation.

## Scope and limitations

- One package and one Android user per profile. Use separate files for separate packages or users.
- The profile contains permission/AppOps state and minimal source metadata only. It does not contain app data, accounts, credentials, private storage, notification content or device identity secrets.
- Runtime grants may depend on Android version, target SDK, permission groups, one-time permissions, role state, foreground status, installer policy and OEM restrictions. Exact behavior is not guaranteed across Android versions or devices.
- AppOps are not a complete backup of every Special App Access setting. Not all AppOps names or modes are accepted on every Android build. Rejected operations are reported.
- Signature, privileged, role-protected, policy-controlled and system-only permissions are not elevated by ACID FLASH. The Android Package Manager decides whether each action is allowed.
- A profile is a convenience for restoring compatible user choices, not a way to clone a device or bypass permission/security boundaries.

## Underlying Android commands

```text
adb -s SERIAL shell pm list packages --user USER
adb -s SERIAL shell dumpsys package PACKAGE
adb -s SERIAL shell cmd appops get --user USER PACKAGE
adb -s SERIAL shell pm grant --user USER PACKAGE PERMISSION
adb -s SERIAL shell pm revoke --user USER PACKAGE PERMISSION
adb -s SERIAL shell cmd appops set --user USER PACKAGE OP MODE
```

The Android Package Manager supports user-scoped runtime permission grant/revoke, and Android AppOps exposes package-scoped operation modes. Exact supported permissions, operations and modes vary by OS release and vendor.
