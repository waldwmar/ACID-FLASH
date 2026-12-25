# Magisk Module ZIP Inspector

The Magisk Module Inspector examines a local module ZIP before it is staged to a selected Android device.

## Inspection

- Requires a ZIP with a root-level `module.prop` and a valid module ID.
- Reads module name, version, versionCode, author, description and minimum Magisk version where present.
- Computes SHA-256 without extracting the archive.
- Rejects absolute paths, path traversal, archive symlinks, excessive entry counts and unusually large archives / property files.
- Scans common root-level Magisk shell scripts for heuristic signals such as network downloads, raw block-device writes, partition/boot changes, format/wipe commands, SELinux/property changes, mounts, network-rule changes and root command execution.

The scanner is not an antivirus and cannot prove that a module is safe. Scripts may be obfuscated, dynamically generated, stored under different names, or behave differently depending on device state. Review the source, publisher, release and requested behavior before installing any module.

## Stage to the device

After inspection, ACID FLASH can copy the ZIP to `/sdcard/Download/ACID-FLASH-Magisk/` using the selected serial. It only creates that download folder and pushes the file. It does not unzip, install, enable, execute or remove the module.

Finish manually on the phone: open Magisk → Modules → Install from storage, select the staged ZIP, review Magisk's installation output and reboot only when appropriate.

## Supplied Magisk script file

The user-supplied file named `Magisk_scripts_module_installer.sh at master · topjohnwu_Magisk` is a browser-saved HTML/Web Archive (`From: <Saved by Blink>`), not a standalone `.sh` script. ACID FLASH does not attempt to execute it. The module inspector instead works on actual module ZIPs selected by the operator.
