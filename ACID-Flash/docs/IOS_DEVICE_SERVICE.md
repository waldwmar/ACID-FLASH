# iPhone / iPad Service Tools

This workspace uses external libimobiledevice / libirecovery command-line tools. Set their directory in **Nastavení → iOS Tools** or make the executables available on PATH. The tool directory is retained between launches.

## Pairing and trust

- `idevicepair pair`, `validate` and `unpair` manage the local host pairing record.
- The iPhone/iPad may show a Trust This Computer prompt or a passcode prompt. Complete it on the device. ACID FLASH cannot create a trusted pairing without the device's approval.

## Applications

- List user, system or all apps with `ideviceinstaller`.
- Install a signed `.ipa` and uninstall a selected Bundle ID.
- iOS validates signatures, provisioning, compatibility and device policy. An IPA rejected by iOS is not force-installed by ACID FLASH.

## Device actions

- Restart, sleep or shutdown using `idevicediagnostics`.
- Enter standard Recovery using `ideviceenterrecovery`.
- Capture a TIFF screenshot using `idevicescreenshot`. A Developer Disk Image may be required for screenshot services on a given iOS build.

## Developer services

- Query, reveal, enable, arm and confirm Developer Mode with `idevicedevmodectl`.
- List, mount, unmount and query the state of a Developer Disk Image with `ideviceimagemounter`.
- For modern iOS versions the mount input may need to be a directory containing the matching DeveloperDiskImage and BuildManifest, not just a single DMG file.
- Device-side Developer Mode confirmation, passcode and restart requirements remain controlled by iOS.

## Diagnostics and logs

- List processes through `idevicesyslog pidlist`.
- Export crash reports, choose whether to keep the reports on the device, extract `.crash` files and optionally filter by a name.
- Capture syslog to a local file for a selected bounded interval (5–600 seconds).

## Tool set

The module looks for `idevicepair`, `ideviceinstaller`, `idevicediagnostics`, `ideviceenterrecovery`, `idevicescreenshot`, `ideviceimagemounter`, `idevicedevmodectl`, `idevicecrashreport` and `idevicesyslog`. Missing optional executables are reported individually; they do not disable Android modules.

The commands are passed as argument arrays, not through a local shell. Every operation targets the explicitly selected UDID. Device trust, passcode, activation, signing and MDM checks are not bypassed.
