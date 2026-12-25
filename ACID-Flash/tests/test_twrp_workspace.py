import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock

from src.core.twrp_workspace import TWRPWorkspace, TWRPWorkspaceError


class TWRPWorkspaceTests(unittest.TestCase):
    def test_inspects_twrp_manifest_zip(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "platform_manifest_twrp_aosp-twrp-12.1.zip"
            xml = """<?xml version="1.0"?>
<manifest>
  <default revision="refs/tags/android-12.1.0_r4" remote="aosp" />
  <project path="bootable/recovery" name="platform/bootable/recovery" />
  <project path="build/make" name="platform/build" />
</manifest>
"""
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("default.xml", xml)
            report = TWRPWorkspace.inspect_manifest(path)
            self.assertGreater(report.project_count, 0)
            self.assertIn("android-12.1.0_r4", report.revision)
            self.assertTrue(report.has_recovery_project)

    def test_generates_device_specific_recovery_build_plan(self):
        plan = TWRPWorkspace.build_plan("redmi_note_8", "recovery", "twrp-12.1")
        self.assertIn("repo sync", plan.script)
        self.assertIn("lunch twrp_redmi_note_8-eng", plan.script)
        self.assertIn("mka recoveryimage", plan.script)

    def test_rejects_invalid_codename(self):
        with self.assertRaises(TWRPWorkspaceError):
            TWRPWorkspace.build_plan("redmi; rm -rf /")

    def test_rejects_invalid_build_target(self):
        with self.assertRaises(TWRPWorkspaceError):
            TWRPWorkspace.build_plan("device", "userdata")

    def test_fastboot_layout_inspection_is_read_only(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "SER123 fastboot\n", ""),
            subprocess.CompletedProcess([], 0, "", "partition-size:recovery: 0x1000000\n"),
            subprocess.CompletedProcess([], 0, "", "partition-size:boot: 0x4000000\n"),
            subprocess.CompletedProcess([], 1, "", "partition-size:vendor_boot: not found\n"),
        ])
        report = TWRPWorkspace("fastboot", runner).inspect_fastboot_layout("SER123")
        self.assertEqual(report.present, ("recovery", "boot"))
        self.assertIn("vendor_boot", report.unavailable)
        self.assertEqual(runner.call_count, 4)


if __name__ == "__main__":
    unittest.main()
