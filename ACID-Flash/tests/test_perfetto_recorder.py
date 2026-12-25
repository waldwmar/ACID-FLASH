import subprocess
import tempfile
import unittest
from pathlib import Path

from src.core.perfetto_recorder import (
    PerfettoRecorder,
    PerfettoRecorderError,
)


class FakeResult:
    def __init__(self, stdout="", stderr="", returncode=0):
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode


class PerfettoRecorderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.calls = []

    def tearDown(self):
        self.temp.cleanup()

    def runner(self, argv, **kwargs):
        self.calls.append((argv, kwargs))
        if "command" in argv:
            return FakeResult("/system/bin/perfetto\n")
        if "pull" in argv:
            Path(argv[-1]).write_bytes(b"trace-data")
            return FakeResult("1 file pulled")
        if argv[-3:] == ["shell", "rm", "-f"]:
            return FakeResult()
        return FakeResult("Tracing complete")

    def test_probe_detects_perfetto_binary(self):
        recorder = PerfettoRecorder("adb", runner=self.runner)
        self.assertTrue(recorder.is_available("serial-1"))

    def test_record_is_serial_scoped_bounded_and_pulled(self):
        recorder = PerfettoRecorder("adb", runner=self.runner)
        target = self.root / "trace.pftrace"
        result = recorder.record("serial-1", target, duration_seconds=10, categories=("sched", "gfx"))
        command = next(argv for argv, _ in self.calls if "--time" in argv)
        self.assertEqual(command[:3], ["adb", "-s", "serial-1"])
        self.assertIn("--time", command)
        self.assertIn("10s", command)
        self.assertEqual(result.output_path, target)
        self.assertEqual(target.read_bytes(), b"trace-data")
        self.assertEqual(len(result.sha256), 64)
        self.assertTrue(any("pull" in argv for argv, _ in self.calls))
        self.assertTrue(any("rm" in argv for argv, _ in self.calls))

    def test_rejects_invalid_duration_categories_and_existing_destination(self):
        recorder = PerfettoRecorder("adb", runner=self.runner)
        with self.assertRaises(PerfettoRecorderError):
            recorder.record("serial-1", self.root / "a.pftrace", duration_seconds=0)
        with self.assertRaises(PerfettoRecorderError):
            recorder.record("serial-1", self.root / "b.pftrace", categories=("; reboot",))
        existing = self.root / "exists.pftrace"
        existing.write_bytes(b"keep")
        with self.assertRaises(PerfettoRecorderError):
            recorder.record("serial-1", existing)
        self.assertEqual(existing.read_bytes(), b"keep")

    def test_rejects_invalid_serial(self):
        recorder = PerfettoRecorder("adb", runner=self.runner)
        with self.assertRaises(PerfettoRecorderError):
            recorder.record("bad;serial", self.root / "bad.pftrace")

    def test_pull_failure_still_attempts_remote_cleanup(self):
        def failing_runner(argv, **kwargs):
            self.calls.append(argv)
            if "command" in argv:
                return FakeResult("/system/bin/perfetto")
            if "pull" in argv:
                return FakeResult(stderr="device disconnected", returncode=1)
            return FakeResult()
        recorder = PerfettoRecorder("adb", runner=failing_runner)
        with self.assertRaises(PerfettoRecorderError):
            recorder.record("serial-1", self.root / "broken.pftrace")
        self.assertTrue(any("rm" in argv for argv in self.calls))
        self.assertFalse((self.root / "broken.pftrace").exists())

    def test_timed_out_capture_is_reported(self):
        def timeout_runner(argv, **kwargs):
            if "command" in argv:
                return FakeResult("/system/bin/perfetto")
            if "perfetto" in argv:
                raise subprocess.TimeoutExpired(argv, kwargs.get("timeout"))
            return FakeResult()
        recorder = PerfettoRecorder("adb", runner=timeout_runner)
        with self.assertRaisesRegex(PerfettoRecorderError, "časový limit"):
            recorder.record("serial-1", self.root / "timeout.pftrace", duration_seconds=1)


if __name__ == "__main__":
    unittest.main()
