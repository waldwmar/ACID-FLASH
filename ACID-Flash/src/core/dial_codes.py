"""Read-only Android dial-code catalogue with manufacturer matching."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DialCode:
    code: str
    title: str
    description: str
    manufacturers: tuple[str, ...] = ("*",)
    models: tuple[str, ...] = ()
    category: str = "Informace"
    confidence: str = "Běžně podporováno"
    note: str = "Dostupnost závisí na aplikaci Telefon, firmware, CSC/regionu a operátorovi."


class DialCodeCatalog:
    def __init__(self) -> None:
        universal = ("*",)
        self.codes = [
            DialCode("*#06#", "IMEI zařízení", "Zobrazí IMEI/IMEI2; na některých telefonech také sériové identifikátory.", universal, category="Identifikace", confidence="Standardní MMI"),
            DialCode("*#07#", "SAR / RF informace", "Zobrazí dostupné informace o SAR nebo shodě rádiového zařízení.", universal, category="Identifikace", confidence="Často dostupné"),
            DialCode("*#*#4636#*#*", "Android Testing menu", "Informace o telefonu, síti, Wi‑Fi a využití. Některé obrazovky umožňují změnit síťové preference; pouze pro čtení.", universal, category="Diagnostika", confidence="AOSP / vybrané ROM"),
            DialCode("*#*#7287#*#*", "Google Pixel Repair Diagnostics", "Oficiální diagnostická aplikace Pixel pro test displeje, senzorů, konektivity a dalších částí.", ("google", "pixel"), category="Diagnostika", confidence="Oficiálně potvrzeno pro Pixel 3+", note="Vyžaduje internet a podporovaný Pixel. Po zadání postupuj podle obrazovky.") ,
            DialCode("*#0*#", "Samsung Hardware Test", "Testovací nabídka displeje, dotyku, reproduktorů, vibrací, senzorů a kamer.", ("samsung",), category="Diagnostika", confidence="Mnoho Galaxy modelů", note="Může být vypnuto u některých CSC, regionů nebo operátorů. Alternativou je Samsung Members → Diagnostika."),
            DialCode("*#1234#", "Samsung Firmware Version", "Zobrazí AP/CP/CSC verze firmware.", ("samsung",), category="Informace", confidence="Vybrané Galaxy modely"),
            DialCode("*#0228#", "Samsung Battery Status", "Zobrazí informace o napětí, teplotě a stavu baterie.", ("samsung",), category="Diagnostika", confidence="Vybrané Galaxy modely", note="Nemačkej kalibrační/refresh volby, pokud nevíš, co dělají."),
            DialCode("*#*#6484#*#*", "Xiaomi / Redmi / POCO CIT", "Otevře hardwarové testy displeje, dotyku, senzorů, reproduktorů, mikrofonu a dalších komponent.", ("xiaomi", "redmi", "poco"), category="Diagnostika", confidence="Oficiální Xiaomi support" , note="U některých modelů lze CIT otevřít také opakovaným klepnutím na Kernel version v Detailních informacích."),
            DialCode("*#*#64663#*#*", "Xiaomi CIT – alternativní kód", "Alternativní vstup do nabídky hardwarových testů na některých starších / vybraných Xiaomi modelech.", ("xiaomi", "redmi", "poco"), category="Diagnostika", confidence="Vybrané modely", note="Novější MIUI/HyperOS může kód blokovat; přednost má *#*#6484#*#*."),
            DialCode("*#899#", "OPPO / realme AfterSales", "Otevře after-sales / servisní diagnostickou nabídku na vybraných modelech.", ("oppo", "realme"), category="Diagnostika", confidence="Vybrané modely", note="Nabídka může obsahovat i servisní nastavení. Neprováděj změny mimo testy."),
            DialCode("*#*#2486#*#*", "Motorola CQA Test", "Otevře CQA testovací nabídku komponent, například kamer, displeje a senzorů.", ("motorola",), category="Diagnostika", confidence="Vybrané modely", note="Potvrzeno v servisních manuálech některých modelových řad; nepodporované modely kód ignorují."),
            DialCode("*#808#", "OnePlus / OPPO Manual Test", "Servisní manuální testovací nabídka na vybraných starších modelech.", ("oneplus", "oppo"), category="Diagnostika", confidence="Vybrané modely", note="Novější OxygenOS/ColorOS může nabídku odstranit nebo omezit."),
        ]

    @staticmethod
    def _normalize(value: str) -> str:
        return str(value or "").strip().casefold()

    def for_device(self, manufacturer: str = "", model: str = "", query: str = "") -> list[DialCode]:
        maker = self._normalize(manufacturer)
        device_model = self._normalize(model)
        normalized_query = self._normalize(query)
        result = []
        for item in self.codes:
            matched = "*" in item.manufacturers or any(m in maker or m in device_model for m in item.manufacturers)
            if not matched:
                continue
            if normalized_query and normalized_query not in " ".join((item.code, item.title, item.description, item.category)).casefold():
                continue
            result.append(item)
        return result
