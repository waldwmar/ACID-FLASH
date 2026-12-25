"""Typed provider adapter contract; no arbitrary URL or shell execution surface."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol

class ProviderAdapterError(RuntimeError):
    pass

@dataclass(frozen=True)
class ProviderCapability:
    provider_id: str
    operation: str
    api_supported: bool
    documentation_url: str
    destructive: bool = False
    credit_cost_known: bool = False

class ProviderAdapter(Protocol):
    capability: ProviderCapability
    def preflight(self, **kwargs): ...
    def execute(self, **kwargs): ...
    def poll(self, operation_id: str): ...
    def revoke(self, account: str): ...
