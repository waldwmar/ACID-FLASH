"""Timestamp-aware comparison of read-only Android Batterystats snapshots.

The analyzer reports battery percentage points only. It deliberately does not
turn Batterystats estimates into claims about physical current or mAh.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from src.core.battery_stats import BatteryStatsReport


class BatteryTrendError(RuntimeError):
    """Battery snapshots cannot be safely loaded or compared."""


@dataclass(frozen=True)
class BatterySample:
    serial: str
    captured_at: datetime
    level_percent: int
    source: str = "memory"
    sha256: str = ""


@dataclass(frozen=True)
class BatteryTrendInterval:
    start_at: datetime
    end_at: datetime
    start_level: int
    end_level: int
    change_percentage_points: int
    hours: float
    change_per_hour: float


@dataclass(frozen=True)
class BatteryTrend:
    serial: str
    samples: tuple[BatterySample, ...]
    intervals: tuple[BatteryTrendInterval, ...]
    elapsed_hours: float
    net_change_percentage_points: int
    average_change_per_hour: float
    warnings: tuple[str, ...]

    def render_text(self) -> str:
        lines = [
            "ACID FLASH | BATTERY TREND",
            "=" * 68,
            f"Zařízení: {self.serial}",
            f"Počet platných snímků: {len(self.samples)}",
            f"Časové rozpětí: {self.elapsed_hours:.2f} h",
            f"Změna úrovně: {self.net_change_percentage_points:+d} procentních bodů",
            f"Průměrná změna: {self.average_change_per_hour:+.2f} p. b./h",
            "",
            "ČASOVÁ OSA:",
        ]
        for sample in self.samples:
            lines.append(f"{sample.captured_at.isoformat(timespec='seconds')}  |  {sample.level_percent:3d} %  |  {sample.source}")
        lines.extend(["", "MEZI SNÍMKY:"])
        for item in self.intervals:
            lines.append(
                f"{item.start_at.isoformat(timespec='minutes')} → {item.end_at.isoformat(timespec='minutes')}: "
                f"{item.change_percentage_points:+d} p. b. za {item.hours:.2f} h ({item.change_per_hour:+.2f} p. b./h)"
            )
        lines.extend([
            "",
            "Poznámka: jde o změnu hlášené úrovně baterie, nikoli o laboratorní měření kapacity, proudu nebo spotřeby v mAh.",
            "Rozdíly mezi firmwarem, zaokrouhlením a aktualizací hlášení baterie mohou ovlivnit výsledky.",
        ])
        if self.warnings:
            lines.extend(["", "UPOZORNĚNÍ:", *[f"• {warning}" for warning in self.warnings]])
        return "\n".join(lines)


class BatteryTrendAnalyzer:
    """Store and compare timestamped checkin captures without mutating a device."""

    SNAPSHOT_SCHEMA = 1
    MAX_SNAPSHOT_BYTES = 64 * 1024 * 1024
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")

    @staticmethod
    def _parse_time(value: str) -> datetime:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except (TypeError, ValueError) as exc:
            raise BatteryTrendError("Čas snímku nemá platný ISO-8601 formát.") from exc
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)

    @classmethod
    def extract_level(cls, raw_output: str) -> int:
        """Read the `lv` (battery-level) checkin row; ignore unrelated rows."""
        found: int | None = None
        try:
            rows = csv.reader((raw_output or "").splitlines())
            for parts in rows:
                if len(parts) < 4:
                    continue
                tokens = [part.strip().strip('"') for part in parts]
                # Current checkin layout: uid, category, record, key, ...
                # Example: 9,0,l,lv,100,98. Older layouts may put `lv` at 2.
                if len(tokens) > 3 and tokens[2] in {"i", "l", "h", "p"}:
                    kind_index = 3
                else:
                    # A few older exporters omit the category column and put
                    # the record key directly after the UID.
                    kind_index = next((index for index in range(1, min(4, len(tokens)))
                                       if tokens[index].casefold() == "lv"), -1)
                if kind_index < 0 or tokens[kind_index].casefold() != "lv":
                    continue
                numeric: list[int] = []
                for token in tokens[kind_index + 1:]:
                    if re.fullmatch(r"-?\d{1,4}", token):
                        numeric.append(int(token))
                if len(numeric) < 2:
                    continue
                candidate = numeric[-1]
                if 0 <= candidate <= 100:
                    found = candidate
        except csv.Error as exc:
            raise BatteryTrendError(f"Checkin CSV nelze přečíst: {exc}") from exc
        if found is None:
            raise BatteryTrendError("Snímek neobsahuje rozpoznatelný Batterystats `lv` záznam s úrovní 0–100 %.")
        return found

    @classmethod
    def sample_from_report(cls, report: BatteryStatsReport, source: str = "memory") -> BatterySample:
        if not isinstance(report, BatteryStatsReport) or report.mode != "checkin":
            raise BatteryTrendError("Trend vyžaduje report Batterystats v režimu checkin.")
        serial = (report.serial or "").strip()
        if not cls.SERIAL_RE.fullmatch(serial):
            raise BatteryTrendError("Snímek obsahuje neplatný identifikátor zařízení.")
        captured = cls._parse_time(report.captured_at)
        level = cls.extract_level(report.raw_output)
        digest = hashlib.sha256(report.raw_output.encode("utf-8", errors="replace")).hexdigest()
        return BatterySample(serial, captured, level, source, digest)

    @classmethod
    def save_snapshot(cls, report: BatteryStatsReport, output_path: str | Path) -> Path:
        sample = cls.sample_from_report(report)
        target = Path(output_path).expanduser().resolve()
        if target.suffix.casefold() != ".json":
            raise BatteryTrendError("Snímek trendu musí mít příponu .json.")
        if not target.parent.is_dir():
            raise BatteryTrendError("Cílová složka neexistuje.")
        payload = {
            "schema": cls.SNAPSHOT_SCHEMA,
            "serial": sample.serial,
            "captured_at": sample.captured_at.isoformat(timespec="seconds"),
            "mode": "checkin",
            "level_percent": sample.level_percent,
            "raw_output": report.raw_output,
            "raw_sha256": sample.sha256,
        }
        encoded = json.dumps(payload, ensure_ascii=False, indent=2)
        if len(encoded.encode("utf-8")) > cls.MAX_SNAPSHOT_BYTES:
            raise BatteryTrendError("Snímek překračuje limit 64 MB.")
        try:
            with target.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(encoded)
                handle.write("\n")
        except FileExistsError as exc:
            raise BatteryTrendError("Cílový soubor už existuje; nebude přepsán.") from exc
        except OSError as exc:
            raise BatteryTrendError(f"Snímek nelze uložit: {exc}") from exc
        return target

    @classmethod
    def load_snapshot(cls, path: str | Path) -> BatterySample:
        source = Path(path).expanduser().resolve()
        if source.suffix.casefold() != ".json" or not source.is_file():
            raise BatteryTrendError(f"Soubor snímku nebyl nalezen nebo nemá příponu JSON: {source}")
        if source.stat().st_size <= 0 or source.stat().st_size > cls.MAX_SNAPSHOT_BYTES:
            raise BatteryTrendError("Snímek je prázdný nebo překračuje limit 64 MB.")
        try:
            payload = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise BatteryTrendError(f"Snímek JSON nelze načíst: {exc}") from exc
        if not isinstance(payload, dict) or payload.get("schema") != cls.SNAPSHOT_SCHEMA:
            raise BatteryTrendError("Nepodporovaná verze formátu Batterystats snapshotu.")
        serial = payload.get("serial")
        raw = payload.get("raw_output")
        if not isinstance(serial, str) or not cls.SERIAL_RE.fullmatch(serial):
            raise BatteryTrendError("Snímek obsahuje neplatný identifikátor zařízení.")
        if payload.get("mode") != "checkin" or not isinstance(raw, str):
            raise BatteryTrendError("Snímek neobsahuje podporovaná checkin data.")
        digest = hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()
        if not isinstance(payload.get("raw_sha256"), str) or digest != payload["raw_sha256"].casefold():
            raise BatteryTrendError("Kontrolní SHA-256 vnitřních Batterystats dat nesouhlasí.")
        actual_level = cls.extract_level(raw)
        stored_level = payload.get("level_percent")
        if isinstance(stored_level, bool) or stored_level != actual_level:
            raise BatteryTrendError("Uložená úroveň baterie neodpovídá původním checkin datům.")
        return BatterySample(serial, cls._parse_time(payload.get("captured_at", "")), actual_level, str(source), digest)

    @classmethod
    def build(cls, samples: Iterable[BatterySample]) -> BatteryTrend:
        try:
            selected = tuple(samples)
        except TypeError as exc:
            raise BatteryTrendError("Sada snímků není platná iterovatelná kolekce.") from exc
        if len(selected) < 2:
            raise BatteryTrendError("Pro výpočet trendu jsou nutné alespoň dva platné snímky.")
        # Validate item types before accessing any attributes. This turns malformed
        # input into a domain error instead of leaking AttributeError to the UI.
        for sample in selected:
            if (not isinstance(sample, BatterySample)
                    or isinstance(sample.level_percent, bool)
                    or not isinstance(sample.level_percent, int)
                    or not 0 <= sample.level_percent <= 100
                    or not isinstance(sample.serial, str)
                    or not cls.SERIAL_RE.fullmatch(sample.serial)
                    or not isinstance(sample.captured_at, datetime)
                    or sample.captured_at.tzinfo is None):
                raise BatteryTrendError("Sada obsahuje neplatný snímek baterie.")
        serials = {sample.serial for sample in selected}
        if len(serials) != 1:
            raise BatteryTrendError("Nelze míchat snímky z různých zařízení. Vyber pouze jeden serial.")
        ordered = tuple(sorted(selected, key=lambda item: item.captured_at))
        unique: list[BatterySample] = []
        for sample in ordered:
            if unique and sample.captured_at == unique[-1].captured_at:
                unique[-1] = sample
            else:
                unique.append(sample)
        if len(unique) < 2:
            raise BatteryTrendError("Snímky nemají alespoň dva různé časy zachycení.")
        intervals: list[BatteryTrendInterval] = []
        for before, after in zip(unique, unique[1:]):
            hours = (after.captured_at - before.captured_at).total_seconds() / 3600.0
            if hours <= 0:
                continue
            change = after.level_percent - before.level_percent
            intervals.append(BatteryTrendInterval(
                before.captured_at, after.captured_at,
                before.level_percent, after.level_percent,
                change, hours, change / hours,
            ))
        if not intervals:
            raise BatteryTrendError("Mezi snímky není kladný časový rozdíl.")
        elapsed = (unique[-1].captured_at - unique[0].captured_at).total_seconds() / 3600.0
        net = unique[-1].level_percent - unique[0].level_percent
        return BatteryTrend(
            serial=next(iter(serials)), samples=tuple(unique), intervals=tuple(intervals),
            elapsed_hours=elapsed, net_change_percentage_points=net,
            average_change_per_hour=(net / elapsed) if elapsed else 0.0,
            warnings=("Výsledek závisí na časech zachycení; ručně změněné systémové hodiny mohou trend zkreslit.",),
        )

    @classmethod
    def build_from_files(cls, paths: Iterable[str | Path]) -> BatteryTrend:
        return cls.build(cls.load_snapshot(path) for path in paths)

    @staticmethod
    def export_csv(trend: BatteryTrend, output_path: str | Path) -> Path:
        target = Path(output_path).expanduser().resolve()
        if target.suffix.casefold() != ".csv":
            raise BatteryTrendError("Export trendu musí mít příponu .csv.")
        if not target.parent.is_dir():
            raise BatteryTrendError("Cílová složka neexistuje.")
        try:
            with target.open("x", encoding="utf-8-sig", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(("serial", "captured_at_utc", "battery_level_percent", "source", "raw_sha256"))
                for sample in trend.samples:
                    writer.writerow((sample.serial, sample.captured_at.isoformat(), sample.level_percent, sample.source, sample.sha256))
        except FileExistsError as exc:
            raise BatteryTrendError("Cílový soubor už existuje; nebude přepsán.") from exc
        except OSError as exc:
            raise BatteryTrendError(f"Trend nelze exportovat: {exc}") from exc
        return target
