"""Read-only MCP tool manifest for optional local integrations (no server side effects)."""
from __future__ import annotations

TOOLS = (
    {"name": "acidflash.list_devices", "description": "List currently connected ADB/Fastboot devices.", "read_only": True},
    {"name": "acidflash.device_profile", "description": "Read a consolidated device profile for a selected serial.", "read_only": True},
    {"name": "acidflash.inspect_firmware", "description": "Inspect a local OTA/IMG file without flashing it.", "read_only": True},
    {"name": "acidflash.usb_scan", "description": "Read Windows USB/PnP device status.", "read_only": True},
    {"name": "acidflash.inspect_ios", "description": "Read available iOS/iPadOS device information.", "read_only": True},
)

def list_tools():
    return [dict(item) for item in TOOLS]
