# ACID FLASH Service Core

This package adds a typed multi-protocol foundation for Android service workflows.

## Included

- Read-only ADB and Fastboot discovery.
- Conservative USB-ID classification for Qualcomm EDL and common MediaTek BROM/Preloader identifiers.
- Windows Plug-and-Play instance-ID parsing for USB inventory. The parser consumes supplied rows and does not install drivers or alter device state.
- Model/profile capability registry.
- Policy-aware operation planning with authorization gates and auditable results.
- Firmware file metadata inspection (size and SHA-256) without flashing or executing firmware.
- Protection-state findings for screen lock, FRP, MDM, OEM account protection, and Knox Guard, with authorized recovery routes.

## Limits

USB identifiers are not proof of chipset identity. MediaTek IDs vary by model and driver; unknown IDs remain unknown. EDL/BROM detection does not grant access to protected storage. Signed loaders and OEM authorization may still be required.

FRP, MDM, screen-lock bypass, and account-removal procedures are not implemented. Supported recovery uses owner credentials or the manufacturer's / organization's authorized service channel. The protection module records findings and recommended recovery routes only.

Firmware inspection is metadata-only. It does not validate vendor signatures, establish firmware/device compatibility, or flash a device.

## Integration

Import from `src.service_core` in the existing ACID-Flash application. Keep hardware adapters isolated behind interfaces and add model profiles only with reproducible evidence and test coverage.
