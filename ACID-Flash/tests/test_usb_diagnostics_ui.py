from __future__ import annotations

import unittest
from unittest.mock import Mock

from src.core.usb_diagnostics import UsbDevice, UsbDiagnosticReport
from src.ui.app import AcidFlashApp


class FakeVariable:
    def __init__(self):
        self.value = ""

    def set(self, value):
        self.value = value


class FakeLabel:
    def __init__(self):
        self.text = ""

    def winfo_exists(self):
        return True

    def configure(self, **kwargs):
        self.text = kwargs.get("text", self.text)


class FakeTree:
    def __init__(self):
        self.rows = {}

    def winfo_exists(self):
        return True

    def get_children(self):
        return tuple(self.rows)

    def delete(self, *items):
        for item in items:
            self.rows.pop(item, None)

    def insert(self, _parent, _index, iid, values):
        self.rows[iid] = values


class FakeText:
    def __init__(self):
        self.value = ""

    def winfo_exists(self):
        return True

    def configure(self, **_kwargs):
        pass

    def delete(self, _start, _end):
        self.value = ""

    def insert(self, _index, value):
        self.value = value


class UsbDiagnosticsUITests(unittest.TestCase):
    def _app(self):
        app = AcidFlashApp.__new__(AcidFlashApp)
        app.usb_tree = FakeTree()
        app.usb_summary = FakeLabel()
        app.usb_report = FakeText()
        app.status = FakeVariable()
        app.usb_visible_devices = []
        app.usb_diagnostics = Mock()
        return app

    def test_background_task_helper_returns_false_when_worker_is_busy(self):
        app = self._app()
        app.background_busy = True
        with unittest.mock.patch("src.ui.app.messagebox.showinfo"):
            started = AcidFlashApp._start_background_task(
                app, "test", lambda: None, lambda _result, _error: None
            )
        self.assertFalse(started)
        self.assertTrue(app.background_busy)

    def test_background_task_helper_reports_successful_start(self):
        app = self._app()
        app.background_busy = False
        app.background_queue = Mock()
        with unittest.mock.patch("src.ui.app.threading.Thread") as thread_type:
            started = AcidFlashApp._start_background_task(
                app, "test", lambda: None, lambda _result, _error: None
            )
        self.assertTrue(started)
        self.assertTrue(app.background_busy)
        thread_type.return_value.start.assert_called_once()

    def test_refresh_schedules_scan_without_running_it_on_ui_thread(self):
        app = self._app()
        app._start_background_task = Mock(return_value=True)

        app.refresh_usb_diagnostics()

        app.usb_diagnostics.scan.assert_not_called()
        app._start_background_task.assert_called_once()
        label, task, callback = app._start_background_task.call_args.args
        self.assertEqual(label, "USB diagnostika Windows PnP")
        self.assertEqual(task, app.usb_diagnostics.scan)
        self.assertEqual(callback.__self__, app)
        self.assertEqual(callback.__func__, AcidFlashApp._usb_diagnostics_done)
        self.assertIn("Probíhá", app.usb_summary.text)
        self.assertIn("pouze pro čtení", app.usb_report.value)

    def test_busy_worker_does_not_leave_false_loading_state(self):
        app = self._app()
        app.usb_summary.configure(text="Předchozí stav")
        app._start_background_task = Mock(return_value=False)

        app.refresh_usb_diagnostics()

        self.assertEqual(app.usb_summary.text, "Předchozí stav")
        app.usb_diagnostics.scan.assert_not_called()

    def test_completed_scan_updates_table_and_status(self):
        app = self._app()
        device = UsbDevice(
            name="Android Composite ADB Interface",
            status="OK",
            device_class="USB",
            instance_id=r"USB\VID_18D1&PID_4EE7",
            service_mode="Android ADB",
        )
        report = UsbDiagnosticReport(True, (device,), "Nalezeno 1 přítomné USB/PnP zařízení.")

        app._usb_diagnostics_done(report, None)

        self.assertEqual(app.usb_visible_devices, [device])
        self.assertEqual(app.usb_tree.rows["0"][0], "Android Composite ADB Interface")
        self.assertIn("Problémové stavy: 0", app.usb_summary.text)
        self.assertIn("Zařízení: 1", app.usb_report.value)
        self.assertIn("1 zařízení", app.status.value)

    def test_failed_scan_is_reported_without_touching_driver_state(self):
        app = self._app()
        app._usb_diagnostics_done(None, "PowerShell unavailable")

        self.assertEqual(app.usb_visible_devices, [])
        self.assertIn("selhala", app.usb_summary.text)
        self.assertIn("PowerShell unavailable", app.usb_report.value)
        self.assertIn("nebyly změněny", app.usb_report.value)
        self.assertIn("selhal", app.status.value)


if __name__ == "__main__":
    unittest.main()
