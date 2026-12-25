"""Catalogue and launcher for licensed third-party mobile service suites.

This module deliberately does not automate undocumented vendor commands or
security-bypass procedures. It records public, high-level capabilities and
launches the vendor's own application when the operator has installed it.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


class ProviderCatalogError(RuntimeError):
    """Invalid provider configuration or launch failure."""


@dataclass(frozen=True)
class ServiceProvider:
    provider_id: str
    name: str
    product: str
    summary: str
    capabilities: tuple[str, ...]
    modes: tuple[str, ...]
    prerequisites: tuple[str, ...]
    release_label: str
    release_date: str
    source_url: str
    source_note: str


PROVIDERS: tuple[ServiceProvider, ...] = (
    ServiceProvider(
        provider_id="octoplus",
        name="Octoplus / Octopus",
        product="Octoplus FRP Tool",
        summary=(
            "Model-specific vendor service operations. Public release notes show "
            "server-based services for selected MTK devices and support for "
            "selected ZTE Unisoc / ADL and Samsung Qualcomm / EDL platforms."
        ),
        capabilities=(
            "Vendor-operated FRP service for selected models",
            "Selected factory-reset and bootloader service operations",
            "Model / chipset / security-version dependent support",
        ),
        modes=("ADB", "Recovery / MI Assistant", "MTK service mode", "Unisoc ADL", "Qualcomm EDL 9008", "Samsung Download Mode"),
        prerequisites=(
            "Installed Octoplus application and compatible drivers",
            "Valid vendor account; some server operations consume credits",
            "Exact model and hardware revision must appear in the vendor's current support list",
        ),
        release_label="FRP Tool 3.1.3",
        release_date="2026-12-10",
        source_url="https://octopusbox.com/eng/news/details/1107",
        source_note="Official vendor release notes; some listed operations are explicitly marked test-mode.",
    ),
    ServiceProvider(
        provider_id="chimera",
        name="Chimera Tool",
        product="Chimera Tool",
        summary=(
            "Professional multi-brand service suite with vendor-maintained, "
            "model-specific procedures. Public updates describe Samsung Download "
            "Mode and MediaTek BROM / Preloader service families."
        ),
        capabilities=(
            "Selected Samsung Download Mode service operations",
            "Selected MediaTek BROM / Preloader firmware and service operations",
            "Vendor-maintained model and firmware compatibility catalogue",
        ),
        modes=("Samsung Download Mode", "MediaTek BROM", "MediaTek Preloader", "ADB / Fastboot where supported"),
        prerequisites=(
            "Installed Chimera Tool and supported interface / driver",
            "Active vendor licence or service entitlement as required by the selected operation",
            "Exact model, chipset and security patch must match current vendor documentation",
        ),
        release_label="November–December 2026 service updates",
        release_date="2026-11-16",
        source_url="https://chimeratool.com.cn/en/download",
        source_note="Official product download / changelog page; support differs by model and firmware.",
    ),
    ServiceProvider(
        provider_id="unlocktool",
        name="UnlockTool",
        product="UnlockTool",
        summary=(
            "Commercial multi-brand servicing application. Vendor update announcements "
            "describe selected Samsung Exynos Download Mode and MediaTek device services."
        ),
        capabilities=(
            "Selected vendor-operated FRP and factory-reset services",
            "Selected readback / firmware servicing workflows",
            "Compatibility changes delivered through frequent vendor updates",
        ),
        modes=("Samsung Download Mode", "MediaTek service modes", "Qualcomm service modes", "ADB / Fastboot where supported"),
        prerequisites=(
            "Installed UnlockTool and an active vendor activation / reseller entitlement",
            "Current vendor package and drivers",
            "Exact model, chipset and firmware compatibility must be confirmed in the vendor application",
        ),
        release_label="2026.10 service updates",
        release_date="2026-10-31",
        source_url="https://t.me/s/unlocktool_channel",
        source_note="Vendor update channel; announcements are not a public API or SDK specification.",
    ),
)


class ProviderCatalog:
    """Search the public provider catalogue and launch locally installed tools."""

    def __init__(self, providers: tuple[ServiceProvider, ...] = PROVIDERS,
                 popen: Callable[..., object] | None = None) -> None:
        self.providers = {provider.provider_id: provider for provider in providers}
        self._popen = popen or subprocess.Popen

    def list_providers(self, query: str = "") -> list[ServiceProvider]:
        term = (query or "").strip().casefold()
        values = list(self.providers.values())
        if not term:
            return values
        return [p for p in values if term in " ".join((
            p.name, p.product, p.summary, " ".join(p.capabilities), " ".join(p.modes),
        )).casefold()]

    def get(self, provider_id: str) -> ServiceProvider:
        try:
            return self.providers[provider_id]
        except KeyError as exc:
            raise ProviderCatalogError(f"Neznámý poskytovatel: {provider_id}") from exc

    @staticmethod
    def validate_executable(path: str | Path) -> Path:
        candidate = Path(path).expanduser()
        if not candidate.is_file():
            raise ProviderCatalogError("Vybraný program nebyl nalezen.")
        if candidate.suffix.casefold() != ".exe":
            raise ProviderCatalogError("Cesta musí ukazovat na Windows EXE poskytovatele.")
        return candidate.resolve()

    def launch(self, provider_id: str, executable_path: str | Path) -> object:
        self.get(provider_id)
        executable = self.validate_executable(executable_path)
        try:
            # Never use shell=True and do not invent unsupported vendor CLI flags.
            return self._popen([str(executable)], cwd=str(executable.parent))
        except OSError as exc:
            raise ProviderCatalogError(f"Program poskytovatele nelze spustit: {exc}") from exc
