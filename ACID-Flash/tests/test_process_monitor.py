import subprocess
import unittest
from unittest.mock import Mock

from src.core.process_monitor import AndroidProcessMonitor, ProcessMonitorError


class ProcessMonitorTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, "USER PID PPID VSZ RSS WCHAN ADDR S NAME\nsystem 123 1 1234 88 0 0 S system_server\nu0_a12 456 1 2345 99 0 0 S com.example.app\n", ""))
        self.monitor = AndroidProcessMonitor("adb-test", self.runner)

    def test_parses_ps_rows(self):
        rows = self.monitor.list_processes("SERIAL")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1].pid, "456")
        self.assertEqual(rows[1].name, "com.example.app")
        self.assertEqual(self.runner.call_args.args[0], ["adb-test", "-s", "SERIAL", "shell", "ps", "-A"])

    def test_process_parser_rejects_limit(self):
        with self.assertRaises(ProcessMonitorError):
            AndroidProcessMonitor.parse_processes("PID NAME\n1 init", 0)

    def test_package_commands_validate_package(self):
        with self.assertRaises(ProcessMonitorError):
            self.monitor.package_details("SERIAL", "com.example;rm")
        with self.assertRaises(ProcessMonitorError):
            self.monitor.package_memory("SERIAL", "bad package")
        self.runner.assert_not_called()

    def test_foreground_activity_extracts_resumed_line(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0,
            "Activities:\n  topResumedActivity=ActivityRecord{abc u0 com.example/.MainActivity t22}\n", "")
        result = self.monitor.foreground_activity("SERIAL")
        self.assertIn("com.example/.MainActivity", result)

    def test_package_details_and_memory_are_serial_scoped(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0,
            "versionCode=123 minSdk=23 targetSdk=35\nversionName=1.2.3\n", "")
        result = self.monitor.package_details("SERIAL", "com.example.app")
        self.assertIn("versionName=1.2.3", result)
        self.assertEqual(self.runner.call_args.args[0], ["adb-test", "-s", "SERIAL", "shell", "dumpsys", "package", "com.example.app"])
        self.runner.return_value = subprocess.CompletedProcess([], 0, "TOTAL PSS: 10000", "")
        self.assertIn("TOTAL PSS", self.monitor.package_memory("SERIAL", "com.example.app"))

    def test_force_stop_supports_any_package_after_explicit_selection(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "", "")
        result = self.monitor.force_stop_package("SERIAL", "com.android.settings", user_id=0)
        self.assertIn("force-stop", result)
        self.assertEqual(self.runner.call_args.args[0], [
            "adb-test", "-s", "SERIAL", "shell", "am", "force-stop", "--user", "0", "com.android.settings"
        ])

    def test_force_stop_rejects_invalid_package_and_user(self):
        with self.assertRaises(ProcessMonitorError):
            self.monitor.force_stop_package("SERIAL", "bad;command")
        with self.assertRaises(ProcessMonitorError):
            self.monitor.force_stop_package("SERIAL", "com.android.settings", user_id=-1)
        self.runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
