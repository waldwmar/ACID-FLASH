"""Local device intake, inspection, repair-ticket and audit workflow.

This module intentionally does not claim third-party certification or perform
paid IMEI/blacklist/finance checks. External screening results must be recorded
with their provider and timestamp, or integrated through a separately licensed
provider adapter.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


TICKET_CATEGORIES = ("repair", "buyback", "pawn_intake", "trade_in", "inspection")
TICKET_STATUSES = (
    "RECEIVED", "DIAGNOSIS", "WAITING_APPROVAL", "WAITING_PARTS", "IN_REPAIR",
    "QUALITY_CHECK", "READY", "DELIVERED", "HOLD", "REJECTED", "CANCELLED",
)
STATUS_LABELS = {
    "RECEIVED": "Přijato", "DIAGNOSIS": "Diagnostika", "WAITING_APPROVAL": "Čeká na schválení",
    "WAITING_PARTS": "Čeká na díly", "IN_REPAIR": "V opravě", "QUALITY_CHECK": "Výstupní kontrola",
    "READY": "Připraveno k předání", "DELIVERED": "Předáno", "HOLD": "Pozastaveno",
    "REJECTED": "Odmítnuto", "CANCELLED": "Zrušeno",
}
GRADES = ("A", "B", "C", "D", "F", "UNASSESSED")
CHECK_RESULTS = ("PASS", "FAIL", "NOT_TESTED", "NOT_APPLICABLE")
RISK_STATUSES = ("NOT_CHECKED", "CLEAR", "FLAGGED", "INCONCLUSIVE", "PROVIDER_UNAVAILABLE")

# A transition graph keeps the work order coherent. HOLD can resume at the
# diagnosis stage; a delivered/cancelled ticket is terminal unless reopened by
# creating a new ticket, preserving the audit history.
_ALLOWED_TRANSITIONS = {
    "RECEIVED": {"DIAGNOSIS", "HOLD", "REJECTED", "CANCELLED"},
    "DIAGNOSIS": {"WAITING_APPROVAL", "WAITING_PARTS", "IN_REPAIR", "QUALITY_CHECK", "HOLD", "REJECTED", "CANCELLED"},
    "WAITING_APPROVAL": {"IN_REPAIR", "WAITING_PARTS", "HOLD", "CANCELLED", "REJECTED"},
    "WAITING_PARTS": {"IN_REPAIR", "HOLD", "CANCELLED"},
    "IN_REPAIR": {"WAITING_PARTS", "QUALITY_CHECK", "HOLD", "CANCELLED"},
    "QUALITY_CHECK": {"IN_REPAIR", "READY", "HOLD"},
    "READY": {"DELIVERED", "IN_REPAIR", "HOLD"},
    "HOLD": {"DIAGNOSIS", "WAITING_APPROVAL", "WAITING_PARTS", "IN_REPAIR", "QUALITY_CHECK", "CANCELLED", "REJECTED"},
    "REJECTED": set(), "CANCELLED": set(), "DELIVERED": set(),
}

PHONE_CHECKLIST = (
    ("power", "Napájení a start", "Základní funkce"),
    ("display", "Displej – obraz, jas a vady", "Displej"),
    ("touch", "Dotyková vrstva – všechny oblasti", "Displej"),
    ("dead_pixels", "Mrtvé pixely / vypálení", "Displej"),
    ("front_camera", "Přední kamera", "Kamera a audio"),
    ("rear_camera", "Zadní kamery a ostření", "Kamera a audio"),
    ("flash", "Blesk", "Kamera a audio"),
    ("microphone", "Mikrofony a záznam", "Kamera a audio"),
    ("earpiece", "Sluchátko", "Kamera a audio"),
    ("speaker", "Hlasitý reproduktor", "Kamera a audio"),
    ("buttons", "Tlačítka a přepínače", "Ovládání"),
    ("vibration", "Vibrace / haptika", "Ovládání"),
    ("biometrics", "Otisk / Face ID / biometrie", "Zabezpečení"),
    ("proximity", "Proximity a světelný senzor", "Senzory"),
    ("accelerometer", "Akcelerometr a orientace", "Senzory"),
    ("gyroscope", "Gyroskop / kompas", "Senzory"),
    ("wifi", "Wi-Fi připojení", "Konektivita"),
    ("bluetooth", "Bluetooth", "Konektivita"),
    ("gps", "GPS / poloha", "Konektivita"),
    ("cellular", "Mobilní síť / SIM / hovor", "Konektivita"),
    ("sms", "SMS / mobilní data", "Konektivita"),
    ("usb_port", "USB / nabíjecí konektor", "Napájení"),
    ("charging", "Nabíjení a stabilita", "Napájení"),
    ("battery", "Baterie – kondice / výdrž", "Napájení"),
    ("headphone", "Sluchátkový výstup", "Konektivita"),
    ("storage", "Interní úložiště", "Systém"),
    ("sensors", "Ostatní senzory", "Senzory"),
    ("housing", "Rám, záda a mechanické poškození", "Vzhled"),
    ("screen_glass", "Sklo displeje a praskliny", "Vzhled"),
    ("water_damage", "Známky kontaktu s kapalinou", "Vzhled"),
    ("parts_authenticity", "Původnost dílů (ověřeno / neověřeno)", "Původnost dílů"),
    ("activation_lock", "Aktivační / Google účetní zámek", "Stav zámků"),
    ("mdm", "MDM / firemní správa", "Stav zámků"),
    ("carrier_lock", "SIM-lock / operátor", "Stav zámků"),
    ("bootloader", "Bootloader / root stav", "Systém"),
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalize_imei(value: str | None) -> str:
    return re.sub(r"[\s-]", "", str(value or ""))


def is_valid_imei(value: str | None) -> bool:
    """Validate the IMEI's 15-digit Luhn check digit; blank is allowed upstream."""
    imei = normalize_imei(value)
    if not re.fullmatch(r"\d{15}", imei):
        return False
    total = 0
    for index, char in enumerate(imei):
        digit = int(char)
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


