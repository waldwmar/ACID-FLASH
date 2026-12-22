# Android Package Inspector

The Package Inspector is a read-only workspace within **Správa zařízení →
Procesy a aplikace**. **Inventář všech balíčků** uses `pm list packages -f -U`
to collect package identifiers, APK paths and UIDs. It additionally compares
`pm list packages -3` and `pm list packages -s` to classify user and system
packages when supported by the Android build. It falls back to `-f` and then
to the plain package listing when UID output is unsupported.

**Detailní inventář balíčku** checks that the package is installed, then reads
`dumpsys package` and `pm path`. It extracts version metadata, Min / Target SDK,
installer name, UID, data directory, APK split paths, install/enabled state,
requested permissions and permissions explicitly marked granted in the dump.

Package Manager output varies across Android versions and OEM builds.
`Nezjištěno` means the value was not exposed or not recognized, not that the
package lacks that property. The inventory can be exported to CSV. No package
is installed, uninstalled, disabled, enabled, launched or modified by this
inspector.
