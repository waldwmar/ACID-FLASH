# ACID FLASH Service Core

This package adds a typed multi-protocol foundation for service workflows.

## Included
- Read-only ADB and Fastboot discovery.
- Conservative USB-ID classification for Qualcomm EDL and common MediaTek BROM/Preloader identifiers.
- Model/profile capability registry.
- Policy-aware operation planning with authorization gates and auditable results.

## Limits
USB identifiers are not proof of chipset identity. MediaTek IDs vary by model and driver; unknown IDs remain unknown. EDL/BROM detection does not grant access to protected storage. Signed loaders and OEM authorization may still be required.

FRP, MDM, screen-lock bypass, and account-removal procedures are not implemented. Supported recovery uses owner credentials or the manufacturer's authorized service channel.

## Integration
Import from src.service_core in the existing ACID-Flash application. Keep hardware adapters isolated behind interfaces and add model profiles only with reproducible evidence and test coverage.