@dataclass(frozen=True)
class ChecklistItem:
    code: str
    label: str
    category: str


class ServiceCenterError(RuntimeError):
    pass


class ServiceCenter:
    """SQLite-backed service-centre workspace with an append-only event trail."""

    def __init__(self, database_path: str | Path | None = None, attachment_dir: str | Path | None = None) -> None:
        if database_path is None:
            base = Path(os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA") or (Path.home() / ".config"))
            base = base / "ACIDFlash" / "ServiceCenter"
            database_path = base / "service_center.sqlite3"
        if str(database_path) == ":memory:":
            self.database_path = ":memory:"
            self.attachment_dir = Path(attachment_dir or Path.cwd() / "acid_service_attachments")
        else:
            db_path = Path(database_path).expanduser()
            db_path.parent.mkdir(parents=True, exist_ok=True)
            self.database_path = str(db_path)
            self.attachment_dir = Path(attachment_dir) if attachment_dir else db_path.parent / "attachments"
        self.attachment_dir.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.database_path, timeout=15, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        if self.database_path != ":memory:":
            self._conn.execute("PRAGMA journal_mode = WAL")
        self._create_schema()

    def close(self) -> None:
        self._conn.close()

    def _create_schema(self) -> None:
        self._conn.executescript("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_code TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL,
            device_type TEXT NOT NULL,
            manufacturer TEXT NOT NULL DEFAULT '',
            model TEXT NOT NULL DEFAULT '',
            variant TEXT NOT NULL DEFAULT '',
            serial TEXT NOT NULL DEFAULT '',
            adb_serial TEXT NOT NULL DEFAULT '',
            imei1 TEXT NOT NULL DEFAULT '',
            imei2 TEXT NOT NULL DEFAULT '',
            color TEXT NOT NULL DEFAULT '',
            storage TEXT NOT NULL DEFAULT '',
            os_version TEXT NOT NULL DEFAULT '',
            owner_name TEXT NOT NULL DEFAULT '',
            owner_contact TEXT NOT NULL DEFAULT '',
            owner_reference TEXT NOT NULL DEFAULT '',
            issue_reported TEXT NOT NULL DEFAULT '',
            accessories TEXT NOT NULL DEFAULT '',
            intake_notes TEXT NOT NULL DEFAULT '',
            authorization_received INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'RECEIVED',
            grade TEXT NOT NULL DEFAULT 'UNASSESSED',
            assigned_to TEXT NOT NULL DEFAULT '',
            estimated_price REAL,
            purchase_offer REAL,
            target_resale_price REAL,
            labor_estimate REAL,
            parts_estimate REAL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            created_by TEXT NOT NULL DEFAULT ''
        );
        CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status);
        CREATE INDEX IF NOT EXISTS idx_tickets_imei1 ON tickets(imei1);
        CREATE INDEX IF NOT EXISTS idx_tickets_imei2 ON tickets(imei2);
        CREATE INDEX IF NOT EXISTS idx_tickets_serial ON tickets(serial);
        CREATE TABLE IF NOT EXISTS checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
            code TEXT NOT NULL,
            label TEXT NOT NULL,
            category TEXT NOT NULL,
            result TEXT NOT NULL DEFAULT 'NOT_TESTED',
            note TEXT NOT NULL DEFAULT '',
            tested_at TEXT,
            operator TEXT NOT NULL DEFAULT '',
            automated INTEGER NOT NULL DEFAULT 0,
            UNIQUE(ticket_id, code)
        );
        CREATE TABLE IF NOT EXISTS attachments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
            path TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            stage TEXT NOT NULL DEFAULT 'INTAKE',
            caption TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            operator TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS work_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
            item_type TEXT NOT NULL,
            description TEXT NOT NULL,
            quantity REAL NOT NULL DEFAULT 1,
            unit_cost REAL NOT NULL DEFAULT 0,
            unit_price REAL NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            operator TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS risk_checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
            provider TEXT NOT NULL,
            check_type TEXT NOT NULL,
            status TEXT NOT NULL,
            reference TEXT NOT NULL DEFAULT '',
            details TEXT NOT NULL DEFAULT '',
            checked_at TEXT NOT NULL,
            operator TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL,
            operator TEXT NOT NULL DEFAULT '',
            event_type TEXT NOT NULL,
            details TEXT NOT NULL DEFAULT ''
        );
        CREATE INDEX IF NOT EXISTS idx_events_ticket ON events(ticket_id, id);
        CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events
        BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END;
        CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
        BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END;
        """)
        self._conn.commit()

    @staticmethod
    def checklist(device_type: str = "phone") -> tuple[ChecklistItem, ...]:
        if str(device_type).casefold() in {"tablet", "ipad"}:
            omit = {"cellular", "sms", "headphone"}
            rows = [row for row in PHONE_CHECKLIST if row[0] not in omit]
        else:
            rows = list(PHONE_CHECKLIST)
        return tuple(ChecklistItem(*row) for row in rows)

    @staticmethod
    def _money(value: Any, label: str) -> float | None:
        if value in (None, ""):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ServiceCenterError(f"{label}: zadej platnou částku.") from exc
        if number < 0 or number > 1_000_000_000:
            raise ServiceCenterError(f"{label}: částka je mimo povolený rozsah.")
        return round(number, 2)

    @staticmethod
    def _clean(value: Any, limit: int = 2000) -> str:
        text = str(value or "").strip()
        if len(text) > limit:
            raise ServiceCenterError(f"Text je příliš dlouhý (maximálně {limit} znaků).")
        return text

    def _event(self, ticket_id: int, operator: str, event_type: str, details: str = "") -> None:
        self._conn.execute(
            "INSERT INTO events(ticket_id,created_at,operator,event_type,details) VALUES(?,?,?,?,?)",
            (ticket_id, utc_now(), self._clean(operator, 120), self._clean(event_type, 80), self._clean(details, 4000)),
        )

    def create_ticket(
        self, *, category: str = "repair", device_type: str = "phone", manufacturer: str = "",
        model: str = "", variant: str = "", serial: str = "", adb_serial: str = "",
        imei1: str = "", imei2: str = "", color: str = "", storage: str = "", os_version: str = "",
        owner_name: str = "", owner_contact: str = "", owner_reference: str = "",
        issue_reported: str = "", accessories: str = "", intake_notes: str = "",
        authorization_received: bool = False, assigned_to: str = "", estimated_price: Any = None,
        purchase_offer: Any = None, target_resale_price: Any = None, labor_estimate: Any = None,
        parts_estimate: Any = None, operator: str = "",
    ) -> str:
        category = self._clean(category, 40).casefold()
        if category not in TICKET_CATEGORIES:
            raise ServiceCenterError("Neplatný typ příjmu zařízení.")
        device_type = self._clean(device_type, 40).casefold() or "phone"
        if device_type not in {"phone", "tablet", "laptop", "watch", "other"}:
            raise ServiceCenterError("Neplatný typ zařízení.")
        imei1, imei2 = normalize_imei(imei1), normalize_imei(imei2)
        for label, imei in (("IMEI 1", imei1), ("IMEI 2", imei2)):
            if imei and not is_valid_imei(imei):
                raise ServiceCenterError(f"{label} nemá platný 15místný formát a kontrolní součet.")
        if imei1 and imei2 and imei1 == imei2:
            raise ServiceCenterError("IMEI 1 a IMEI 2 nesmí být stejné.")
        if not any((serial, adb_serial, imei1, imei2)):
            raise ServiceCenterError("Vyplň alespoň sériové číslo, ADB sériové číslo nebo IMEI.")
        now = utc_now()
        ticket_code = f"ACF-{datetime.now(timezone.utc):%y%m%d}-{uuid.uuid4().hex[:6].upper()}"
        fields = (
            ticket_code, category, device_type, self._clean(manufacturer, 120), self._clean(model, 160),
            self._clean(variant, 120), self._clean(serial, 160), self._clean(adb_serial, 160), imei1, imei2,
            self._clean(color, 80), self._clean(storage, 80), self._clean(os_version, 100),
            self._clean(owner_name, 180), self._clean(owner_contact, 180), self._clean(owner_reference, 180),
            self._clean(issue_reported, 4000), self._clean(accessories, 2000), self._clean(intake_notes, 4000),
            1 if authorization_received else 0, "RECEIVED", "UNASSESSED", self._clean(assigned_to, 120),
            self._money(estimated_price, "Odhad ceny"), self._money(purchase_offer, "Výkupní nabídka"),
            self._money(target_resale_price, "Cílová prodejní cena"), self._money(labor_estimate, "Odhad práce"),
            self._money(parts_estimate, "Odhad dílů"), now, now, self._clean(operator, 120),
        )
        with self._conn:
            cur = self._conn.execute("""
                INSERT INTO tickets(ticket_code,category,device_type,manufacturer,model,variant,serial,adb_serial,
                    imei1,imei2,color,storage,os_version,owner_name,owner_contact,owner_reference,issue_reported,
                    accessories,intake_notes,authorization_received,status,grade,assigned_to,estimated_price,
                    purchase_offer,target_resale_price,labor_estimate,parts_estimate,created_at,updated_at,created_by)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, fields)
            ticket_id = int(cur.lastrowid)
            for item in self.checklist(device_type):
                self._conn.execute(
                    "INSERT INTO checks(ticket_id,code,label,category) VALUES(?,?,?,?)",
                    (ticket_id, item.code, item.label, item.category),
                )
            self._event(ticket_id, operator, "TICKET_CREATED", f"Příjem {category}; zařízení {manufacturer} {model}; ticket {ticket_code}")
        return ticket_code

    def _ticket_id(self, ticket_code: str) -> int:
        row = self._conn.execute("SELECT id FROM tickets WHERE ticket_code=?", (ticket_code,)).fetchone()
        if not row:
            raise ServiceCenterError(f"Zakázka {ticket_code} nebyla nalezena.")
        return int(row["id"])

    def get_ticket(self, ticket_code: str) -> dict[str, Any]:
        ticket_id = self._ticket_id(ticket_code)
        row = self._conn.execute("SELECT * FROM tickets WHERE id=?", (ticket_id,)).fetchone()
        result = dict(row)
        result["checks"] = [dict(item) for item in self._conn.execute("SELECT * FROM checks WHERE ticket_id=? ORDER BY category,label", (ticket_id,))]
        result["attachments"] = [dict(item) for item in self._conn.execute("SELECT * FROM attachments WHERE ticket_id=? ORDER BY id", (ticket_id,))]
        result["work_items"] = [dict(item) for item in self._conn.execute("SELECT * FROM work_items WHERE ticket_id=? ORDER BY id", (ticket_id,))]
        result["risk_checks"] = [dict(item) for item in self._conn.execute("SELECT * FROM risk_checks WHERE ticket_id=? ORDER BY id", (ticket_id,))]
        result["events"] = [dict(item) for item in self._conn.execute("SELECT * FROM events WHERE ticket_id=? ORDER BY id", (ticket_id,))]
        return result

    def list_tickets(self, query: str = "", statuses: Iterable[str] | None = None, limit: int = 500) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), 5000))
        sql = "SELECT * FROM tickets WHERE 1=1"
        args: list[Any] = []
        needle = self._clean(query, 200)
        if needle:
            pattern = f"%{needle}%"
            sql += " AND (ticket_code LIKE ? OR manufacturer LIKE ? OR model LIKE ? OR serial LIKE ? OR imei1 LIKE ? OR imei2 LIKE ? OR owner_name LIKE ? OR owner_contact LIKE ?)"
            args.extend([pattern] * 8)
        status_values = tuple(statuses or ())
        if status_values:
            if any(value not in TICKET_STATUSES for value in status_values):
                raise ServiceCenterError("Filtr obsahuje neplatný stav zakázky.")
            sql += f" AND status IN ({','.join('?' for _ in status_values)})"
            args.extend(status_values)
        sql += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        return [dict(row) for row in self._conn.execute(sql, args)]

    def find_duplicate_device(self, imei: str = "", serial: str = "", exclude_ticket: str = "") -> list[dict[str, Any]]:
        imei = normalize_imei(imei)
        clauses, args = [], []
        if imei:
            clauses.append("(imei1=? OR imei2=?)")
            args.extend([imei, imei])
        if serial:
            clauses.append("serial=?")
            args.append(self._clean(serial, 160))
        if not clauses:
            return []
        sql = "SELECT ticket_code,category,manufacturer,model,status,created_at FROM tickets WHERE (" + " OR ".join(clauses) + ")"
        if exclude_ticket:
            sql += " AND ticket_code<>?"
            args.append(exclude_ticket)
        sql += " ORDER BY id DESC"
        return [dict(row) for row in self._conn.execute(sql, args)]

    def update_status(self, ticket_code: str, new_status: str, *, operator: str = "", note: str = "") -> None:
        if new_status not in TICKET_STATUSES:
            raise ServiceCenterError("Neplatný stav zakázky.")
        ticket_id = self._ticket_id(ticket_code)
        row = self._conn.execute("SELECT status FROM tickets WHERE id=?", (ticket_id,)).fetchone()
        old = row["status"]
        if new_status == old:
            return
        if new_status not in _ALLOWED_TRANSITIONS.get(old, set()):
            raise ServiceCenterError(f"Přechod {STATUS_LABELS.get(old, old)} → {STATUS_LABELS[new_status]} není povolen.")
        with self._conn:
            self._conn.execute("UPDATE tickets SET status=?,updated_at=? WHERE id=?", (new_status, utc_now(), ticket_id))
            self._event(ticket_id, operator, "STATUS_CHANGED", f"{old} -> {new_status}. {self._clean(note, 1500)}")

    def assign_ticket(self, ticket_code: str, assigned_to: str, *, operator: str = "") -> None:
        ticket_id = self._ticket_id(ticket_code)
        assigned_to = self._clean(assigned_to, 120)
        with self._conn:
            self._conn.execute("UPDATE tickets SET assigned_to=?,updated_at=? WHERE id=?", (assigned_to, utc_now(), ticket_id))
            self._event(ticket_id, operator, "ASSIGNED", f"Přiřazeno: {assigned_to or 'bez přiřazení'}")

    def set_grade(self, ticket_code: str, grade: str, *, notes: str = "", operator: str = "") -> None:
        grade = str(grade or "").upper()
        if grade not in GRADES:
            raise ServiceCenterError("Neplatná známka. Použij A, B, C, D, F nebo UNASSESSED.")
        ticket_id = self._ticket_id(ticket_code)
        with self._conn:
            self._conn.execute("UPDATE tickets SET grade=?,updated_at=? WHERE id=?", (grade, utc_now(), ticket_id))
            self._event(ticket_id, operator, "GRADE_SET", f"Grade {grade}. {self._clean(notes, 1500)}")

    def record_check(self, ticket_code: str, code: str, result: str, *, note: str = "", operator: str = "", automated: bool = False) -> None:
        if result not in CHECK_RESULTS:
            raise ServiceCenterError("Neplatný výsledek kontroly.")
        ticket_id = self._ticket_id(ticket_code)
        check = self._conn.execute("SELECT label FROM checks WHERE ticket_id=? AND code=?", (ticket_id, code)).fetchone()
        if not check:
            raise ServiceCenterError("Kontrola není součástí checklistu této zakázky.")
        with self._conn:
            self._conn.execute("UPDATE checks SET result=?,note=?,tested_at=?,operator=?,automated=? WHERE ticket_id=? AND code=?",
                (result, self._clean(note, 2000), utc_now(), self._clean(operator, 120), 1 if automated else 0, ticket_id, code))
            self._event(ticket_id, operator, "CHECK_RECORDED", f"{check['label']}: {result}. {self._clean(note, 1000)}")

    def add_note(self, ticket_code: str, note: str, *, operator: str = "") -> None:
        ticket_id = self._ticket_id(ticket_code)
        note = self._clean(note, 4000)
        if not note:
            raise ServiceCenterError("Poznámka je prázdná.")
        with self._conn:
            self._conn.execute("UPDATE tickets SET updated_at=? WHERE id=?", (utc_now(), ticket_id))
            self._event(ticket_id, operator, "NOTE_ADDED", note)

    def add_work_item(self, ticket_code: str, item_type: str, description: str, *, quantity: float = 1,
                      unit_cost: Any = 0, unit_price: Any = 0, operator: str = "") -> int:
        if item_type not in {"PART", "LABOR", "OTHER"}:
            raise ServiceCenterError("Typ položky musí být PART, LABOR nebo OTHER.")
        try:
            quantity = float(quantity)
        except (TypeError, ValueError) as exc:
            raise ServiceCenterError("Množství není platné.") from exc
        if quantity <= 0 or quantity > 100000:
            raise ServiceCenterError("Množství musí být větší než nula.")
        cost = self._money(unit_cost, "Nákupní cena") or 0.0
        price = self._money(unit_price, "Prodejní cena") or 0.0
        ticket_id = self._ticket_id(ticket_code)
        description = self._clean(description, 300)
        if not description:
            raise ServiceCenterError("Popis položky nesmí být prázdný.")
        with self._conn:
            cur = self._conn.execute("INSERT INTO work_items(ticket_id,item_type,description,quantity,unit_cost,unit_price,created_at,operator) VALUES(?,?,?,?,?,?,?,?)",
                (ticket_id, item_type, description, quantity, cost, price, utc_now(), self._clean(operator, 120)))
            self._event(ticket_id, operator, "WORK_ITEM_ADDED", f"{item_type}: {description}; qty={quantity:g}; cost={cost:.2f}; price={price:.2f}")
            return int(cur.lastrowid)

    def record_risk_check(self, ticket_code: str, provider: str, check_type: str, status: str, *, reference: str = "",
                          details: str = "", operator: str = "") -> int:
        if status not in RISK_STATUSES:
            raise ServiceCenterError("Neplatný stav externí kontroly.")
        if status in {"CLEAR", "FLAGGED"} and not provider.strip():
            raise ServiceCenterError("Výsledek CLEAR/FLAGGED musí být přiřazen ke konkrétnímu poskytovateli.")
        ticket_id = self._ticket_id(ticket_code)
        with self._conn:
            cur = self._conn.execute("INSERT INTO risk_checks(ticket_id,provider,check_type,status,reference,details,checked_at,operator) VALUES(?,?,?,?,?,?,?,?)",
                (ticket_id, self._clean(provider, 160), self._clean(check_type, 100), status, self._clean(reference, 200), self._clean(details, 2500), utc_now(), self._clean(operator, 120)))
            self._event(ticket_id, operator, "RISK_CHECK_RECORDED", f"{check_type}: {status}; provider={provider}; ref={reference}")
            return int(cur.lastrowid)

    def add_attachment(self, ticket_code: str, source_path: str | Path, *, stage: str = "INTAKE", caption: str = "", operator: str = "") -> dict[str, Any]:
        source = Path(source_path).expanduser()
        if not source.is_file():
            raise ServiceCenterError("Vybraný soubor neexistuje.")
        if source.suffix.casefold() not in {".jpg", ".jpeg", ".png", ".webp", ".txt", ".log", ".pdf"}:
            raise ServiceCenterError("Povolené přílohy: JPG, PNG, WEBP, TXT, LOG a PDF.")
        if source.stat().st_size > 30 * 1024 * 1024:
            raise ServiceCenterError("Příloha je větší než 30 MB.")
        ticket_id = self._ticket_id(ticket_code)
        content_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        destination_dir = self.attachment_dir / ticket_code
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / f"{uuid.uuid4().hex[:10]}_{source.name[:100]}"
        shutil.copy2(source, destination)
        with self._conn:
            cur = self._conn.execute("INSERT INTO attachments(ticket_id,path,sha256,stage,caption,created_at,operator) VALUES(?,?,?,?,?,?,?)",
                (ticket_id, str(destination), content_hash, self._clean(stage, 40).upper(), self._clean(caption, 1000), utc_now(), self._clean(operator, 120)))
            self._event(ticket_id, operator, "ATTACHMENT_ADDED", f"{stage}: {source.name}; sha256={content_hash}")
        return {"id": int(cur.lastrowid), "path": str(destination), "sha256": content_hash, "stage": stage.upper()}

    def dashboard(self) -> dict[str, int]:
        rows = self._conn.execute("SELECT status,COUNT(*) AS total FROM tickets GROUP BY status").fetchall()
        counts = {status: 0 for status in TICKET_STATUSES}
        counts.update({row["status"]: int(row["total"]) for row in rows})
        counts["OPEN"] = sum(value for key, value in counts.items() if key not in {"DELIVERED", "REJECTED", "CANCELLED", "OPEN"})
        counts["TOTAL"] = sum(value for key, value in counts.items() if key not in {"OPEN", "TOTAL"})
        return counts

    def export_html(self, ticket_code: str, output_path: str | Path) -> Path:
        ticket = self.get_ticket(ticket_code)
        rows = []
        for check in ticket["checks"]:
            rows.append(f"<tr><td>{html.escape(check['category'])}</td><td>{html.escape(check['label'])}</td><td>{html.escape(check['result'])}</td><td>{html.escape(check['note'])}</td></tr>")
        risk_rows = []
        for item in ticket["risk_checks"]:
            risk_rows.append(f"<tr><td>{html.escape(item['provider'])}</td><td>{html.escape(item['check_type'])}</td><td>{html.escape(item['status'])}</td><td>{html.escape(item['checked_at'])}</td><td>{html.escape(item['reference'])}</td></tr>")
        work_rows = []
        for item in ticket["work_items"]:
            work_rows.append(f"<tr><td>{html.escape(item['item_type'])}</td><td>{html.escape(item['description'])}</td><td>{item['quantity']:g}</td><td>{item['unit_cost']:.2f}</td><td>{item['unit_price']:.2f}</td></tr>")
        event_rows = []
        for event in ticket["events"]:
            event_rows.append(f"<tr><td>{html.escape(event['created_at'])}</td><td>{html.escape(event['operator'])}</td><td>{html.escape(event['event_type'])}</td><td>{html.escape(event['details'])}</td></tr>")
        def val(key: str) -> str:
            value = ticket.get(key)
            if value is None or value == "":
                return "—"
            return html.escape(str(value))
        doc = f"""<!doctype html><html lang='cs'><meta charset='utf-8'><title>ACID FLASH {html.escape(ticket_code)}</title>
        <style>body{{font:14px Segoe UI,Arial;margin:32px;color:#17212b}}h1{{color:#187d78}}h2{{margin-top:28px}}table{{border-collapse:collapse;width:100%;margin:12px 0}}td,th{{border:1px solid #ccd5dc;padding:7px;text-align:left}}th{{background:#edf4f6}}.meta{{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}}.box{{padding:10px;background:#f3f7f8;border-radius:6px}}.notice{{margin-top:26px;padding:12px;background:#fff6dd}}@media print{{body{{margin:10mm}}}}</style>
        <h1>ACID FLASH · Protokol zařízení</h1><p><b>Zakázka:</b> {val('ticket_code')} &nbsp; <b>Vytvořeno:</b> {val('created_at')}</p>
        <div class='meta'>
        <div class='box'><b>Zařízení</b><br>{val('manufacturer')} {val('model')}<br>{val('variant')}</div>
        <div class='box'><b>Identifikace</b><br>Serial: {val('serial')}<br>IMEI 1: {val('imei1')}<br>IMEI 2: {val('imei2')}</div>
        <div class='box'><b>Zakázka</b><br>{val('category')} · {STATUS_LABELS.get(ticket['status'], ticket['status'])}<br>Grade: {val('grade')}<br>Technik: {val('assigned_to')}</div>
        </div>
        <h2>Příjem a stav</h2><p><b>Popis závady / účel:</b> {val('issue_reported')}</p><p><b>Příslušenství:</b> {val('accessories')}</p><p><b>Poznámky:</b> {val('intake_notes')}</p>
        <p><b>Majitel / zákazník:</b> {val('owner_name')} &nbsp; <b>Kontakt:</b> {val('owner_contact')}</p>
        <h2>Kontrolní seznam</h2><table><tr><th>Oblast</th><th>Kontrola</th><th>Výsledek</th><th>Poznámka</th></tr>{''.join(rows)}</table>
        <h2>Externí kontroly statusu</h2><table><tr><th>Poskytovatel</th><th>Kontrola</th><th>Výsledek</th><th>Datum</th><th>Reference</th></tr>{''.join(risk_rows)}</table>
        <h2>Práce a díly</h2><table><tr><th>Typ</th><th>Popis</th><th>Množství</th><th>Náklad/jedn.</th><th>Cena/jedn.</th></tr>{''.join(work_rows)}</table>
        <h2>Auditní historie</h2><table><tr><th>Datum</th><th>Operátor</th><th>Událost</th><th>Detaily</th></tr>{''.join(event_rows)}</table>
        <div class='notice'><b>Důležité:</b> Tento dokument je interní inspekční protokol ACID FLASH. Není nezávislou certifikací, potvrzením čistého IMEI ani certifikátem bezpečného vymazání dat. Externí status je platný pouze v rozsahu uvedeného poskytovatele, reference a času kontroly.</div>
        </html>"""
        output = Path(output_path).expanduser()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(doc, encoding="utf-8")
        self._event(self._ticket_id(ticket_code), "system", "REPORT_EXPORTED", str(output))
        self._conn.commit()
        return output
