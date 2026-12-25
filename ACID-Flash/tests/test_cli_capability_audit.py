from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.cli_capability_audit import CLICapabilityAuditor


class CLICapabilityAuditorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.adb = self.root / "adb"
        self.adb.write_text("test executable placeholder", encoding="utf-8")
        self.calls = []

    def tearDown(self):
        self.temp.cleanup()

    def runner(self, argv, **kwargs):
        self.calls.append((argv, kwargs))
        if argv[-1] == "version":
            return subprocess.CompletedProcess(argv, 0, "Android Debug Bridge version 37.0.3\n", "")
        if argv[-1] == "help":
            return subprocess.CompletedProcess(argv, 0, "devices connect pair mdns forward reverse push pull install bugreport", "")
        return subprocess.CompletedProcess(argv, 1, "", "unsupported")

    def test_inspect_only_runs_version_and_help_for_present_executable(self):
        auditor = CLICapabilityAuditor(runner=self.runner, which=lambda _name: None)
        report = auditor.inspect({"adb": self.adb})
        self.assertEqual(report.detected_count, 1)
        self.assertIn("ADB", report.tools[0].name)
        self.assertIn("pair", report.tools[0].capabilities)
        self.assertEqual([call[0][-1] for call in self.calls], ["version", "help"])
        self.assertTrue(all(call[1]["timeout"] <= 8 for call in self.calls))

    def test_missing_tools_are_reported_without_invoking_a_runner(self):
        runner = Mock()
        auditor = CLICapabilityAuditor(runner=runner, which=lambda _name: None)
        report = auditor.inspect({})
        self.assertEqual(report.detected_count, 0)
        self.assertGreaterEqual(len(report.missing_tools), 5)
        runner.assert_not_called()

    def test_capability_detection_matches_multiword_android_cli_help(self):
        from src.core.cli_capability_audit import CLICapabilityAuditor as Auditor
        found = Auditor._capabilities("screen    capture and sdk    install support", Auditor.SPECS[2].markers)
        self.assertEqual(found, ("install", "screen capture", "sdk install"))

    def test_report_contains_read_only_disclaimer(self):
        auditor = CLICapabilityAuditor(runner=self.runner, which=lambda _name: None)
        report = auditor.inspect({"adb": self.adb})
        rendered = report.render_text()
        self.assertIn("Neprovádí instalaci", rendered)
        self.assertIn("konzervativní", rendered)


if __name__ == "__main__":
    unittest.main()
