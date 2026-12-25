# OEM Unlock Support Matrix

Unknown model/region combinations remain UNKNOWN. The existing BootloaderWizard is retained as the execution engine. Standard Android unlock is sent only after serial-scoped preflight and `get_unlock_ability` checks, and still requires on-device physical confirmation. AOSP states that the device must factory-reset after unlock confirmation. No universal unlock claim is made.

AOSP: https://source.android.com/docs/core/architecture/bootloader/locking_unlocking
