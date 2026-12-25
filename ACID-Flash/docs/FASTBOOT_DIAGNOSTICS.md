# Fastboot diagnostics

ACID FLASH queries a selected bootloader serial using a standard read-only
`fastboot getvar` summary. The report includes product and variant metadata,
hardware revision, active slot, slot count, bootloader unlock/secure flags,
FastbootD detection, bootloader/baseband versions, maximum download size,
optional battery state and selected partition-size hints.

The operator can also run a custom read-only `getvar` query, including
`getvar all` and OEM/vendor-specific variable names. The custom input is
validated as one Fastboot argument and is never passed through a shell. This
allows vendor variables without hard-coding every manufacturer's vocabulary.
The query remains read-only: it does not execute arbitrary shell commands or
change partitions, slots or bootloader state.

Fastboot implementations vary by OEM. Unknown or unsupported values are
reported as unavailable; timeouts are recorded per query. A missing variable
does not mean the feature or partition is absent.

The diagnostic module does not run arbitrary commands and does not call
`flash`, `erase`, `format`, `flashing unlock`, `flashing lock`, `set_active` or
any write command. It is not a firmware compatibility verdict.

## Fastboot maintenance controls

The Flash Engine has separate write controls in addition to this diagnostic
report:

- `fastboot boot <image>` starts a compatible `.img` / `.bin` image temporarily
  without writing it to a partition.
- `fastboot erase <partition>` erases the selected partition.
- `fastboot format:<filesystem> <partition>` formats the selected partition.

These operations require the exact selected Fastboot serial and explicit
confirmation in the UI. The Android bootloader may require an unlocked state,
FastbootD mode, or a supported filesystem/partition layout. FRP-protection
partition names are excluded from generic erase/format. An operation that
fails is reported from Fastboot; ACID FLASH does not claim that a successful
command proves the device will boot.
