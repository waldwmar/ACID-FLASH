# Správa zařízení

ACID FLASH 0.27.0 provides advanced device-management controls. Every command is
scoped to an explicitly selected ADB serial. The app exposes a user-entered
Android shell and optional `su -c` mode after a per-command confirmation.

## Wireless ADB (Android 11+)

1. On the phone, enable Developer options → Wireless debugging.
2. Select **Pair device with pairing code** and note the IP address, pairing
   port and six-digit pairing code shown by Android.
3. Enter the host, pairing port and temporary code in ACID FLASH; select
   **Spárovat**.
4. Return to the Wireless debugging screen, note its separate IP address and
   connection port, enter that port and select **Připojit**.
5. The connection appears in the normal ADB device list. **Odpojit** removes
   the selected host:port connection from the local ADB server.

Pairing and connection ports are not necessarily the same. The pairing code is
not written to settings or logs and the UI clears it after attempting pairing.
ADB receives the code as a process argument for the duration of the `adb pair`
invocation, so a local administrator or process-inspection tool on the PC may
be able to observe it while the command is running. Use pairing only on a trusted
local network and disable Wireless debugging on the phone when finished.

## Processes and applications

- **Seznam procesů** reads `adb shell ps -A` for the selected authorized device.
- **Aktivní okno** reads the resumed activity from `dumpsys activity activities`.
- **Informace o aplikaci** reads selected package metadata from `dumpsys package`.
- **Využití RAM** reads `dumpsys meminfo PACKAGE`.

Process and package inspection is read-only. The separate **Ukončit aplikaci**
action accepts any valid package selected by the operator, including a system
package; the Android Activity Manager can still reject protected components.
Stopping core services may disrupt the launcher or system UI. Force-stop may
discard unsaved work inside the selected app. Android/OEM builds may expose
slightly different `ps` columns or hide some process information.

## Hardware snapshot

The health monitor collects battery and thermal service dumps, `/proc/meminfo`,
filesystem usage, IP routes, interface addresses and Wi-Fi diagnostics. A
missing command or OEM-restricted section is reported as unavailable; it is not
interpreted as a hardware failure. Network output can include private IP
addresses and Wi-Fi details, so review it before sharing.

## Restart controls

Restart actions require a selected authorized ADB device and a separate
confirmation. Supported targets are Android System, Recovery, Bootloader and
FastbootD (`adb reboot fastboot`). These commands restart the device but do not
flash partitions, wipe data or unlock the bootloader. The UI confirms only that
the command was sent; the device's actual boot result must be checked by
refreshing the device list.

## Screen recording

The Logcat & Bugreport page can create a screen recording from 5 to 120 seconds.
ACID FLASH uses Android `screenrecord`, pulls a uniquely named temporary MP4 to
the PC, validates its MP4 `ftyp` signature, and attempts to remove the temporary
file from shared storage. Existing local files are never overwritten. The
recording can capture notifications, private messages or other sensitive
screen contents; obtain the device owner's permission and review the video
before sharing it.


## Network diagnostics

The **Diagnostika sítě** tab reads interface addresses (`ip -f inet addr show`),
routes (`ip route show`), Wi-Fi and Connectivity service snapshots, plus the
Android `net.dns1` through `net.dns4` properties. It also runs three-packet
ICMP probes against `1.1.1.1` and a user-selected host. The host accepts a valid
IP address or DNS hostname only; spaces, shell metacharacters and command-like
input are rejected before ADB is invoked. Every command is scoped to the
selected authorized serial. A timeout or unavailable OEM command is recorded
for that check and does not discard the remainder of the report.

ICMP can be blocked even when web access works. Compare the IP probe with the
hostname probe and inspect DNS and route output; do not treat a failed ping as
proof that the phone has no internet access. Reports may contain private IP
addresses, SSIDs and network details.


## Storage and partition inspection

The **Úložiště a oddíly** tab collects `df -k`, `/proc/partitions`, mount
points, Android `sm list-disks` / `sm list-volumes all` output, and a listing of
`/dev/block/by-name` when the Android build allows it. The general ADB / Root /
Shell tab can run additional commands under the selected device identity or
through an already available `su` provider. Use the root file-manager toggle
for protected paths when `su` is available. If Android refuses an operation,
the exact device response is shown rather than silently hiding the path.


## Fastboot diagnostics

The standalone **Fastboot Diagnostika** workspace queries a selected connected
Fastboot device using a curated set of `fastboot getvar` names. It reads
product / variant / hardware revision, active slot and slot count, unlocked and
secure state, FastbootD mode, bootloader and baseband versions, download-size
limit, optional battery state, and a small set of partition-size hints. Each
query has a bounded timeout; unsupported variables are reported separately and
do not discard the rest of the report.

The standalone report remains read-only. The separate **Flash Engine** supports
actual, user-confirmed image writes after a fresh device, bootloader, mode,
partition-capacity and SHA-256 check. It accepts known partition suggestions and
expert-entered partition names. FRP/activation-protection partitions are not
supported targets. A successful write is not a boot or firmware-compatibility
certificate.


## Advanced ADB, root and shell

