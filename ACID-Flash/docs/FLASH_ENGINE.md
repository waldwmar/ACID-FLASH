# Flash Engine 0.5.0

## Purpose

Flash Engine plans and executes user-confirmed Fastboot image writes. The common
partition list is a set of suggestions, not the complete list of supported
partition names. Expert users may enter a device-specific partition name.

## Preflight

For the selected serial, ACID FLASH reads the product, current slot, unlocked
state, Fastboot/FastbootD mode and target partition capacity. The image must be
a non-empty regular file with one of the supported image extensions (`.img`,
`.bin`, `.mbn`, `.elf`, `.sin`, `.fls`, `.img_sparse`) and fit the reported
partition capacity. The SHA-256 digest is calculated while preparing the plan.

Known dynamic partitions such as `system`, `vendor`, `product`, `odm` and
`super` normally require FastbootD. Common bootloader partitions such as `boot`,
`init_boot`, `vendor_boot`, `dtbo` and `vbmeta` normally require bootloader
Fastboot. For a custom partition name, the current Fastboot/FastbootD mode and
the device-reported capacity are used; the bootloader remains authoritative.

Known A/B partitions require the operator to select slot `a` or `b`. A custom
partition can be entered as a full name or paired with an explicit slot.

## Execution

When the plan is ready, the UI enables **SPUSTIT FLASH**. The second confirmation
shows the serial, current mode, exact partition, image path, size and SHA-256.
Immediately before writing, the executor checks that the same serial is still
connected, `unlocked` remains true, Fastboot/FastbootD mode remains the same,
the target size still fits, and the image still has the same size and SHA-256.
Only then does it invoke the exact serial-scoped `fastboot -s SERIAL flash
PARTITION IMAGE` command. The operation runs in a background worker.

The result records Fastboot's output and the image digest. A successful Fastboot
exit code means the device reported a successful write; it does not prove that
the image is compatible or that Android will boot. The operator should verify
the device state before rebooting.

## Scope

FRP/activation-protection partition targets are not supported. The application
does not bypass a locked bootloader, OEM-unlock eligibility, local physical
confirmation, Verified Boot or activation/account protections. The bootloader
can reject a write even when the host-side checks pass. Wrong firmware, wrong
slot, incorrect partition selection or cable interruption can make a device
unbootable. Consult the device manufacturer's exact flashing instructions.

The standalone **Fastboot Diagnostika** screen remains read-only. Actual image
writes are performed only in Flash Engine after the second confirmation.


## Multi-image sequence

For several separate partition images, use **Fastboot Flash Queue** in the same workspace. It preflights the entire sequence, then reuses the single-image executor for per-step revalidation and stops at the first error. Read [Fastboot Flash Queue 0.42.0](FASTBOOT_FLASH_QUEUE.md) before using it.
