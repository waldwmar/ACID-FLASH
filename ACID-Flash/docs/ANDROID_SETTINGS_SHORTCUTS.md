# Android Settings Shortcuts

The Hidden Settings workspace opens allowlisted, documented Android Settings intent actions through a serial-scoped ADB command. It uses standard `android.settings.*` actions rather than guessing private activity class names from third-party apps.

Supported categories include Developer options, installed apps, app details, Usage Access, overlay permission, notification-listener access, Accessibility, battery-optimization exceptions, storage, security, location, Wi-Fi, Bluetooth, network, VPN, display, sound, date/time, language/input, default apps and system settings.

For **App details** and **App permissions**, the operator must enter a valid package ID such as `com.example.app`. The shortcut opens the app's Android settings page; the Package Manager / OEM decides which controls are available.

Some pages are hidden, renamed, restricted or missing on specific Android versions and OEM builds. In that case Android may return `Activity not found` or open a general settings page. ACID FLASH reports the result; it does not call private components from third-party Settings apps or change permissions silently.
