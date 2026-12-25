# Xiaomi / Android external tools and services catalogue

This catalogue separates Xiaomi's official route from community projects, third-party mirrors and commercial services. A public GitHub repository is not a security audit. An open-source licence does not certify every release binary, dependency, account-handling method or remote service.

## Official Xiaomi sources

### Xiaomi Community

- Czech information page supplied for review: <https://new.c.mi.com/cz/post/10115>
- Global community: <https://new.c.mi.com/global/>
- HyperOS bootloader-unlock rules announcement: <https://new.c.mi.com/global/post/1980495>

Xiaomi's 24 April 2026 announcement says HyperOS unlock permission is requested in Xiaomi Community and is granted only to selected eligible users after Xiaomi's review. Xiaomi's support FAQ describes region and account eligibility, device/account binding, limited unlock quotas and a waiting period that can vary. The current Xiaomi Community/Mi Unlock response is authoritative; ACID FLASH does not hard-code or shorten a waiting period.

### Mi Unlock for Windows

- Official page: <https://en.miui.com/unlock/download_en.html>

The official page describes signing in with the same Mi Account bound to the phone, entering Fastboot mode and connecting over USB. ACID FLASH only opens a locally selected executable after basic filename/path validation. It does not enter credentials, read the client's session or communicate with Xiaomi on the user's behalf.

## Public community projects

### MiForge MiUnlockTool

- Repository: <https://github.com/MiForge/MiUnlockTool>
- Unlock guide: <https://github.com/MiForge/MiUnlockTool/blob/main/unlock_guide.md>
- `encryptData` explanation: <https://github.com/MiForge/MiUnlockTool/blob/main/encryptData.md>
- Package metadata: <https://github.com/MiForge/MiUnlockTool/blob/main/MiUnlockTool/pyproject.toml>

The repository describes a Python CLI that retrieves Xiaomi's `encryptData(deviceToken)` response. Its documentation says the CLI obtains a device token through Fastboot, sends it to Xiaomi's backend and receives a server-signed response only when the account meets Xiaomi's requirements, including the mandatory wait period. The phone verifies that signature. The project metadata currently identifies version 1.7.6 and Apache-2.0. Its README advertises saving login sessions and SMS/email verification methods, so account-session handling is a real trust consideration. ACID FLASH does not extract tokens, store the Mi Account password, capture the CLI session or manufacture Xiaomi signatures. The existing optional launcher runs a separately installed CLI in its own process only after confirmation.

### MiForge MiTool

- Repository: <https://github.com/MiForge/MiTool>

The public project describes a Python CLI for Windows, macOS, Linux and Termux. Its README documents a `pymitool` package and commands covering Xiaomi bootloader and Fastboot ROM workflows. These operations can erase data or brick an incompatible device. ACID FLASH lists the source but does not install or invoke it automatically.

### MiForge MiTools (Android app)

- Repository: <https://github.com/MiForge/MiTools>

The repository describes an Android app for Xiaomi bootloader, Fastboot ROM and Mi Assistant workflows over USB/OTG. ACID FLASH does not repack or redistribute its APK. Review the current licence, release provenance, APK signer and requested permissions before separately installing it.

### nohajc/termux-adb

- Repository: <https://github.com/nohajc/termux-adb>
- Installer script: <https://github.com/nohajc/termux-adb/blob/master/install.sh>

The MIT-licensed project supplies ADB/Fastboot-style tools for Android-to-Android USB/OTG work from Termux. The reviewed `install.sh` updates Termux packages, installs core utilities, adds a third-party APT source, downloads its GPG key and installs `termux-adb`. ACID FLASH does not pipe this script into a shell, add the repository, import the key or install the package automatically. The source is displayed as an external reference only.

## Third-party guides and commercial services

### MIUIROM guide / mirror

- <https://miuirom.org/updates/mi-flash-unlock>

This is not a Xiaomi domain. ACID FLASH may open the information page, but it does not download or bundle Mi Unlock executables, modified clients or drivers from mirrors. Use the official Xiaomi download page for the official client.

### MiBootloaderUnlock service

- <https://mibootloaderunlock.com/>

The website advertises paid remote Xiaomi bootloader/root services and claims an instant-unlock time of 15–25 minutes. These claims are not independently verified by ACID FLASH. Xiaomi's own support FAQ says Xiaomi Community is the official route for HyperOS permission and warns users against other unlock services. The provider is included only as a clearly labelled, unverified commercial entry; ACID FLASH does not submit its forms, call an API, send device identifiers or automate any service.

Never send an unverified provider a Xiaomi password, one-time code, session cookie, device token, remote-control session or account recovery information. If a third party offers to bypass Xiaomi eligibility, account binding or a waiting period, ACID FLASH does not automate that offer.

### Matvel007/MiUnlockAppproved

- Supplied URL: <https://github.com/Matvel007/MiUnlockAppproved>

The supplied repository URL returned HTTP 404 in the review. The project may be mistyped, deleted or private. No source code or binary was available to review, so it is recorded as unavailable and is not integrated.

## Safety boundaries

- Official Xiaomi account approval, account/device binding and server-side waiting periods are not bypassed.
- No Mi Account removal, FRP bypass, Find Device / Activation Lock bypass, token replay, Xiaomi server emulation or permission spoofing is included.
- No private repository, non-public API or private component of a third-party app is accessed.
- External binaries are never downloaded or launched automatically from this catalogue.
- A repository's stars, licence badge or public visibility do not prove that a particular release asset is safe.
