import subprocess
import unittest
from unittest.mock import Mock

from src.core.app_smoke_test import AndroidAppSmokeTester, AppSmokeTestError


class AppSmokeTesterTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.before = "old log line\n"
        self.after = "old log line\nFATAL EXCEPTION: main\nProcess: com.example.app, PID: 123\n"
        def runner(args, **kwargs):
            self.calls.append(args)
            tail = args[1:]
            if tail == ["-s", "SERIAL", "get-state"]:
                return subprocess.CompletedProcess(args, 0, "device", "")
            if tail == ["-s", "SERIAL", "shell", "pm", "path", "com.example.app"]:
                return subprocess.CompletedProcess(args, 0, "package:/data/app/base.apk\n", "")
            if tail == ["-s", "SERIAL", "logcat", "-d", "-t", "2000"]:
                return subprocess.CompletedProcess(args, 0, self.before, "")
            if tail == ["-s", "SERIAL", "shell", "monkey", "-p", "com.example.app", "-c", "android.intent.category.LAUNCHER", "1"]:
                return subprocess.CompletedProcess(args, 0, "Events injected: 1", "")
            if tail == ["-s", "SERIAL", "logcat", "-d", "-t", "3000"]:
                return subprocess.CompletedProcess(args, 0, self.after, "")
            raise AssertionError(args)
        self.runner = Mock(side_effect=runner)
        self.sleeps = []
        self.tester = AndroidAppSmokeTester("adb-test", self.runner, self.sleeps.append, lambda: 10.0)

    def test_crash_is_reported_from_new_log_lines(self):
        report = self.tester.run("SERIAL", "com.example.app", 5)
        self.assertEqual(report.result, "CRASH")
        self.assertFalse(report.passed)
        self.assertEqual(report.new_log_lines, 3)
        self.assertEqual(self.sleeps, [5])

    def test_clean_log_reports_pass(self):
        self.after = "old log line\nActivity resumed\n"
        report = self.tester.run("SERIAL", "com.example.app", 5)
        self.assertTrue(report.passed)

    def test_anr_is_reported(self):
        self.after = "old log line\nANR in com.example.app (com.example.app/.MainActivity)\n"
        report = self.tester.run("SERIAL", "com.example.app", 5)
        self.assertEqual(report.result, "ANR")

    def test_invalid_package_rejected_without_adb(self):
        with self.assertRaises(AppSmokeTestError):
            self.tester.run("SERIAL", "bad;package")
        self.runner.assert_not_called()

    def test_device_must_be_ready(self):
        self.runner.side_effect = [subprocess.CompletedProcess([], 1, "unauthorized", "")]
        with self.assertRaises(AppSmokeTestError):
            self.tester.run("SERIAL", "com.example.app")

    def test_logs_are_read_not_cleared(self):
        self.tester.run("SERIAL", "com.example.app", 5)
        self.assertFalse(any("clear" in command for args in self.calls for command in args))

    def test_duration_is_bounded(self):
        with self.assertRaises(AppSmokeTestError):
            self.tester.run("SERIAL", "com.example.app", 120)


if __name__ == "__main__":
    unittest.main()