The **ADB / Root / Shell** tab reports the current ADB shell identity, probes an
already installed `su` provider, and checks whether `adb root` is accepted. It
also exposes `adb root`, `adb unroot`, `adb remount`, normal Android shell and
`su -c` commands. Each entered command is shown in a confirmation dialog before
execution. `adb root` is supported on userdebug / eng builds where adbd is
allowed to retain root; ordinary retail `user` builds usually remain `shell`.
An unavailable root provider is not installed or exploited by ACID FLASH.

`adb remount` is attempted as requested, but Android may require root adbd, a
debuggable build, disabled verity and OverlayFS support. The result is taken
from the device output; a successful command does not mean every partition is
writable. See the AOSP OverlayFS guidance for its supported development
workflow. [AOSP adb root notes](https://android.googlesource.com/platform/packages/modules/adb/+/refs/heads/main/docs/dev/root.md)

## Runtime permissions and AppOps

The **Oprávnění a aplikace** tab exposes `pm grant`, `pm revoke` and
`cmd appops set` for a selected package and Android user ID. Runtime permission
commands are not filtered to a curated permission list. Package Manager enforces
that the app requests a runtime permission and that its protection level permits
the operation. AppOps supports modes `allow`, `ignore`, `deny`, `default`,
`foreground` and `errored`; not every operation exists on every OS/OEM build.

Use **Šifrované profily oprávnění** in this tab to capture the runtime grant/revoke and package-scoped AppOps choices for one app/user into an encrypted `.acidvault` file. Importing a profile does not touch the device; restoration requires a separate preview and confirmation. Runtime permissions absent from the target app manifest are skipped. See [PERMISSION_PROFILES.md](PERMISSION_PROFILES.md) for the encrypted format and limits.

## Package administration

The same tab exposes force-stop, enable, disable, clear-data and uninstall for
the selected Android user, including preloaded packages. For a system package,
`pm uninstall --user` normally removes it only for that user; it does not delete
the read-only system image. Android may still refuse actions on essential or
policy-protected packages. Clear-data and package removal are destructive and
require a per-operation confirmation.


## Fastboot image writing

The **Flash Engine** supports `.img`, `.bin`, `.mbn`, `.elf`, `.sin` and `.fls`
images. Known common partitions are offered as suggestions; an expert can type
another syntactically valid partition name. Slot-aware partitions require an
explicit slot. The connected device's Fastboot/FastbootD mode and the reported
partition size are checked before a plan is prepared. Immediately before a
write, ACID FLASH checks the serial is still connected, the bootloader is still
unlocked, the mode and partition capacity have not changed, and the image SHA-256
still matches the plan. The exact target, image, size and digest are shown in a
second confirmation. Large writes run in a background worker so the UI remains
responsive. Do not disconnect the device while Fastboot is writing.

The Android bootloader controls whether writing is possible. A locked device
will reject ordinary partition writes. Standard `fastboot flashing unlock`
requires the device's OEM-unlock eligibility and local physical confirmation;
Android's reference behaviour performs a factory reset. ACID FLASH does not
bypass that confirmation or FRP/activation locks. See the [AOSP bootloader
unlocking documentation](https://source.android.com/docs/core/architecture/bootloader/locking_unlocking).


## Android users and work profiles

The permission / AppOps / package administration panel can query `pm list users` and fall back to `cmd user list`. It presents the detected Android user IDs and names. The user field remains editable for OEM builds that omit profiles from the listing. Permission, AppOps and package actions pass the selected numeric Android user ID to Package Manager.


## Fastboot write and bootloader administration

The Fastboot service exposes standard and legacy OEM bootloader unlock/lock, A/B active-slot selection, System / Bootloader / Recovery / FastbootD reboot targets, temporary boot of an image, and expert-entered partition erase/format. Flash Engine writes image files after showing the exact device, partition, image digest and size. Destructive operations require a separate confirmation; the selected device and current Fastboot mode are checked again before the command. The device's own bootloader policy and on-device confirmation remain authoritative. FRP / activation-protection partitions are not service targets.

## USB driver administration on Windows

The USB Driver Manager uses native `pnputil` for driver-store enumeration, export, add/install and removal by published `oemNN.inf` name. It can rescan devices and enable, disable or restart the selected USB PnP instance. Install/remove and device actions require administrator rights where Windows does; Windows still verifies driver signatures and Code Integrity.

## Android users, profiles and user restrictions

The **Oprávnění a aplikace** tab can list users / work profiles, create standard, guest, restricted, ephemeral and managed profiles, switch users, start or stop a user, rename a profile, mark a guest for deletion, and remove a user. Removing a user permanently deletes its local data. The user-capacity report reads the current user, maximum user count and maximum simultaneously running users when the build exposes those values.

Per-user restrictions can be read with `pm get-user-restriction --user USER_ID --all` and set or cleared with `pm set-user-restriction --user USER_ID KEY true|false`. The key is entered by the operator rather than limited to a hard-coded list. Android may refuse changes controlled by a Device Owner, Profile Owner, OEM administrator or a system build with stricter shell permissions; ACID FLASH displays the actual response instead of claiming the restriction was removed.

## Package installation for a selected user

APK Manager can install for the default all-user scope or one numeric Android user ID. For one user, the APK is copied to a unique temporary path under `/data/local/tmp`, installed with Package Manager's `--user` option and removed in a cleanup step. Optional flags request replace (`-r`), test APK (`-t`), runtime grants (`-g`) and debuggable version downgrade (`-d`). Signature, debuggable-package and runtime-permission checks remain enforced by Android.

