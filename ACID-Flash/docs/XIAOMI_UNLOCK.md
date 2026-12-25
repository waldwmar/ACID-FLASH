# Xiaomi / Redmi / POCO Bootloader Unlock Assistant

ACID FLASH provides a read-only device preflight, current-route guidance, error explanation, and launch shortcuts for tools installed by the operator. It does not unlock Xiaomi bootloaders by itself and does not manufacture, retrieve, persist, replay, or edit Xiaomi authorization tokens.

## Official routes

### HyperOS devices

Xiaomi's 24 April 2026 HyperOS Bootloader Unlock Rules Update says that unlocking permission is limited to selected users and that the request is submitted in Xiaomi Community (version 5.3.31 or newer): open the profile / Me page, choose **Unlock bootloader**, and apply. Approval remains subject to Xiaomi's review and the phone/account eligibility rules.

Xiaomi's Czech support FAQ also describes eligibility limits for accounts and devices outside Mainland China, time-limited permissions, account/device binding, and a waiting period that can differ by user. The exact timer and eligibility displayed by Xiaomi Community / Mi Unlock at the time of the request take precedence. ACID FLASH intentionally does not hard-code a wait value or account quota because Xiaomi policy can change.

### MIUI / legacy method

For devices that have not moved to HyperOS, Xiaomi's official Mi Unlock page describes the PC route: download Mi Unlock from Xiaomi, sign in with the same Mi Account bound to the phone, place the phone into Fastboot mode and connect it by USB. Follow the timer and prompts shown by the official tool. Pairing is found in Developer options → Mi Unlock status on supported software builds.

Official links:

- [Xiaomi Community (global)](https://new.c.mi.com/global/)
- [Xiaomi HyperOS Bootloader Unlock Rules Update, 24 April 2026](https://new.c.mi.com/global/post/1980495)
- [Xiaomi Mi Unlock download](https://en.miui.com/unlock/download_en.html)
- [Xiaomi Czech bootloader FAQ](https://www.mi.com/cz/support/faq/details/KA-774334/)
- [Xiaomi Czech Community information shared by the user](https://new.c.mi.com/cz/post/10115)

## What ACID FLASH does

- Reads a small allowlist of Android properties from the selected ADB serial to identify Xiaomi / Redmi / POCO, model, codename, MIUI vs. HyperOS, build and reported bootloader state.
- In Fastboot mode, confirms the exact selected serial and reads only `product`, `unlocked`, and `secure` variables. Fastboot information alone cannot reliably establish the Xiaomi account, ROM region or eligibility.
- Opens the operator-selected official Mi Unlock executable after validating its expected filename. It does not fill login fields or read the tool's window/session.
- Optionally starts a locally installed MiForge CLI in its own process after a separate confirmation. The operator installs and updates that tool separately.
- Explains common returned error codes and points back to the official Xiaomi path.

## MiForge: optional, not an authorization bypass

[MiForge/MiUnlockTool](https://github.com/MiForge/MiUnlockTool) is a community Python CLI. Its own documentation explains that the unlock response is signed by Xiaomi's server after the account meets the server-side requirements, including the mandatory waiting period. The local tool does not have Xiaomi's private signing key and cannot grant an account eligibility. A rejection from Xiaomi remains a rejection.

Install and run MiForge only from its own published instructions and review its releases/source before use. ACID FLASH does not run remote shell installers, capture the Xiaomi password, or import MiForge session files. A separate CLI window is opened only after the user confirms.

## Safety and rejected approaches

- Unlocking normally erases user data and reduces device security. Back up first and use only a device you own or are authorized to service.
- Xiaomi's current FAQ identifies Xiaomi Community as the official way to apply for HyperOS unlock permission and warns against other unlock services. Paid remote services such as `mibootloaderunlock.com` are not integrated or endorsed; do not send passwords, account sessions, device tokens or remote access to an unverified provider.
- `miuirom.org` is a third-party information/mirror site. ACID FLASH links to Xiaomi's official download page instead of fetching unlock binaries from mirrors.
- The supplied `MiUnlockAppproved` repository URL did not resolve as a public GitHub repository during review, so it is not integrated.
- The supplied Termux ADB `install.sh` adds a third-party APT repository, downloads a repository key, upgrades Termux packages and installs `termux-adb`. ACID FLASH does not execute this script. Review its source and trust the repository before installing anything on a phone.
- No EDL, account-removal, FRP bypass, token replay, waiting-period bypass or Xiaomi server emulation is implemented.

## Generic Fastboot unlock guard

Xiaomi / Redmi / POCO, Samsung, Huawei / Honor and unknown manufacturers are blocked from the generic `fastboot flashing unlock` / `fastboot oem unlock` path. The app requires an Android manufacturer preflight for a supported generic OEM family (Google, Motorola, OnePlus, Nothing, Sony or ASUS). This avoids sending a generic command to a Xiaomi phone just because it is currently in Fastboot mode.
