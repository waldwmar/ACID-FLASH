"""Adapter facade over the existing Google Android Management client."""
from __future__ import annotations
from .base import ProviderCapability, ProviderAdapterError

class GoogleAndroidManagementAdapter:
    capability = ProviderCapability(
        provider_id="google_android_management", operation="managed_device_commands",
        api_supported=True,
        documentation_url="https://developers.google.com/android/management/reference/rest",
        destructive=True,
    )

    def __init__(self, client):
        if client is None:
            raise ProviderAdapterError("AndroidManagementClient nebyl předán.")
        self.client = client

    def preflight(self, device, command_type: str):
        if not getattr(device, "name", "") or not getattr(device, "enterprise_id", ""):
            raise ProviderAdapterError("Zařízení nemá platný enterprise kontext.")
        return {"ready": True, "device": device.name, "command_type": command_type,
                "note": "Příkaz musí dále projít kontrolami a potvrzením existujícího klienta."}

    def execute(self, device, command_type: str, **kwargs):
        return self.client.issue_command(device, command_type, **kwargs)

    def poll(self, operation_id: str):
        raise ProviderAdapterError("Polling se řídí stavem příkazu vráceným Android Management API.")

    def revoke(self, account: str):
        raise ProviderAdapterError("Odvolání service-account klíče se provádí v Google Cloud IAM.")
