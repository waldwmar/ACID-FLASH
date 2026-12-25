import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.android_diagnostics import AndroidDiagnostics, AndroidDiagnosticsError


class AndroidDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock()
        self.runner.return_value = subprocess.CompletedProcess([], 0, "06-01 10:00:00.000  123  456 I TestTag: hello\n", "")
        self.diag = AndroidDiagnostics("adb-test", self.runner)

    def test_device_security_inspection_reads_boot_properties_and_owner_status(self):
        self.runner.side_effect = [
            subprocess.CompletedProcess([], 0,
                "[ro.product.model]: [Pixel]\n[ro.build.version.release]: [14]\n[ro.boot.verifiedbootstate]: [green]\n[ro.boot.flash.locked]: [1]", ""),
            subprocess.CompletedProcess([], 0,
                "Device Owner: ComponentInfo{com.example.dpc/.AdminReceiver}\nProfile Owner: none\nUnrelated setting: hidden", ""),
        ]
        output = self.diag.inspect_device_security("SERIAL-1")
        self.assertIn("Verified Boot state: green", output)
        self.assertIn("Device Owner:", output)
        self.assertNotIn("Unrelated setting", output)
        self.assertEqual(self.runner.call_args_list[0].args[0], ["adb-test", "-s", "SERIAL-1", "shell", "getprop"])
        self.assertEqual(self.runner.call_args_list[1].args[0], ["adb-test", "-s", "SERIAL-1", "shell", "dumpsys", "device_policy"])

    def test_device_security_rejects_bad_serial_before_commands(self):
        with self.assertRaises(AndroidDiagnosticsError):
            self.diag.inspect_device_security("bad serial")
        self.runner.assert_not_called()

    def test_appops_inspection_is_read_only_and_serial_scoped(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "CAMERA: allow\nRECORD_AUDIO: deny", "")
        output = self.diag.inspect_package_appops("SERIAL-1", "com.example.app")
        self.assertIn("CAMERA: allow", output)
        self.assertEqual(self.runner.call_args.args[0], [
            "adb-test", "-s", "SERIAL-1", "shell", "cmd", "appops", "get", "com.example.app"
        ])

    def test_appops_rejects_invalid_package_and_reports_unsupported_command(self):
        with self.assertRaises(AndroidDiagnosticsError):
            self.diag.inspect_package_appops("SERIAL-1", "com.example;id")
        self.runner.assert_not_called()
        self.runner.return_value = subprocess.CompletedProcess([], 1, "", "Unknown command: appops")
        with self.assertRaises(AndroidDiagnosticsError):
            self.diag.inspect_package_appops("SERIAL-1", "com.example.app")

    def test_logcat_is_serial_scoped_and_bounded(self):
        result = self.diag.read_logcat("SERIAL-1", lines=300, minimum_priority="W")
        self.assertIn("hello", result)
        self.assertEqual(self.runner.call_args.args[0], [
            "adb-test", "-s", "SERIAL-1", "logcat", "-d", "-t", "300", "-v", "threadtime", "*:W"
        ])

    def test_logcat_filters_tag_and_message(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0,
            "I Alpha: match one\nE Beta: match two\n", "")
        result = self.diag.read_logcat("SERIAL", tag_filter="Beta", text_filter="two")
        self.assertEqual(result, "E Beta: match two")

    def test_logcat_rejects_invalid_serial_and_line_limit(self):
        with self.assertRaises(AndroidDiagnosticsError):
            self.diag.read_logcat("bad serial")
        with self.assertRaises(AndroidDiagnosticsError):
            self.diag.read_logcat("SERIAL", lines=10001)
        self.runner.assert_not_called()

    def test_logcat_rejects_unknown_priority(self):
        with self.assertRaises(AndroidDiagnosticsError):
            self.diag.read_logcat("SERIAL", minimum_priority="X")
        self.runner.assert_not_called()

    def test_bugreport_never_overwrites(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "report.zip"
            target.write_bytes(b"existing")
            with self.assertRaises(AndroidDiagnosticsError):
                self.diag.collect_bugreport("SERIAL", target)
        self.runner.assert_not_called()

    def test_bugreport_requires_zip_and_existing_parent(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(AndroidDiagnosticsError):
                self.diag.collect_bugreport("SERIAL", Path(temp) / "report.txt")
            with self.assertRaises(AndroidDiagnosticsError):
                self.diag.collect_bugreport("SERIAL", Path(temp) / "missing" / "report.zip")
        self.runner.assert_not_called()

    def test_bugreport_runs_scoped_command_and_checks_file(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "report.zip"
            def run(args, **kwargs):
                target.write_bytes(b"zip-data")
                return subprocess.CompletedProcess(args, 0, "done", "")
            self.diag._runner = run
            result = self.diag.collect_bugreport("SERIAL", target)
            self.assertEqual(result, target.resolve())

    def test_screenshot_saves_valid_png_and_uses_selected_serial(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "screen.png"
            self.runner.return_value = subprocess.CompletedProcess([], 0, b"\x89PNG\r\n\x1a\ncontent", b"")
            result = self.diag.capture_screenshot("SERIAL", target)
            self.assertEqual(result, target.resolve())
            self.assertTrue(target.read_bytes().startswith(b"\x89PNG"))
            self.assertEqual(self.runner.call_args.args[0], ["adb-test", "-s", "SERIAL", "exec-out", "screencap", "-p"])

    def test_screenshot_refuses_overwrite_and_invalid_png(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "screen.png"
            target.write_bytes(b"old")
            with self.assertRaises(AndroidDiagnosticsError):
                self.diag.capture_screenshot("SERIAL", target)
            target.unlink()
            self.runner.return_value = subprocess.CompletedProcess([], 0, b"not png", b"")
            with self.assertRaises(AndroidDiagnosticsError):
                self.diag.capture_screenshot("SERIAL", target)
            self.assertFalse(target.exists())

    def test_package_permission_inspection_validates_package(self):
        with self.assertRaises(AndroidDiagnosticsError):
            self.diag.inspect_package_permissions("SERIAL", "bad;command")
        self.runner.assert_not_called()

    def test_package_permission_inspection_uses_dumpsys(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0,
            "Package [x]\n  requested permissions:\n    android.permission.CAMERA\n", "")
        result = self.diag.inspect_package_permissions("SERIAL", "com.example.app")
        self.assertIn("android.permission.CAMERA", result)
        self.assertEqual(self.runner.call_args.args[0], [
            "adb-test", "-s", "SERIAL", "shell", "dumpsys", "package", "com.example.app"
        ])

    def test_screen_record_captures_valid_mp4_and_cleans_remote_file(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "capture.mp4"
            def run(args, **kwargs):
                if args[3:5] == ["shell", "screenrecord"]:
                    return subprocess.CompletedProcess(args, 0, "recorded", "")
                if args[3] == "pull":
                    target.write_bytes(b"\x00\x00\x00\x18ftypisomdata")
                    return subprocess.CompletedProcess(args, 0, "pulled", "")
                return subprocess.CompletedProcess(args, 0, "removed", "")
            self.diag._runner = run
            result = self.diag.capture_screen_record("SERIAL", target, 12)
            self.assertEqual(result, target.resolve())
            self.assertIn(b"ftyp", target.read_bytes())

    def test_screen_record_rejects_bad_duration_extension_and_existing_file(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "capture.mp4"
            with self.assertRaises(AndroidDiagnosticsError):
                self.diag.capture_screen_record("SERIAL", target, 4)
            with self.assertRaises(AndroidDiagnosticsError):
                self.diag.capture_screen_record("SERIAL", Path(temp) / "capture.mov", 10)
            target.write_bytes(b"old")
            with self.assertRaises(AndroidDiagnosticsError):
                self.diag.capture_screen_record("SERIAL", target, 10)
        self.runner.assert_not_called()

    def test_screen_record_rejects_invalid_mp4_and_removes_partial_output(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "capture.mp4"
            def run(args, **kwargs):
                if args[3] == "pull":
                    target.write_bytes(b"not-an-mp4-file")
                return subprocess.CompletedProcess(args, 0, "ok", "")
            self.diag._runner = run
            with self.assertRaisesRegex(AndroidDiagnosticsError, "MP4 hlavičku"):
                self.diag.capture_screen_record("SERIAL", target, 10)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
