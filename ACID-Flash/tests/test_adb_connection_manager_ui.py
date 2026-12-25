from __future__ import annotations

import unittest
from unittest.mock import Mock, patch

from src.core.adb_connection_manager import MDNSService
from src.ui.app import AcidFlashApp


class FakeVariable:
    def __init__(self, value=""):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class FakeTree:
    def __init__(self, selection=()):
        self._selection = selection
        self.rows = {}
        self.alive = True

    def selection(self):
        return self._selection

    def winfo_exists(self):
        return self.alive

    def delete(self, *items):
        for item in items:
            self.rows.pop(item, None)

    def get_children(self):
        return tuple(self.rows)

    def insert(self, _parent, _index, values=None, iid=None):
        iid = iid or f"row-{len(self.rows) + 1}"
        self.rows[iid] = values
        return iid


class ADBConnectionManagerUITests(unittest.TestCase):
    def _app(self):
        app = AcidFlashApp.__new__(AcidFlashApp)
        app._management_serial = Mock(return_value="SERIAL-A")
        app._start_background_task = Mock(return_value=True)
        app.adb_connection_manager = Mock()
        app.adb_connection_output = Mock()
        app.adb_connection_output.winfo_exists.return_value = True
        app.adb_mapping_tree = FakeTree()
        app.adb_mapping_rows = {}
        app.adb_connection_target = FakeVariable("SERIAL-A  [ADB / device]")
        app.adb_mapping_direction = FakeVariable("forward")
        app.adb_host_port = FakeVariable("6100")
        app.adb_device_port = FakeVariable("7100")
        app.adb_mdns_tree = FakeTree()
        app.adb_mdns_rows = {}
        app.status = FakeVariable()
        return app

    def test_forward_mapping_uses_host_port_then_device_port(self):
        app = self._app()
        AcidFlashApp._adb_mapping_add(app)
        label, task, callback = app._start_background_task.call_args.args
        self.assertEqual(label, "Vytvoření TCP mapování")
        task()
        app.adb_connection_manager.add_forward.assert_called_once_with("SERIAL-A", "6100", "7100")
        self.assertIsNotNone(callback)

    def test_reverse_mapping_swaps_ports_to_device_then_host(self):
        app = self._app()
        app.adb_mapping_direction.set("reverse")
        AcidFlashApp._adb_mapping_add(app)
        _label, task, _callback = app._start_background_task.call_args.args
        task()
        app.adb_connection_manager.add_reverse.assert_called_once_with("SERIAL-A", "7100", "6100")

    def test_mdns_connect_uses_selected_tls_connect_service(self):
        app = self._app()
        service = MDNSService("pixel-123", "_adb-tls-connect._tcp", "192.168.1.24:37123")
        app.adb_mdns_tree = FakeTree(("row-1",))
        app.adb_mdns_rows = {"row-1": service}
        AcidFlashApp._adb_mdns_connect_selected(app)
        label, task, _callback = app._start_background_task.call_args.args
        self.assertEqual(label, "Připojení mDNS zařízení")
        task()
        app.adb_connection_manager.connect_mdns_service.assert_called_once_with(service)

    def test_mdns_pairing_service_is_not_mistaken_for_connect_service(self):
        app = self._app()
        service = MDNSService("pixel-123", "_adb-tls-pairing._tcp", "192.168.1.24:38123")
        app.adb_mdns_tree = FakeTree(("row-1",))
        app.adb_mdns_rows = {"row-1": service}
        with patch("src.ui.app.messagebox.showinfo") as showinfo:
            AcidFlashApp._adb_mdns_connect_selected(app)
        showinfo.assert_called_once()
        app._start_background_task.assert_not_called()

    def test_refresh_mappings_keeps_forward_and_reverse_directions_distinct(self):
        from src.core.adb_connection_manager import ADBPortMapping

        app = self._app()
        app.adb_mapping_tree = FakeTree()
        forward = ADBPortMapping("SERIAL-A", "forward", "tcp:6100", "tcp:7100")
        reverse = ADBPortMapping("SERIAL-A", "reverse", "tcp:3000", "tcp:8080")
        AcidFlashApp._adb_mapping_refresh_done(app, "SERIAL-A", ([forward], [reverse]), None)
        self.assertEqual(len(app.adb_mapping_rows), 2)
        self.assertEqual(
            [row[0] for row in app.adb_mapping_tree.rows.values()],
            ["Host → Device", "Device → Host"],
        )


if __name__ == "__main__":
    unittest.main()
