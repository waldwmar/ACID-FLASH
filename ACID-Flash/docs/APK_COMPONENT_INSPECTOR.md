# APK Manifest & Component Inspector

The **APK Komponenty** workspace performs a read-only static review of the public Android manifest for a user-selected APK or text `AndroidManifest.xml`.

## APK input

For an APK, ACID FLASH invokes Android SDK `apkanalyzer manifest print <apk>` with a fixed argument list and a bounded timeout. Install Android SDK Command-line Tools in **Android SDK & Emulátor** or provide a standalone text manifest. The APK is not installed, launched, extracted as an application, decompiled to DEX or modified.

## Reported fields

- Package ID, version name/code, Min SDK and Target SDK.
- Declared `uses-permission` values and app-defined permission declarations.
- Public manifest declarations for Activity, Activity Alias, Service, Broadcast Receiver and Content Provider.
- `android:exported`, component-level permission, process and provider authorities.
- Intent-filter actions, categories, URI schemes and hosts.
- Warnings when an exported component has no component-level permission, when a component with an intent-filter omits `android:exported`, and when selected sensitive permissions are declared.

## How to interpret it

An exported component is a public entry point, not automatically a vulnerability. Check whether it intentionally accepts external calls, validates caller identity and input, and protects sensitive actions with appropriate permissions. A provider should be reviewed for read/write permissions and URI grants. A sensitive permission is a prompt for review, not evidence of malicious behavior.

## Scope and limitations

- This tool only reviews declarations visible in the manifest.
- It does not access private app APIs, private source repositories, runtime process memory, local databases, account tokens or server-side code.
- It does not inspect DEX method bodies, native libraries or dynamic code loaded after startup.
- It does not invoke activities, services, receivers, providers, deep links or exported intent actions.
- It cannot prove that a third-party app is safe or malicious.
- Manifest output can vary with Android build tools and packaging format.
