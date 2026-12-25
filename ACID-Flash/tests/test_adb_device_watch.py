import unittest
import queue

from src.core.adb_device_watch import (
    ADBDeviceWatchError,
    ADBTrackedDevice,
    ADBDeviceWatch,
    parse_device_snapshot,
)


class ADBDeviceWatchTests(unittest.TestCase):
    def test_parses_multiple_device_states_and_details(self):
        output = """List of devices attached
R5CT123ABC device product:a52 model:SM_A525F transport_id:2
192.168.1.25:42123 offline product:panther model:Pixel_7
emulator-5554 unauthorized
"""
        devices = parse_device_snapshot(output)
        self.assertEqual(
            [(item.serial, item.state) for item in devices],
            [("R5CT123ABC", "device"), ("192.168.1.25:42123", "offline"), ("emulator-5554", "unauthorized")],
        )
        self.assertEqual(dict(devices[0].details)["model"], "SM_A525F")
        self.assertEqual(dict(devices[0].details)["transport_id"], "2")

    def test_ignores_malformed_rows_and_deduplicates_serials(self):
        output = """List of devices attached
not-a-valid-row
R5CT123ABC device product:a52
R5CT123ABC device product:a52 model:SM_A525F
bad!serial device
"""
        devices = parse_device_snapshot(output)
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0].serial, "R5CT123ABC")

    def test_empty_snapshot_is_a_valid_empty_device_list(self):
        self.assertEqual(parse_device_snapshot("List of devices attached\n\n"), ())

    def test_rejects_non_text_snapshot(self):
        with self.assertRaises(ADBDeviceWatchError):
            parse_device_snapshot(None)

    def test_tracker_streams_snapshots_and_stops_its_child_process(self):
        class FakeStream:
            def __init__(self):
                self.items = queue.Queue()
                for line in (
                    "List of devices attached\n",
                    "SERIAL-A device model:Pixel_8\n",
                    "\n",
                ):
                    self.items.put(line)

            def readline(self):
                return self.items.get(timeout=2)

            def close(self):
                self.items.put("")

        class FakeProcess:
            def __init__(self):
                self.stdout = FakeStream()
                self.code = None
                self.terminated = False

            def poll(self):
                return self.code

            def terminate(self):
                self.terminated = True
                self.code = 0
                self.stdout.close()

            def wait(self, timeout=None):
                self.code = 0
                return 0

            def kill(self):
                self.code = -9
                self.stdout.close()

        process = FakeProcess()
        updates = queue.Queue()
        watch = ADBDeviceWatch("adb-test", popen_factory=lambda *a, **k: process)
        self.assertTrue(watch.start(updates.put))
        snapshot = updates.get(timeout=2)
        self.assertEqual(snapshot[0].serial, "SERIAL-A")
        self.assertTrue(watch.stop(timeout=1))
        self.assertTrue(process.terminated)
        self.assertFalse(watch.running)

    def test_unexpected_clean_stream_exit_notifies_error(self):
        class EndStream:
            def __init__(self):
                self.lines = iter(("List of devices attached\n", "SERIAL-A device\n", "\n", ""))

            def readline(self):
                return next(self.lines)

            def close(self):
                pass

        class EndedProcess:
            def __init__(self):
                self.stdout = EndStream()

            def poll(self):
                return 0

            def terminate(self):
                pass

            def wait(self, timeout=None):
                return 0

            def kill(self):
                pass

        errors = queue.Queue()
        watch = ADBDeviceWatch("adb-test", popen_factory=lambda *a, **k: EndedProcess())
        self.assertTrue(watch.start(lambda _snapshot: None, errors.put))
        message = errors.get(timeout=2)
        self.assertIn("stream ended unexpectedly", message)
        self.assertFalse(watch.running)

    def test_start_rejects_missing_adb_path(self):
        watch = ADBDeviceWatch(None)
        with self.assertRaises(ADBDeviceWatchError):
            watch.start(lambda _snapshot: None)


if __name__ == "__main__":
    unittest.main()
