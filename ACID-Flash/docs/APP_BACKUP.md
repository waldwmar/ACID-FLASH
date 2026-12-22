# APK Backup and Package List Export

The APK backup module uses Android Package Manager (`pm list packages` and `pm path`) and ADB Pull.

Features:

- export installed package names to UTF-8 CSV;
- select third-party apps only (default) or include all package names;
- copy readable base and split APK files into one folder per package;
- create `backup-manifest.csv` with remote path, local path, and status for every APK item.

Important limitations:

- this is an APK-file backup, not a complete application backup;
- private application data, accounts, credentials, settings, and protected content are not copied;
- Android/OEM restrictions may prevent ADB shell from reading certain APK paths;
- split APKs are stored as separate files and are not repackaged;
- a successful copy does not establish that an APK can be restored or installed on a different Android version/device;
- backup destination storage should be sufficient for all selected APK files.

The module makes no changes to installed applications or their data.
