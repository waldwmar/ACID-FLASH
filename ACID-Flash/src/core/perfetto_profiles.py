"""Small, reviewed Perfetto capture profiles with per-device category filtering."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class PerfettoCaptureProfile:
    key: str
    name: str
    description: str
    categories: tuple[str, ...]


@dataclass(frozen=True)
class ResolvedPerfettoProfile:
    profile: PerfettoCaptureProfile
    supported_categories: tuple[str, ...]
    unavailable_categories: tuple[str, ...]


class PerfettoProfileError(ValueError):
    """Profile key or supported category set is invalid."""


class PerfettoProfileLibrary:
    PROFILES = (
        PerfettoCaptureProfile(
            "ui_lag", "UI Lag / odezva rozhraní",
            "Sledování plánovače CPU, vykreslování, vstupu, WindowManageru a ActivityManageru.",
            ("sched", "freq", "gfx", "view", "input", "wm", "am"),
        ),
        PerfettoCaptureProfile(
            "cpu_scheduler", "CPU Scheduler / vytížení procesoru",
            "Plánování vláken, frekvence CPU, nečinnost a napájecí události.",
            ("sched", "freq", "idle", "power", "binder_driver"),
        ),
        PerfettoCaptureProfile(
            "graphics", "Graphics / vykreslování",
            "Vykreslování, UI, WindowManager, vstup a související plánování CPU.",
            ("gfx", "view", "wm", "input", "sched", "freq"),
        ),
    )
    _BY_KEY = {profile.key: profile for profile in PROFILES}

    @classmethod
    def get(cls, key: str) -> PerfettoCaptureProfile:
        try:
            return cls._BY_KEY[(key or "").strip()]
        except KeyError as exc:
            raise PerfettoProfileError("Vybraný Perfetto profil neexistuje.") from exc

    @classmethod
    def names(cls) -> tuple[str, ...]:
        return tuple(profile.name for profile in cls.PROFILES)

    @classmethod
    def by_name(cls, name: str) -> PerfettoCaptureProfile:
        for profile in cls.PROFILES:
            if profile.name == name:
                return profile
        raise PerfettoProfileError("Vybraný Perfetto profil neexistuje.")

    @classmethod
    def resolve(cls, profile: str | PerfettoCaptureProfile, available: Iterable[str]) -> ResolvedPerfettoProfile:
        selected = cls.get(profile) if isinstance(profile, str) else profile
        if not isinstance(selected, PerfettoCaptureProfile):
            raise PerfettoProfileError("Neplatný Perfetto profil.")
        supported_set = {value.strip() for value in available if isinstance(value, str)}
        supported = tuple(value for value in selected.categories if value in supported_set)
        missing = tuple(value for value in selected.categories if value not in supported_set)
        if not supported:
            raise PerfettoProfileError(
                "Zařízení nenahlásilo žádnou kategorii vybraného profilu. Zkontroluj podporu atrace a verzi Androidu."
            )
        return ResolvedPerfettoProfile(selected, supported, missing)
