from __future__ import annotations

import io
import subprocess
import threading
import time
import unittest
from unittest.mock import Mock

from src.core.logcat_stream import AndroidLogcatMonitor, AndroidLogcatStreamError


class FakeProcess:
    def __init__(self, lines=(), block=False, exit_code=0):
        self.stdout = io.StringIO("".join(f"{line}\n" for line in lines))
        self.returncode = None
        self._exit_code = exit_code
        self.terminated = False
        self.block = block
        self._release = threading.Event()
        if not block:
            self._release.set()

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        if not self._release.wait(timeout):
            raise subprocess.TimeoutExpired("adb", timeout)
        if self.returncode is None:
            self.returncode = self._exit_code
        return self.returncode

    def terminate(self):
        self.terminated = True
        self.returncode = -15
        self._release.set()

    def kill(self):
        self.returncode = -9
        self._release.set()


class LogcatStreamTests(unittest.TestCase):
    def test_command_is_scoped_to_selected_serial_and_priority(self):
        process = FakeProcess(["I/ActivityTaskManager: started"])
        popen = Mock(return_value=process)
        monitor = AndroidLogcatMonitor("adb-test", popen=popen)

        command = monitor.start("SERIAL-1", minimum_priority="W")
        self.assertEqual(command, ("adb-test", "-s", "SERIAL-1", "logcat", "-v", "threadtime", "*:W"))
        args, kwargs = popen.call_args
        self.assertEqual(args[0], list(command))
        self.assertEqual(kwargs["stdout"], subprocess.PIPE)
        self.assertEqual(kwargs["stderr"], subprocess.STDOUT)
        self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
        self.assertTrue(kwargs["text"])
        self.assertFalse(monitor.running)

    def test_filters_are_applied_locally(self):
        process = FakeProcess([
            "I/ActivityTaskManager: activity resumed",
            "E/AndroidRuntime: FATAL EXCEPTION",
            "E/OtherTag: FATAL EXCEPTION in unrelated component",
        ])
        monitor = AndroidLogcatMonitor("adb-test", popen=lambda *_a, **_kw: process)
        monitor.start("SERIAL", tag_filter="AndroidRuntime", text_filter="FATAL")

        rows, dropped = self._drain_after_thread(monitor)
        self.assertEqual(rows, ["E/AndroidRuntime: FATAL EXCEPTION"])
        self.assertEqual(dropped, 0)

    def test_invalid_serial_priority_and_filter_lengths_are_rejected_before_spawn(self):
        popen = Mock()
        monitor = AndroidLogcatMonitor("adb-test", popen=popen)
        for args in (
            ("bad serial", "V", "", ""),
            ("SERIAL", "X", "", ""),
            ("SERIAL", "V", "x" * 129, ""),
            ("SERIAL", "V", "", "x" * 513),
        ):
            with self.subTest(args=args), self.assertRaises(AndroidLogcatStreamError):
                monitor.start(*args)
        popen.assert_not_called()

    def test_missing_adb_is_rejected(self):
        monitor = AndroidLogcatMonitor(None)
        with self.assertRaisesRegex(AndroidLogcatStreamError, "ADB nebylo nalezeno"):
            monitor.start("SERIAL")

    def test_duplicate_start_is_rejected(self):
        process = FakeProcess(block=True)
        monitor = AndroidLogcatMonitor("adb-test", popen=lambda *_a, **_kw: process)
        monitor.start("SERIAL")
        try:
            with self.assertRaisesRegex(AndroidLogcatStreamError, "už běží"):
                monitor.start("SERIAL")
        finally:
            monitor.stop()

    def test_bounded_buffer_drops_oldest_lines_and_reports_count(self):
        process = FakeProcess([f"line-{i}" for i in range(15)])
        monitor = AndroidLogcatMonitor("adb-test", popen=lambda *_a, **_kw: process, max_buffer_lines=10)
        monitor.start("SERIAL")
        rows, dropped = self._drain_after_thread(monitor, limit=20)
        self.assertEqual(rows, [f"line-{i}" for i in range(5, 15)])
        self.assertEqual(dropped, 5)

    def test_stop_terminates_running_process_without_waiting(self):
        process = FakeProcess(block=True)
        monitor = AndroidLogcatMonitor("adb-test", popen=lambda *_a, **_kw: process)
        monitor.start("SERIAL")
        self.assertTrue(monitor.running)
        self.assertTrue(monitor.stop())
        self.assertTrue(process.terminated)
        self.assertFalse(monitor.stop())

    def test_spawn_failure_is_reported(self):
        def fail(*_args, **_kwargs):
            raise OSError("adb missing")
        monitor = AndroidLogcatMonitor("adb-test", popen=fail)
        with self.assertRaisesRegex(AndroidLogcatStreamError, "adb missing"):
            monitor.start("SERIAL")

    @staticmethod
    def _drain_after_thread(monitor, limit=250):
        deadline = time.monotonic() + 2
        while monitor.running and time.monotonic() < deadline:
            time.sleep(0.01)
        thread = monitor._thread
        if thread:
            thread.join(timeout=0.2)
        return monitor.drain(limit)


if __name__ == "__main__":
    unittest.main()
