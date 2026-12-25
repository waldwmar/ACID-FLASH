# Windows USB diagnostics and driver administration

The USB workspace combines two independent capabilities:

1. Present Plug-and-Play device discovery and interface classification (heuristic).
2. Windows driver-store administration through the built-in `pnputil.exe` tool.

## Application responsiveness

Windows PnP discovery runs on the application IO worker rather than the Tkinter UI thread. The USB page displays a loading state while the query runs, then updates the device table when the result is returned. If another service task is already using the single IO worker, the scan is not started and the page does not display a false loading state. A failed PowerShell query is shown as a diagnostic error; it does not trigger driver changes.

## Driver-store operations

- `pnputil /enum-drivers` lists third-party driver packages.
- `pnputil /add-driver <file.inf> /install` adds an INF package and asks Windows to install/update matching devices.
- Folder import uses `*.inf /subdirs` to find packages in nested folders.
- `pnputil /export-driver <oemNN.inf | *> <directory>` exports published packages.
- `pnputil /delete-driver oemNN.inf /uninstall` removes the published driver and uninstalls it from devices using it. `/force` is separately opt-in because it can remove a package while it is in use.

## Selected USB device controls

For the Instance ID selected in the live USB table, the app exposes PnP rescan, restart, enable and disable. It passes the exact selected ID as a separate process argument; no shell interpolation is used. Disabling an interface can disconnect ADB/Fastboot or USB input devices.

## Windows enforcement

PnPUtil ships with Windows. Most add/remove/device-management actions require an elevated process. Windows continues to enforce driver package signature policy, hardware matching, Code Integrity and device-protection rules. ACID FLASH does not bypass those checks, force an incompatible package onto a device, or silently install a downloaded driver. A successful `/add-driver /install` may not replace a higher-ranked package, as documented by Microsoft.

Official references:

- [PnPUtil command syntax](https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/pnputil-command-syntax)
- [PnPUtil examples](https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/pnputil-examples)
