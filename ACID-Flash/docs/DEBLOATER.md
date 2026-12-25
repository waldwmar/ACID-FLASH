# Android Debloater (rootless)

ACID FLASH Debloater manages preinstalled Android packages through an already-authorized ADB connection. It does not need root, bootloader unlock, recovery mode, or a resident phone application. It is user/profile-scoped: choose the Android user ID before viewing or changing package state.

## Workflow

1. Enable Developer options and USB debugging or Wireless debugging on the device. Pair/connect it through the existing **Bezdrátové ADB** workflow when using Wi-Fi. Approve the host key on the phone.
2. Open **Debloater**, select an ADB device and load Android users. ACID FLASH asks ActivityManager for the active foreground user and falls back to the older `am get-current-user` command if needed. Confirm the selected Android user/profile, then load packages. The default list contains system packages only.
3. Optionally select **Stáhnout / aktualizovat databázi**. This performs an explicit GET to the UAD-NG community `uad_lists.json` file and caches it under `%APPDATA%\ACIDFlash\cache\uad_lists.json`. ACID FLASH does not download the catalogue on startup.
4. Review the package description, removal level, source, dependencies and `neededBy` relationships. Search and filter by source, level and enabled state. `Unknown` means the package was not found in the community database, not that it is safe.
5. Export the selection or save a snapshot before changing packages. The snapshot records system-package enabled/disabled states for the selected serial and Android user ID; it does not back up APK files, private app data, settings or account data.
6. Select packages and choose **Odebrat pro tento profil**, **Vypnout vybrané**, or **Povolit vybrané**. Read the review prompt carefully. Expert, Unsafe and unknown packages additionally require the option to be enabled and the typed confirmation `RIZIKO`.
7. To restore a removed preinstalled package, use **Obnovit systémový balíček** or apply the saved snapshot. ACID FLASH uses `cmd package install-existing --user USER PACKAGE`; to enable a disabled package it uses `pm enable --user USER PACKAGE`.

## ADB operations

The principal operations are equivalent to the Android Package Manager commands below, with the selected serial explicitly passed to ADB:

```text
adb -s SERIAL shell pm list packages --user USER
adb -s SERIAL shell pm list packages -s --user USER
adb -s SERIAL shell pm list packages -d --user USER
adb -s SERIAL shell pm uninstall -k --user USER PACKAGE
adb -s SERIAL shell pm disable-user --user USER PACKAGE
adb -s SERIAL shell pm enable --user USER PACKAGE
adb -s SERIAL shell cmd package install-existing --user USER PACKAGE
```

`pm uninstall -k --user USER` removes the preinstalled package for that user and asks Android to keep its data/cache. It does not erase the system partition or permanently remove the system APK. `install-existing` can restore a preinstalled package still present in the firmware. Major OTA updates or a factory reset may restore OEM apps or reset the profile state.

## Safety behavior

- The module hard-protects Android core services, Google Play Services / Play Store, Settings, System UI, core telephony, common OEM launchers and common input methods.
- Packages listed by UAD-NG as `Unsafe`, `Expert` or `Unknown` are not eligible for normal bulk removal. Overriding this requires an explicit UI option and typed confirmation.
- A package with installed dependents (`neededBy`) is blocked unless the same explicit risky-operation override is used.
- Only preinstalled system packages are eligible for removal or disabling in this workspace. User-installed applications belong in APK Manager. The selected user ID is passed to every package listing and state-changing command; this is important on devices with work profiles or secondary users.
- A community `Recommended` label is not a guarantee for every Android version, OEM, region or carrier. Review the package description and dependencies. Remove only apps you understand and replace default launcher / keyboard / dialer / SMS functions before considering any vendor alternative.
- The application does not bypass Android Package Manager, device-owner policy, OEM protections, signature checks, FRP, MDM or other security controls. If Android refuses an operation, the refusal is displayed.
- This is not a complete device backup. Keep personal files backed up before package changes; a misconfigured system may still require an OS reset or firmware repair.

## Community database and network privacy

The UAD-NG database is fetched only after the user presses the update button and confirms the download. The GET request contains no device serial, model, installed-package list, phone data or account information. Its JSON response is validated and cached locally. When the request is skipped or fails, package operations remain available, but packages without metadata are classified as Unknown.

See `NOTICE-UAD-NG.md` for source attribution and licensing notes.
