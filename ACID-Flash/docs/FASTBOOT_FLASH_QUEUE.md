# Fastboot Flash Queue 0.42.0

## Purpose

Fastboot Flash Queue adds a reviewed, sequential image-write sequence to the existing Flash Engine. It is intended for service workflows where several individual `.img` / supported vendor image files must be written to one device in a known operator-selected order.

The queue does not discover a firmware package's intended partition map and does not infer an image-to-partition mapping from filenames. The operator adds each image, chooses its exact target partition and, when needed, explicitly chooses A/B slot `a` or `b`.

## Prepare a queue

1. Boot the device into bootloader Fastboot or FastbootD and connect it over USB.
2. In **Flash Engine**, select the device in the target selector.
3. Choose an image in section 1.
4. Select the target partition and any required A/B slot in section 2.
5. Click **Přidat tento obraz do fronty**. Repeat for every image, in the intended order.
6. Click **Zkontrolovat celou frontu** and review each image, expanded partition name, size and SHA-256.
7. Correct every blocking preflight issue before execution.

The queue allows at most 32 steps and rejects duplicate expanded partition targets. All steps must be compatible with the same current Fastboot mode. For example, bootloader partitions normally require bootloader Fastboot, while dynamic logical partitions normally require FastbootD. If a sequence needs both modes, run the bootloader-mode and FastbootD portions as separate reviewed queues after manually switching modes and rechecking the device.

## Preflight and execution

For each target, the UI queries the device through the existing read-only Fastboot preflight routine. The planner verifies:

- the selected Fastboot executable and serial;
- an explicitly reported unlocked bootloader;
- current mode (`is-userspace`), with no inferred mode;
- an existing, non-empty supported image file and its SHA-256;
- an explicitly selected slot for known A/B partitions;
- the reported size of the exact target partition;
- that the image fits the reported target partition;
- no duplicate partition targets in the queue.

After the queue is confirmed, images are written sequentially. Before **each** write, the existing `FlashExecutor` independently verifies that the same serial is still connected, the bootloader still reports unlocked, the current Fastboot/FastbootD mode has not changed, the partition still exists and is large enough, and the image still has its prepared size and SHA-256.

If a step fails or times out, the queue stops. Later steps are recorded as skipped and are not attempted. Earlier successful writes remain on the device; there is no automatic rollback because restoring a prior image requires a trusted, device-specific backup.

## What the queue never does automatically

- It does not switch between bootloader Fastboot and FastbootD.
- It does not set the active slot or flash the other slot unless the operator explicitly names that slot in a reviewed step.
- It does not issue `erase`, `format`, `flashall`, `-w`, factory reset or userdata wipe commands.
- It does not unlock or relock the bootloader.
- It does not flash FRP / activation-protection partitions.
- It does not claim that a successful Fastboot transfer proves firmware compatibility or a successful Android boot.

## Important A/B and dynamic-partition notes

A/B devices maintain independently bootable partition slots; selecting a slot is a device-state change with real boot implications. Dynamic logical partitions are handled by FastbootD on supported devices. The app deliberately refuses to guess the slot or switch the Fastboot mode on behalf of the operator. Check the exact manufacturer flashing guide and package instructions before building a queue.

## Test coverage and limits

The module has unit coverage for valid and invalid queues, duplicate partitions, A/B target expansion, Fastboot vs FastbootD checks, missing partition capacity, locked bootloaders, protected target rejection, confirmation requirements, sequential execution, stop-on-failure and skipped-step reporting.

Tests use mocked Fastboot responses. They do not prove compatibility for a particular model, image or OEM bootloader. Physical-device testing is still required before treating a firmware recipe as production-proven.
