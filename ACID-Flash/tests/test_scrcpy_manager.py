import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call

from src.core.scrcpy_manager import ScrcpyError, ScrcpyLaunchOptions, ScrcpyManager


class FakeProcess:
    def __init__(self, pid=1234, running=True):
        self.pid = pid
        self.running = running
        self.terminated = False
        self.killed = False
        self.wait_calls = []

    def poll(self):
        return None if self.running else 0

    def terminate(self):
        self.terminated = True
        self.running = False

    def kill(self):
        self.killed = True
        self.running = False

    def wait(self, timeout=None):
        self.wait_calls.append(timeout)
        return 0


class ScrcpyManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.exe = Path(self.temp.name) / "scrcpy.exe"
        self.exe.write_bytes(b"test executable")
        self.popen = Mock(return_value=FakeProcess())
        self.run = Mock(return_value=subprocess.CompletedProcess([], 0, "scrcpy 5.1", ""))
        self.manager = ScrcpyManager(self.exe, run=self.run, popen=self.popen)

    def tearDown(self):
        self.manager.stop()
        self.temp.cleanup()

    def test_version_uses_selected_executable(self):
        self.assertIn("5.1", self.manager.version())
        self.assertEqual(self.run.call_args.args[0], [str(self.exe.resolve()), "--version"])

    def test_builds_serial_scoped_command(self):
        options = ScrcpyLaunchOptions(max_size=1280, max_fps=30, video_bit_rate="4M")
        cmd = self.manager.command("ABC123", options)
        self.assertEqual(cmd[1:3], ["--serial", "ABC123"])
        self.assertIn("--max-size", cmd)
        self.assertIn("1280", cmd)

    def test_optional_audio_screen_off_and_recording(self):
        record = Path(self.temp.name) / "screen.mp4"
        options = ScrcpyLaunchOptions(audio=False, turn_screen_off=True, record_path=str(record))
        cmd = self.manager.command("ABC123", options)
        self.assertIn("--no-audio", cmd)
        self.assertIn("--turn-screen-off", cmd)
        self.assertEqual(cmd[-2:], ["--record", str(record.resolve())])

    def test_rejects_shell_injection_in_serial(self):
        with self.assertRaises(ScrcpyError):
            self.manager.command("ABC123 & erase C:\\\\", ScrcpyLaunchOptions())
        self.popen.assert_not_called()

    def test_rejects_invalid_size_fps_bitrate_and_codec(self):
        for options in (
            ScrcpyLaunchOptions(max_size=100),
            ScrcpyLaunchOptions(max_fps=999),
            ScrcpyLaunchOptions(video_bit_rate="8M & whoami"),
            ScrcpyLaunchOptions(video_codec="unknown"),
        ):
            with self.subTest(options=options), self.assertRaises(ScrcpyError):
                self.manager.command("ABC123", options)

    def test_requires_existing_executable(self):
        self.manager.set_executable(Path(self.temp.name) / "missing.exe")
        with self.assertRaises(ScrcpyError):
            self.manager.command("ABC123", ScrcpyLaunchOptions())

    def test_start_passes_target_serial_and_returns_pid(self):
        pid = self.manager.start("ABC123", ScrcpyLaunchOptions())
        self.assertEqual(pid, 1234)
        self.assertEqual(self.popen.call_args.args[0][1:3], ["--serial", "ABC123"])
        self.assertEqual(self.manager.active_serial, "ABC123")

    def test_start_refuses_second_managed_process(self):
        self.manager.start("ABC123", ScrcpyLaunchOptions())
        with self.assertRaises(ScrcpyError):
            self.manager.start("XYZ", ScrcpyLaunchOptions())
        self.assertEqual(self.popen.call_count, 1)

    def test_stop_only_terminates_managed_process(self):
        process = self.popen.return_value
        self.manager.start("ABC123", ScrcpyLaunchOptions())
        self.assertTrue(self.manager.stop())
        self.assertTrue(process.terminated)
        self.assertEqual(self.manager.active_serial, None)
        self.assertFalse(self.manager.stop())

    def test_stop_kills_only_after_timeout(self):
        process = self.popen.return_value
        process.wait = Mock(side_effect=[subprocess.TimeoutExpired("scrcpy", 5), 0])
        self.manager.start("ABC123", ScrcpyLaunchOptions())
        self.assertTrue(self.manager.stop())
        self.assertTrue(process.terminated)
        self.assertTrue(process.killed)
        self.assertEqual(process.wait.call_count, 2)

    def test_stopped_process_is_reaped_on_next_launch(self):
        process = self.popen.return_value
        self.manager.start("ABC123", ScrcpyLaunchOptions())
        process.running = False
        self.popen.return_value = FakeProcess(pid=5678)
        self.assertEqual(self.manager.start("XYZ", ScrcpyLaunchOptions()), 5678)

    def test_invalid_record_extension_rejected(self):
        path = Path(self.temp.name) / "record.exe"
        with self.assertRaises(ScrcpyError):
            self.manager.command("ABC123", ScrcpyLaunchOptions(record_path=str(path)))


if __name__ == "__main__":
    unittest.main()
