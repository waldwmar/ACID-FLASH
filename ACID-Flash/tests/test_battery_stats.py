import tempfile
import unittest
from pathlib import Path

from src.core.battery_stats import BatteryStatsManager, BatteryStatsError


class FakeResult:
    def __init__(self, stdout="", stderr="", returncode=0):
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode


class BatteryStatsTests(unittest.TestCase):
    CHECKIN = """9,0,i,vers,37,100
9,0,l,bt,100,98
9,0,uid,1000,12345,com.example.app
9,0,wakelock,1000,12345,example-lock
9,0,job,1000,12345,example-job
"""

    def setUp(self):
        self.calls = []
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def runner(self, argv, **kwargs):
        self.calls.append((argv, kwargs))
        return FakeResult(self.CHECKIN)

    def test_capture_checkin_is_serial_scoped_and_parses_record_types(self):
        manager = BatteryStatsManager("adb", runner=self.runner)
        report = manager.capture("serial-1", mode="checkin")
        argv = self.calls[-1][0]
        self.assertEqual(argv, ["adb", "-s", "serial-1", "shell", "dumpsys", "batterystats", "--checkin"])
        self.assertEqual(report.serial, "serial-1")
        self.assertEqual(dict(report.record_counts)["uid"], 1)
        self.assertEqual(dict(report.record_counts)["wakelock"], 1)
        self.assertIn("--reset", report.render_text())  # Documentation states it is intentionally not exposed.

    def test_capture_charged_requires_and_validates_package(self):
        manager = BatteryStatsManager("adb", runner=self.runner)
        with self.assertRaises(BatteryStatsError):
            manager.capture("serial-1", mode="charged")
        report = manager.capture("serial-1", mode="charged", package="com.example.app")
        self.assertEqual(report.package, "com.example.app")
        self.assertIn("--charged", self.calls[-1][0])
        with self.assertRaises(BatteryStatsError):
            manager.capture("serial-1", mode="charged", package="../not-a-package")

    def test_export_is_exclusive_and_does_not_overwrite(self):
        manager = BatteryStatsManager("adb", runner=self.runner)
        report = manager.capture("serial-1")
        output = self.root / "battery-checkin.csv"
        manager.export(report, output)
        original = output.read_text(encoding="utf-8")
        self.assertIn("9,0,uid,1000", original)
        with self.assertRaises(BatteryStatsError):
            manager.export(report, output)
        self.assertEqual(output.read_text(encoding="utf-8"), original)

    def test_rejects_bad_serial_unknown_mode_and_empty_command_output(self):
        manager = BatteryStatsManager("adb", runner=self.runner)
        with self.assertRaises(BatteryStatsError):
            manager.capture("bad;serial")
        with self.assertRaises(BatteryStatsError):
            manager.capture("serial-1", mode="reset")
        empty = BatteryStatsManager("adb", runner=lambda *_a, **_k: FakeResult(""))
        with self.assertRaises(BatteryStatsError):
            empty.capture("serial-1")

    def test_render_warns_that_statistics_are_estimates(self):
        report = BatteryStatsManager("adb", runner=self.runner).capture("serial-1")
        rendered = report.render_text()
        self.assertIn("orientační", rendered.casefold())
        self.assertIn("nezměnilo", rendered.casefold())


if __name__ == "__main__":
    unittest.main()
