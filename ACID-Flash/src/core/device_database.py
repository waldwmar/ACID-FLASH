"""Small, curated Android device identity catalogue.

Initial records are drawn from the public LineageOS device catalogue. This is
not a complete Android device list and a listed device does not imply that an
arbitrary ROM is safe or compatible with it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable


SOURCE_NAME = "LineageOS Device Wiki"
SOURCE_URL = "https://lineageos.github.io/lineage_wiki/devices/"


@dataclass(frozen=True)
class DeviceRecord:
    manufacturer: str
    model: str
    codename: str
    aliases: tuple[str, ...] = ()
    source: str = SOURCE_NAME
    source_url: str = ""
    catalogue_note: str = "Listed in the LineageOS device catalogue; verify the exact hardware variant separately"

    def __post_init__(self) -> None:
        if not self.source_url:
            object.__setattr__(self, "source_url", f"https://lineageos.github.io/lineage_wiki/devices/{self.codename.casefold()}/")


def _n(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").casefold())


# Deliberately curated starter set; records are not a statement of current
# official support/build availability for every hardware variant.
_RECORDS = [
    DeviceRecord("Xiaomi", "Redmi Note 9", "merlinx", ("Redmi Note 9" ,)),
    DeviceRecord("Xiaomi", "Redmi Note 8", "ginkgo", ("Redmi Note 8T",)),
    DeviceRecord("Xiaomi", "Redmi 9", "lancelot"),
    DeviceRecord("Xiaomi", "Redmi Note 10 Pro", "sweet", ("Redmi Note 10 Pro India", "Redmi Note 10 Pro Max")),
    DeviceRecord("Xiaomi", "Redmi Note 10S", "rosemary", ("POCO M5s",)),
    DeviceRecord("Xiaomi", "Xiaomi 12", "cupid"),
    DeviceRecord("Xiaomi", "Xiaomi 12 Pro", "zeus"),
    DeviceRecord("Xiaomi", "Xiaomi 13", "fuxi"),
    DeviceRecord("Xiaomi", "Xiaomi 13 Pro", "nuwa"),
    DeviceRecord("Xiaomi", "Xiaomi 12T", "plato"),
    DeviceRecord("Xiaomi", "POCO F1", "beryllium"),
    DeviceRecord("Xiaomi", "POCO F3", "alioth", ("Redmi K40", "Xiaomi Mi 11X")),
    DeviceRecord("Xiaomi", "POCO F4", "munch", ("Redmi K40S",)),
    DeviceRecord("Xiaomi", "POCO F5", "marble", ("Redmi Note 12 Turbo",)),
    DeviceRecord("Xiaomi", "POCO F5 Pro", "mondrian", ("Redmi K60",)),
    DeviceRecord("Xiaomi", "POCO F6", "peridot", ("Redmi Turbo 3",)),
    DeviceRecord("Xiaomi", "POCO F6 Pro", "vermeer", ("Redmi K70",)),
    DeviceRecord("Xiaomi", "POCO X3 NFC", "surya"),
    DeviceRecord("Xiaomi", "POCO X3 Pro", "vayu"),
    DeviceRecord("Xiaomi", "Redmi 12C", "earth", ("POCO C55",)),
    DeviceRecord("Xiaomi", "Redmi 13C", "gale", ("POCO C65",)),
    DeviceRecord("Motorola", "Motorola edge 20", "berlin"),
    DeviceRecord("Motorola", "Motorola edge 30", "dubai"),
    DeviceRecord("Motorola", "Motorola edge 30 fusion", "tundra", ("Motorola moto S30 Pro",)),
    DeviceRecord("Motorola", "Motorola edge 40", "lyriq"),
    DeviceRecord("Motorola", "Motorola edge 40 pro", "rtwo", ("Motorola moto X40", "Motorola edge+ 2023")),
    DeviceRecord("Motorola", "Motorola moto g30", "caprip"),
    DeviceRecord("Motorola", "Motorola moto g32", "devon"),
    DeviceRecord("Motorola", "Motorola moto g52", "rhode"),
    DeviceRecord("Samsung", "Galaxy S10", "beyond1lte"),
    DeviceRecord("Samsung", "Galaxy S10+", "beyond2lte"),
    DeviceRecord("Samsung", "Galaxy S10e", "beyond0lte"),
    DeviceRecord("Samsung", "Galaxy S20", "x1s"),
    DeviceRecord("Samsung", "Galaxy S20 FE Snapdragon", "r8q", ("Galaxy S20 FE 5G",)),
    DeviceRecord("Samsung", "Galaxy S22", "r0s"),
    DeviceRecord("Samsung", "Galaxy S22+", "g0s"),
    DeviceRecord("Samsung", "Galaxy S22 Ultra", "b0s"),
    DeviceRecord("Samsung", "Galaxy S23", "dm1q"),
    DeviceRecord("Samsung", "Galaxy S23 Ultra", "dm3q"),
    DeviceRecord("Samsung", "Galaxy A52 4G", "a52q"),
    DeviceRecord("Samsung", "Galaxy A52s 5G", "a52sxq"),
    DeviceRecord("Samsung", "Galaxy A53 5G", "a53x"),
    DeviceRecord("Samsung", "Galaxy A55 5G", "a55x"),
    DeviceRecord("Realme", "Realme 9 Pro 5G", "oscar"),
    DeviceRecord("Realme", "Realme GT Neo6", "bale"),
    DeviceRecord("Realme", "Realme GT7 Pro", "pista"),
    DeviceRecord("ZTE", "ZTE Axon 9 Pro", "akershus"),
    DeviceRecord("Google", "Pixel 6", "oriole"),
    DeviceRecord("Google", "Pixel 6 Pro", "raven"),
    DeviceRecord("Google", "Pixel 6a", "bluejay"),
    DeviceRecord("Google", "Pixel 7", "panther"),
    DeviceRecord("Google", "Pixel 7 Pro", "cheetah"),
    DeviceRecord("Google", "Pixel 7a", "lynx"),
    DeviceRecord("Google", "Pixel 8", "shiba"),
    DeviceRecord("Google", "Pixel 8 Pro", "husky"),
    DeviceRecord("Google", "Pixel 8a", "akita"),
    DeviceRecord("Google", "Pixel 9", "tokay"),
    DeviceRecord("Google", "Pixel 9 Pro", "caiman"),
    DeviceRecord("Google", "Pixel 9 Pro Fold", "comet"),
    DeviceRecord("Google", "Pixel 9 Pro XL", "komodo"),
    DeviceRecord("Google", "Pixel 9a", "tegu"),
    DeviceRecord("Google", "Pixel 10", "frankel"),
    DeviceRecord("Google", "Pixel 10 Pro", "blazer"),
    DeviceRecord("Google", "Pixel 10 Pro Fold", "rango"),
    DeviceRecord("Google", "Pixel 10 Pro XL", "mustang"),
    DeviceRecord("Google", "Pixel 10a", "stallion"),
    DeviceRecord("OnePlus", "OnePlus 8", "instantnoodle"),
    DeviceRecord("OnePlus", "OnePlus 8 Pro", "instantnoodlep"),
    DeviceRecord("OnePlus", "OnePlus 9", "lemonade"),
    DeviceRecord("OnePlus", "OnePlus 11 5G", "salami"),
    DeviceRecord("OnePlus", "OnePlus 12", "waffle"),
    DeviceRecord("OnePlus", "OnePlus 12R", "aston"),
    DeviceRecord("OnePlus", "OnePlus 13", "dodge"),
    DeviceRecord("OnePlus", "OnePlus 13R", "giulia"),
    DeviceRecord("OnePlus", "OnePlus 15", "infiniti"),
    DeviceRecord("OnePlus", "OnePlus 15T", "fairlady"),
    DeviceRecord("Huawei", "Huawei P20 Pro", "charlotte",
                 catalogue_note="Older wiki record; its device page says it is no longer maintained"),
    DeviceRecord("Honor", "Honor View 10", "berkeley",
                 catalogue_note="Legacy installation instructions are for LineageOS 16.0"),
    DeviceRecord("Honor", "Honor 4X", "cherry", ("Huawei Honor 4",)),
]


class DeviceDatabase:
    def __init__(self, records: Iterable[DeviceRecord] | None = None) -> None:
        self.records = tuple(records if records is not None else _RECORDS)

    def search(self, query: str = "") -> list[DeviceRecord]:
        needle = _n(query)
        if not needle:
            return sorted(self.records, key=lambda row: (row.manufacturer.casefold(), row.model.casefold()))
        found = []
        for record in self.records:
            haystack = _n(" ".join((record.manufacturer, record.model, record.codename, *record.aliases)))
            if needle in haystack:
                found.append(record)
        return sorted(found, key=lambda row: (row.manufacturer.casefold(), row.model.casefold()))

    def identify(self, info: dict[str, str]) -> list[DeviceRecord]:
        """Match exact device/product codenames first, then exact model aliases."""
        values = {key.casefold(): str(value).strip() for key, value in info.items() if value}
        codename_values = {
            _n(value) for key, value in values.items()
            if key in {"zařízení", "device", "produkt", "product", "codename", "ro.product.device", "ro.product.name"}
            and value and value.casefold() not in {"nezjištěno", "unknown", "n/a"}
        }
        model_values = {
            _n(value) for key, value in values.items()
            if key in {"model", "ro.product.model"} and value
            and value.casefold() not in {"nezjištěno", "unknown", "n/a"}
        }
        exact_code = [record for record in self.records if _n(record.codename) in codename_values]
        if exact_code:
            return exact_code
        return [record for record in self.records
                if _n(record.model) in model_values or any(_n(alias) in model_values for alias in record.aliases)]

    @property
    def manufacturers(self) -> list[str]:
        return sorted({record.manufacturer for record in self.records}, key=str.casefold)
