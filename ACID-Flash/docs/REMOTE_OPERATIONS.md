# Remote Operations

## Supported paths

### Personal Android devices: Google Find Hub

The **Open Find Hub** action opens `https://android.com/find`. The device owner must sign in to the Google Account associated with the device. Google's remote locate/lock/erase features require the phone to be powered, online, signed in, Find Hub enabled and visible on Google Play.

A Find Hub erase deletes device data; it does **not** make a device usable without the account that was previously synced to it. After erase, Android may ask for that Google Account again. ACID FLASH does not intercept or bypass that verification.

### Remove a Google account before a normal reset

On a USB-connected, ADB-authorized and unlocked phone, **Open account settings** starts Android's account synchronization settings activity. The device owner must manually select the Google Account and confirm **Remove account** on the phone. ACID FLASH does not silently call AccountManager to remove an account and does not remove an account from a locked personal device.

For a device already on the Google verification screen, use Google's account recovery process. If the owner cannot recover the account, contact the manufacturer or an authorized service center with proof of purchase. On Samsung devices, Samsung explicitly points locked-out owners to an authorized service center with proof of purchase.

### Android Enterprise / Android Management API

The Enterprise panel uses Google's official Android Management API and requires:

1. An active Google Cloud project with Android Management API enabled.
2. A configured Android Enterprise enterprise.
3. A Google service-account JSON key with the required Android Management API scope and enterprise permissions.
4. The target device already enrolled through Android Device Policy.

ACID FLASH stores only the service-account JSON file path in its settings. The private key remains in the selected file on the PC. Protect that file with Windows account permissions and never share it.

Supported commands:

- `LOCK` — lock the managed device / managed profile.
- `RESET_PASSWORD` — reset the credential of a fully managed device; the password is requested at operation time and is not saved by ACID FLASH.
- `REBOOT` — reboot a fully managed device.
- `WIPE` — factory reset a company-owned device, or remove the work profile from a personally-owned device with a work profile. The device must acknowledge the command before the operation is complete.
- `RELINQUISH_OWNERSHIP` — remove the work profile and management policies from a company-owned device while preserving personal data.

For a Google API `WIPE` on a company-owned device, the `PRESERVE_RESET_PROTECTION_DATA` flag controls whether FRP reset data is retained. The UI defaults to **preserve FRP protection**. Turning that option off sends the documented WIPE request without the preserve flag; this is only enabled when Google reports the device as company-owned and enrolled in the configured enterprise. This is an administrative deprovisioning function, not a bypass for arbitrary consumer devices.

A `WIPE` on a personally-owned device with a work profile removes the managed work profile only. It does not erase the user's personal account, personal data or Google FRP binding.

## Explicit non-features

- No generic FRP bypass or exploit.
- No silent removal of Google accounts from locked or unmanaged phones.
- No remote screen-lock bypass for unmanaged consumer devices.
- No removal of Samsung Knox Guard, MDM, finance locks, Apple Activation Lock or other ownership controls without the corresponding owner's / administrator's authorized release.
- No claims that a successful API submission means a device has completed the wipe. The device must be online and acknowledge the command.

## Provider-operated servicing tools

Some commercial service tools advertise model-specific server operations and credit-based FRP / service functions. Those operations are proprietary and may depend on exact model, region, security patch, hardware state and the provider's server account. ACID FLASH will only add a provider connector where the vendor offers a documented, licensed integration interface. It will not reproduce undocumented bypass sequences or pretend that a generic local ADB/Fastboot command can remove an ownership lock.

## Commercial service-tool context

Commercial tools such as Octoplus publish model-specific server operations. For example, the vendor's 3.1.3 release notes (10 December 2026) list FRP-related server operations for selected TCL, ZTE and other models and state that some operations require a valid server account or credits: https://octopusbox.com/eng/news/details/1107

These are provider-controlled operations, not a generic Android protocol. The public release note does not document a reusable API/SDK for a third-party desktop front end. ACID FLASH therefore does not imitate those server calls or claim model coverage it cannot verify. A future adapter must use a vendor-documented licensed API and must keep the provider's ownership, account and authorization checks intact.
