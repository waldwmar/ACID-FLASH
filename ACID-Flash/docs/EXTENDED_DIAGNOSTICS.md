# Extended Android Diagnostics

The extended diagnostic report reads a curated set of Android properties and status outputs:

- manufacturer, model, product and device codename;
- Android release, SDK, build fingerprint and security patch;
- primary CPU ABI and bootloader value;
- Verified Boot and encryption state when exposed by the build;
- battery status (`dumpsys battery`);
- storage usage (`df`);
- display size and density (`wm size`, `wm density`);
- SELinux runtime mode (`getenforce`).

All commands are read-only. Availability and output formatting vary by Android release and OEM. Missing properties are reported as unavailable; the report does not infer a value.
