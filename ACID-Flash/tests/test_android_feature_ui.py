from __future__ import annotations

import queue
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from src.core.adb_device_watch import ADBTrackedDevice
from src.ui.app import AcidFlashApp


class FakeVariable:
    def __init__(self, value=""):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class FakeWidget:
    def __init__(self):
        self.text = ""
        self.options = {}
        self.alive = True

    def winfo_exists(self):
        return self.alive

    def configure(self, **kwargs):
        self.options.update(kwargs)

    def delete(self, *_args):
        self.text = ""

    def insert(self, _index, value):
        self.text += value


class FakeTree(FakeWidget):
    def __init__(self):
        super().__init__()
        self.rows = {}

    def get_children(self):
        return tuple(self.rows)

    def insert(self, _parent, _index, values=None, iid=None):
        iid = iid or f"row-{len(self.rows) + 1}"
        self.rows[iid] = values
        return iid


class FakeRoot:
    def __init__(self):
        self.after_calls = []
        self.cancelled = []

    def winfo_exists(self):
        return True

    def after(self, delay, callback):
        self.after_calls.append((delay, callback))
        return f"after-{len(self.after_calls)}"

    def after_cancel(self, identifier):
        self.cancelled.append(identifier)


class AndroidFeatureUITests(unittest.TestCase):
    def test_qr_pairing_is_started_in_background(self):
        app = AcidFlashApp.__new__(AcidFlashApp)
        app.background_busy = False
        app.adb_connection_manager = Mock()
        app._start_background_task = Mock(return_value=True)
        AcidFlashApp._adb_qr_pairing(app)
        label, task, callback = app._start_background_task.call_args.args
        self.assertEqual(label, "QR Wireless Pairing")
        task()
        app.adb_connection_manager.start_qr_pairing.assert_called_once_with()
        self.assertEqual(callback.__func__, AcidFlashApp._adb_qr_pairing_done)

    def test_live_device_watch_updates_tree_only_from_ui_queue(self):
        app = AcidFlashApp.__new__(AcidFlashApp)
        app.adb_device_watch = Mock()
        app.adb_device_watch.start.return_value = True
        app.device_watch_queue = queue.Queue()
        app.device_watch_running = False
        app.device_watch_after = None
        app.device_watch_state_var = FakeVariable()
        app.status = FakeVariable()
        app.adb_device_watch_tree = FakeTree()
        app.root = FakeRoot()
        AcidFlashApp._adb_device_watch_start(app)
        on_snapshot = app.adb_device_watch.start.call_args.args[0]
        on_snapshot((ADBTrackedDevice("SERIAL-A", "device", (("model", "Pixel_8"),)),))
        AcidFlashApp._adb_device_watch_poll(app)
        self.assertEqual(list(app.adb_device_watch_tree.rows.values()), [("SERIAL-A", "device", "model=Pixel_8")])
        self.assertEqual(app.root.after_calls[0][0], 250)

    def test_live_device_watch_stop_terminates_tracker_and_cancels_ui_poll(self):
        app = AcidFlashApp.__new__(AcidFlashApp)
        app.adb_device_watch = Mock()
        app.adb_device_watch.stop.return_value = True
        app.device_watch_running = True
        app.device_watch_after = "after-1"
        app.device_watch_state_var = FakeVariable()
        app.root = FakeRoot()
        AcidFlashApp._adb_device_watch_stop(app)
        app.adb_device_watch.stop.assert_called_once_with(timeout=2.0)
        self.assertEqual(app.root.cancelled, ["after-1"])
        self.assertFalse(app.device_watch_running)

    def test_perfetto_record_uses_selected_serial_duration_categories_and_background(self):
        app = AcidFlashApp.__new__(AcidFlashApp)
        app._management_serial = Mock(return_value="SERIAL-A")
        app.adb_connection_target = FakeVariable("SERIAL-A")
        app.perfetto_duration_var = FakeVariable("20")
        app.perfetto_categories_var = FakeVariable("sched,gfx,wm")
        app.perfetto_recorder = Mock()
        app._start_background_task = Mock(return_value=True)
        target = Path(tempfile.gettempdir()) / "acidflash-ui-test.pftrace"
        target.unlink(missing_ok=True)
        with patch("src.ui.app.filedialog.asksaveasfilename", return_value=str(target)), patch(
            "src.ui.app.messagebox.askyesno", return_value=True
        ):
            AcidFlashApp._perfetto_record(app)
        label, task, _callback = app._start_background_task.call_args.args
        self.assertEqual(label, "Perfetto System Trace")
        task()
        app.perfetto_recorder.record.assert_called_once_with("SERIAL-A", str(target), 20, ("sched", "gfx", "wm"))

    def test_perfetto_result_is_rendered_in_its_own_output_panel(self):
        from types import SimpleNamespace

        app = AcidFlashApp.__new__(AcidFlashApp)
        app.perfetto_output = FakeWidget()
        app.status = FakeVariable()
        result = SimpleNamespace(
            output_path=Path("trace.pftrace"), serial="SERIAL-A", duration_seconds=20,
            size_bytes=1234, sha256="abc123", cleanup_warning="",
        )
        with patch("src.ui.app.messagebox.showinfo"):
            AcidFlashApp._perfetto_record_done(app, result, None)
        self.assertIn("trace.pftrace", app.perfetto_output.text)
        self.assertIn("abc123", app.perfetto_output.text)

    def test_battery_stats_capture_uses_package_only_for_charged_mode(self):
        app = AcidFlashApp.__new__(AcidFlashApp)
        app._management_serial = Mock(return_value="SERIAL-A")
        app.adb_connection_target = FakeVariable("SERIAL-A")
        app.battery_stats_mode_var = FakeVariable("charged")
        app.battery_stats_package_var = FakeVariable("com.example.app")
        app.battery_stats_manager = Mock()
        app._start_background_task = Mock(return_value=True)
        AcidFlashApp._battery_stats_capture(app)
        label, task, _callback = app._start_background_task.call_args.args
        self.assertEqual(label, "Načtení Batterystats")
        task()
        app.battery_stats_manager.capture.assert_called_once_with("SERIAL-A", mode="charged", package="com.example.app")


if __name__ == "__main__":
    unittest.main()
