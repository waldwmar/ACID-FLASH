"""Explicitly registered, documented provider adapters."""
from .base import ProviderAdapter, ProviderCapability, ProviderAdapterError
from .google_android_management import GoogleAndroidManagementAdapter

__all__ = ["ProviderAdapter", "ProviderCapability", "ProviderAdapterError", "GoogleAndroidManagementAdapter"]
