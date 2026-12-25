"""Sanitized service-report export for optional external customer portals."""
from __future__ import annotations
import json
from pathlib import Path

class CustomerPortalExport:
    @staticmethod
    def sanitized_report(report) -> dict:
        data = report.to_dict()
        serial = str(data.get("serial", ""))
        data["serial"] = (serial[:3] + "…" + serial[-2:]) if len(serial) > 6 else "[REDACTED]"
        data["export_profile"] = "customer-portal-sanitized"
        # Avoid accidental disclosure of user paths or arbitrary device output fields.
        allowed_names = {"Model", "Výrobce", "Zařízení", "Produkt", "Android", "SDK", "Build",
                         "Bezpečnostní záplata", "CPU ABI", "Bootloader", "Slot", "Verified Boot state",
                         "Šifrování", "Typ šifrování", "Šifrování metadat", "SELinux", "Baterie",
                         "Teploty", "RAM", "Úložiště"}
        data["facts"] = [{k: v for k, v in fact.items() if k in {"name", "value", "source", "confidence", "severity"}}
                         for fact in data.get("facts", []) if fact.get("name") in allowed_names]
        return data

    @classmethod
    def export_json(cls, report, destination: str | Path) -> Path:
        path = Path(destination).expanduser().resolve()
        if path.exists():
            raise FileExistsError("Cílový soubor už existuje; nebude přepsán.")
        if path.suffix.casefold() != ".json":
            raise ValueError("Export musí mít příponu .json.")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cls.sanitized_report(report), ensure_ascii=False, indent=2), encoding="utf-8")
        return path
