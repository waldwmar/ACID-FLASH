# ADB File Manager

ADB File Manager can browse any absolute Android filesystem path that is visible
with the current device identity. It is not limited to `/sdcard` or
`/storage/emulated/0`.

## Access modes

- **ADB shell** uses the standard `shell` identity.
- **Root / su** invokes the same file operations through an already available
  `su -c` provider. ACID FLASH does not install a root exploit or silently alter
  the boot image. If root is available, protected paths such as `/data`,
  `/system`, `/vendor`, `/metadata` and `/dev/block` can be browsed or modified
  subject to the device's SELinux and mount policy.

## Supported operations

- browse directories and show permissions, size and timestamps;
- pull a file or directory to the PC, including a root-mode TAR stream;
- push PC files to arbitrary writable Android paths, using a temporary staging
  file when root mode is selected;
- create directories;
- rename or move entries;
- delete files and directories, including recursive deletion when explicitly
  selected;
- optionally overwrite an existing destination.

## Operator controls

- Each operation is scoped to the selected ADB serial.
- The current path is normalized as an absolute POSIX path and every child path
  is derived from the selected directory entry.
- Shell arguments are quoted. Root-mode TAR extraction rejects path traversal,
  links and special filesystem objects.
- Existing destinations are protected by default. The operator can enable
  overwrite in the UI for push and rename/move operations.
- Destructive operations display the target path and require confirmation.
- The filesystem root `/` itself cannot be deleted.

## Platform behaviour

ACID FLASH does not impose a shared-storage-only path filter. Android still
controls what the selected identity can read or write. On a production `user`
build the normal shell identity usually cannot read protected app-private or
system paths; root mode works only if a root provider is already available.
Read-only mounts, SELinux, file-based encryption, user/profile boundaries and
OEM policy remain effective. An operation that the device rejects is reported
with the device's response; a visible path does not imply write permission.

Pulling large directory trees can consume substantial disk space. Choose a PC
destination with enough free space and avoid modifying mounted system files
unless the exact device firmware procedure requires it.
