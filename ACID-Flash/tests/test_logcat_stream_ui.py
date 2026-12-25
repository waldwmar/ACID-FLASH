from __future__ import annotations

import unittest
from unittest.mock import Mock

from src.ui.app import AcidFlashApp


class FakeVariable:
    def __init__(self, value=""):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class FakeWidget:
    def __init__(self, text=""):
        self.text = text
        self.options = {}
        self.alive = True

    def configure(self, **kwargs):
        self.options.update(kwargs)

    def winfo_exists(self):
        return self.alive

    def delete(self, *_args):
        self.text = ""

    def insert(self, _index, value):
        self.text += value

    def index(self, _index):
        return f"{self.text.count(chr(10)) + 1}.0"

    def see(self, _index):
        pass


class FakeRoot:
    def __init__(self):
        self.after_calls = []
        self.cancelled = []

    def after(self, delay, callback):
        self.after_calls.append((delay, callback))
        return f"after-{len(self.after_calls)}"

    def after_cancel(self, identifier):
        self.cancelled.append(identifier)


class LogcatStreamUITests(unittest.TestCase):
    def _base_app(self):
        app = AcidFlashApp.__new__(AcidFlashApp)
        app.background_busy = False
        app._android_diag_serial = Mock(return_value="SERIAL-1")
        app.diag_log_lines = FakeVariable("500")
        app.diag_log_level = FakeVariable("W")
        app.diag_log_tag = FakeVariable("AndroidRuntime")
        app.diag_log_text = FakeVariable("FATAL")
        app.android_diagnostics = Mock()
        app.status = FakeVariable()
        app.android_diag_output = FakeWidget()
        app.logcat_monitor = Mock()
        app.logcat_stream_active = False
        app.logcat_stream_after = None
        app.logcat_stream_serial = ""
        app.logcat_pending_serial = ""
        app.logcat_start_button = FakeWidget()
        app.logcat_stop_button = FakeWidget()
        app.logcat_stream_status = FakeWidget()
        app.root = FakeRoot()
        return app

    def test_one_shot_logcat_uses_background_worker(self):
        app = self._base_app()
        app._start_background_task = Mock(return_value=True)

        AcidFlashApp._load_android_logcat(app)

        app.android_diagnostics.read_logcat.assert_not_called()
        app._start_background_task.assert_called_once()
        label, task, callback = app._start_background_task.call_args.args
        self.assertEqual(label, "Načtení Logcat")
        self.assertEqual(callback.__self__, app)
        self.assertEqual(callback.__func__, AcidFlashApp._android_logcat_done)
        self.assertEqual(app.logcat_pending_serial, "SERIAL-1")
        self.assertEqual(task(), app.android_diagnostics.read_logcat.return_value)
        app.android_diagnostics.read_logcat.assert_called_once_with("SERIAL-1", 500, "W", "AndroidRuntime", "FATAL")

    def test_live_logcat_starts_selected_serial_and_schedules_poll(self):
        app = self._base_app()
        app.logcat_monitor.start.return_value = ("adb", "-s", "SERIAL-1", "logcat", "-v", "threadtime", "*:W")

        AcidFlashApp._start_android_logcat_stream(app)

        app.logcat_monitor.start.assert_called_once_with("SERIAL-1", "W", "AndroidRuntime", "FATAL")
        self.assertTrue(app.logcat_stream_active)
        self.assertEqual(app.logcat_stream_serial, "SERIAL-1")
        self.assertEqual(app.logcat_start_button.options["state"], "disabled")
        self.assertEqual(app.logcat_stop_button.options["state"], "normal")
        self.assertIn("LIVE LOGCAT", app.android_diag_output.text)
        self.assertEqual(app.root.after_calls[0][0], 125)

    def test_live_logcat_does_not_start_while_background_worker_is_busy(self):
        app = self._base_app()
        app.background_busy = True
        with unittest.mock.patch("src.ui.app.messagebox.showinfo") as showinfo:
            AcidFlashApp._start_android_logcat_stream(app)
        app.logcat_monitor.start.assert_not_called()
        showinfo.assert_called_once()

    def test_stream_poll_appends_rows_and_reports_dropped_buffer_lines(self):
        app = self._base_app()
        app.logcat_stream_active = True
        app.logcat_monitor.drain.return_value = (["E/AndroidRuntime: fatal"], 7)
        app.logcat_monitor.running = True

        AcidFlashApp._poll_android_logcat_stream(app)

        self.assertIn("Přeskočeno 7", app.android_diag_output.text)
        self.assertIn("E/AndroidRuntime: fatal", app.android_diag_output.text)
        self.assertEqual(app.root.after_calls[0][0], 125)

    def test_stop_cancels_ui_poll_and_terminates_process(self):
        app = self._base_app()
        app.logcat_stream_active = True
        app.logcat_stream_after = "after-1"

        AcidFlashApp._stop_android_logcat_stream(app)

        app.logcat_monitor.stop.assert_called_once_with()
        self.assertFalse(app.logcat_stream_active)
        self.assertEqual(app.root.cancelled, ["after-1"])
        self.assertEqual(app.logcat_start_button.options["state"], "normal")
        self.assertEqual(app.logcat_stop_button.options["state"], "disabled")

    def test_completed_stream_returns_controls_to_idle_state(self):
        app = self._base_app()
        app.logcat_stream_active = True
        app.logcat_monitor.drain.return_value = (["I/Test: done"], 0)
        app.logcat_monitor.running = False
        app.logcat_monitor.last_error = ""

        AcidFlashApp._poll_android_logcat_stream(app)

        self.assertFalse(app.logcat_stream_active)
        self.assertEqual(app.logcat_start_button.options["state"], "normal")
        self.assertEqual(app.logcat_stop_button.options["state"], "disabled")
        self.assertIn("ukončeno", app.status.value)


if __name__ == "__main__":
    unittest.main()
