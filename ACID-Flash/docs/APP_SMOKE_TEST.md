# Android app launch smoke test

The smoke test is an on-device launch probe for an already-installed package. It confirms the target is authorized in ADB, checks `pm path`, starts one launcher event through `monkey`, waits 5–60 seconds and reads the new portion of the logcat buffer to detect common crash and ANR markers.

It does not run a test script inside the app, clear the device log buffer, clear app data, change permissions, or uninstall the package.

## Interpreting results

- `PASS` means no recognized crash / ANR marker was found in the observed logcat delta during the short interval.
- `CRASH` means a Java fatal exception, native fatal signal or corresponding ActivityManager crash marker was found.
- `ANR` means an Application Not Responding marker was found.

A PASS does not prove that the app's business logic, network requests, login, payments, background services, or all screens work. It is an initial service-desk smoke test only.
