from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

from src.core.battery_stats import BatteryStatsReport
from src.core.battery_trends import (
    BatterySample,
    BatteryTrendAnalyzer,
    BatteryTrendError,
)


class BatteryTrendAnalyzerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.analyzer = BatteryTrendAnalyzer()

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def report(serial="SERIAL-A", captured="2026-12-25T10:00:00+00:00", level=90):
        raw = f"9,0,l,lv,100,{level}\n9,0,l,bt,0,1000,1000,1000,1000\n"
        return BatteryStatsReport(
            serial=serial, mode="checkin", package=None, captured_at=captured,
            raw_output=raw, line_count=2, record_counts=(("l", 2),),
        )

    def test_extracts_current_checkin_battery_level_record(self):
        self.assertEqual(self.analyzer.extract_level("9,0,l,lv,100,98\n"), 98)

    def test_extracts_older_battery_level_record_layout(self):
        self.assertEqual(self.analyzer.extract_level("0,lv,100,87\n"), 87)

    def test_snapshot_round_trip_verifies_hash_and_stored_level(self):
        path = self.root / "battery.json"
        self.analyzer.save_snapshot(self.report(level=91), path)
        sample = self.analyzer.load_snapshot(path)
        self.assertEqual(sample.serial, "SERIAL-A")
        self.assertEqual(sample.level_percent, 91)
        self.assertEqual(len(sample.sha256), 64)

    def test_snapshot_detects_modified_raw_data(self):
        path = self.root / "battery.json"
        self.analyzer.save_snapshot(self.report(), path)
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["raw_output"] = payload["raw_output"].replace(",90", ",89")
        path.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaisesRegex(BatteryTrendError, "SHA-256"):
            self.analyzer.load_snapshot(path)

    def test_snapshot_never_overwrites_existing_file(self):
        path = self.root / "battery.json"
        path.write_text("keep", encoding="utf-8")
        with self.assertRaisesRegex(BatteryTrendError, "už existuje"):
            self.analyzer.save_snapshot(self.report(), path)
        self.assertEqual(path.read_text(encoding="utf-8"), "keep")

    def test_build_computes_percentage_point_rate_in_timestamp_order(self):
        start = datetime(2026, 12, 25, 8, tzinfo=timezone.utc)
        samples = (
            BatterySample("SERIAL-A", start + timedelta(hours=2), 80),
            BatterySample("SERIAL-A", start, 100),
            BatterySample("SERIAL-A", start + timedelta(hours=1), 93),
        )
        trend = self.analyzer.build(samples)
        self.assertEqual([x.level_percent for x in trend.samples], [100, 93, 80])
        self.assertEqual(trend.net_change_percentage_points, -20)
        self.assertAlmostEqual(trend.average_change_per_hour, -10.0)
        self.assertEqual(len(trend.intervals), 2)
        self.assertIn("nikoli o laboratorní měření", trend.render_text())

    def test_build_rejects_mixed_serials_and_invalid_items_as_domain_errors(self):
        now = datetime.now(timezone.utc)
        with self.assertRaisesRegex(BatteryTrendError, "různých zařízení"):
            self.analyzer.build((
                BatterySample("SERIAL-A", now, 90),
                BatterySample("SERIAL-B", now + timedelta(hours=1), 80),
            ))
        with self.assertRaises(BatteryTrendError):
            self.analyzer.build((object(), object()))

    def test_build_rejects_boolean_level_and_duplicate_timestamp_only(self):
        now = datetime.now(timezone.utc)
        with self.assertRaises(BatteryTrendError):
            self.analyzer.build((
                BatterySample("SERIAL-A", now, True),
                BatterySample("SERIAL-A", now + timedelta(hours=1), 80),
            ))
        with self.assertRaisesRegex(BatteryTrendError, "různé časy"):
            self.analyzer.build((
                BatterySample("SERIAL-A", now, 90),
                BatterySample("SERIAL-A", now, 80),
            ))

    def test_csv_export_is_exclusive_and_contains_original_samples(self):
        now = datetime.now(timezone.utc)
        trend = self.analyzer.build((
            BatterySample("SERIAL-A", now, 90),
            BatterySample("SERIAL-A", now + timedelta(hours=1), 85),
        ))
        path = self.root / "trend.csv"
        self.analyzer.export_csv(trend, path)
        self.assertIn("battery_level_percent", path.read_text(encoding="utf-8-sig"))
        with self.assertRaisesRegex(BatteryTrendError, "už existuje"):
            self.analyzer.export_csv(trend, path)


if __name__ == "__main__":
    unittest.main()
