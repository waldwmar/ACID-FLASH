import subprocess
import unittest
from unittest.mock import Mock

from src.core.adb_connection_manager import (
    ADBConnectionError,
    ADBConnectionManager,
    ADBPortMapping,
    ADBServerStatus,
    MDNSService,
)


class ADBConnectionManagerTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, "", ""))
        self.manager = ADBConnectionManager("adb-test", runner=self.runner)

    def test_server_status_parses_current_adb_server_metadata(self):
        self.runner.return_value = subprocess.CompletedProcess(
            [], 0,
            'version: "37.0.3"\nmdns_enabled: true\nmdns_backend: LIBADBMDNS\n',
            "",
        )
        status = self.manager.server_status()
        self.assertEqual(status, ADBServerStatus("37.0.3", True, "LIBADBMDNS", 'version: "37.0.3"\nmdns_enabled: true\nmdns_backend: LIBADBMDNS'))
        self.assertEqual(self.runner.call_args.args[0], ["adb-test", "server-status"])

    def test_server_status_preserves_unknown_or_missing_fields(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "running: true\n", "")
        status = self.manager.server_status()
        self.assertIsNone(status.version)
        self.assertIsNone(status.mdns_enabled)
        self.assertIsNone(status.mdns_backend)
        self.assertIn("running: true", status.raw_output)

    def test_start_kill_and_restart_server_use_fixed_commands(self):
        self.manager.start_server()
        self.assertEqual(self.runner.call_args.args[0], ["adb-test", "start-server"])
        self.manager.kill_server()
        self.assertEqual(self.runner.call_args.args[0], ["adb-test", "kill-server"])
        self.runner.reset_mock()
        self.manager.restart_server()
        self.assertEqual([call.args[0] for call in self.runner.call_args_list], [
            ["adb-test", "kill-server"], ["adb-test", "start-server"]
        ])

    def test_reconnect_offline_is_scoped_to_offline_transport_state(self):
        self.manager.reconnect_offline()
        self.assertEqual(self.runner.call_args.args[0], ["adb-test", "reconnect", "offline"])

    def test_mdns_check_and_services_parse_discovery_output(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "mdns daemon version 1", "")
        self.assertIn("mdns daemon", self.manager.mdns_check())
        self.runner.return_value = subprocess.CompletedProcess(
            [], 0,
            "List of discovered mdns services\n"
            "adb-ABC123 _adb-tls-connect._tcp 192.168.1.24:37123\n"
            "adb-ABC123 _adb-tls-pairing._tcp 192.168.1.24:38123\n",
            "",
        )
        services = self.manager.mdns_services()
        self.assertEqual(services, [
            MDNSService("adb-ABC123", "_adb-tls-connect._tcp", "192.168.1.24:37123"),
            MDNSService("adb-ABC123", "_adb-tls-pairing._tcp", "192.168.1.24:38123"),
        ])

    def test_connect_mdns_service_accepts_only_adb_tls_connect_services(self):
        service = MDNSService("pixel-123", "_adb-tls-connect._tcp", "192.168.1.24:37123")
        self.manager.connect_mdns_service(service)
        self.assertEqual(self.runner.call_args.args[0], ["adb-test", "connect", "192.168.1.24:37123"])

    def test_connect_mdns_service_rejects_pairing_service_and_malformed_endpoint(self):
        services = (
            MDNSService("pixel-123", "_adb-tls-pairing._tcp", "192.168.1.24:38123"),
            MDNSService("pixel-123", "_adb-tls-connect._tcp", "192.168.1.24:99999"),
            MDNSService("pixel-123", "_adb-tls-connect._tcp", "192.168.1.24:22;whoami"),
            MDNSService("pixel-123", "_adb-tls-connect._tcp", "bad host:37123"),
        )
        for service in services:
            with self.subTest(service=service):
                with self.assertRaises(ADBConnectionError):
                    self.manager.connect_mdns_service(service)
        self.runner.assert_not_called()

    def test_forward_and_reverse_lists_are_device_scoped(self):
        self.runner.return_value = subprocess.CompletedProcess(
            [], 0,
            "SERIAL-A tcp:6100 tcp:7100\nSERIAL-B tcp:6200 tcp:7200\n",
            "",
        )
        forwards = self.manager.list_forwards("SERIAL-A")
        self.assertEqual(forwards, [ADBPortMapping("SERIAL-A", "forward", "tcp:6100", "tcp:7100")])
        self.assertEqual(self.runner.call_args.args[0], ["adb-test", "forward", "--list"])

        self.runner.return_value = subprocess.CompletedProcess(
            [], 0,
            "SERIAL-A tcp:8080 tcp:80\nSERIAL-B tcp:9090 tcp:90\n",
            "",
        )
        reverses = self.manager.list_reverses("SERIAL-A")
        self.assertEqual(reverses, [ADBPortMapping("SERIAL-A", "reverse", "tcp:80", "tcp:8080")])
        self.assertEqual(self.runner.call_args.args[0], ["adb-test", "-s", "SERIAL-A", "reverse", "--list"])

    def test_add_and_remove_forward_use_no_rebind_and_explicit_device(self):
        self.manager.add_forward("SERIAL-A", 6100, 7100)
        self.assertEqual(self.runner.call_args.args[0], [
            "adb-test", "-s", "SERIAL-A", "forward", "--no-rebind", "tcp:6100", "tcp:7100"
        ])
        self.manager.remove_forward("SERIAL-A", 6100)
        self.assertEqual(self.runner.call_args.args[0], [
            "adb-test", "-s", "SERIAL-A", "forward", "--remove", "tcp:6100"
        ])

    def test_add_and_remove_reverse_use_device_remote_then_host_local(self):
        self.manager.add_reverse("SERIAL-A", 8080, 3000)
        self.assertEqual(self.runner.call_args.args[0], [
            "adb-test", "-s", "SERIAL-A", "reverse", "--no-rebind", "tcp:8080", "tcp:3000"
        ])
        self.manager.remove_reverse("SERIAL-A", 8080)
        self.assertEqual(self.runner.call_args.args[0], [
            "adb-test", "-s", "SERIAL-A", "reverse", "--remove", "tcp:8080"
        ])

    def test_remove_all_is_scoped_to_selected_device(self):
        self.manager.remove_all_forwards("SERIAL-A")
        self.assertEqual(self.runner.call_args.args[0], [
            "adb-test", "-s", "SERIAL-A", "forward", "--remove-all"
        ])
        self.manager.remove_all_reverses("SERIAL-A")
        self.assertEqual(self.runner.call_args.args[0], [
            "adb-test", "-s", "SERIAL-A", "reverse", "--remove-all"
        ])

    def test_invalid_serial_or_port_is_rejected_before_command_execution(self):
        for action in (
            lambda: self.manager.list_forwards("bad;serial"),
            lambda: self.manager.add_forward("SERIAL-A;whoami", 6100, 7100),
            lambda: self.manager.add_forward("SERIAL-A", 0, 7100),
            lambda: self.manager.add_forward("SERIAL-A", 6100, 65536),
            lambda: self.manager.add_reverse("SERIAL-A", "8080 && reboot", 3000),
            lambda: self.manager.remove_forward("SERIAL-A", "1;rm -rf /"),
        ):
            with self.subTest(action=action):
                with self.assertRaises(ADBConnectionError):
                    action()
        self.runner.assert_not_called()

    def test_missing_adb_and_execution_failures_are_reported(self):
        with self.assertRaisesRegex(ADBConnectionError, "ADB nebylo nalezeno"):
            ADBConnectionManager(None).start_server()
        self.runner.side_effect = OSError("missing binary")
        with self.assertRaisesRegex(ADBConnectionError, "missing binary"):
            self.manager.start_server()
        self.runner.side_effect = subprocess.TimeoutExpired("adb", 10)
        with self.assertRaisesRegex(ADBConnectionError, "časový limit"):
            self.manager.server_status()
        self.runner.side_effect = None
        self.runner.return_value = subprocess.CompletedProcess([], 1, "", "adb server failed")
        with self.assertRaisesRegex(ADBConnectionError, "adb server failed"):
            self.manager.start_server()

    def test_qr_pairing_requires_platform_tools_37_0_3_or_newer(self):
        for version, expected in (("37.0.2", False), ("37.0.3", True), ("37.0.4", True), ("36.0.2", False)):
            with self.subTest(version=version):
                self.runner.return_value = subprocess.CompletedProcess([], 0, f"Android Debug Bridge version 1.0.41\nVersion {version}\n", "")
                self.assertEqual(self.manager.supports_qr_pairing(), expected)

    def test_qr_pairing_launches_in_a_new_windows_console(self):
        popen = Mock(return_value=Mock())
        manager = ADBConnectionManager("adb-test", runner=self.runner, popen_factory=popen, platform_name="nt")
        self.runner.return_value = subprocess.CompletedProcess([], 0, "Version 37.0.3\n", "")
        manager.start_qr_pairing()
        argv = popen.call_args.args[0]
        self.assertEqual(argv, ["adb-test", "pair", "--qr"])
        self.assertEqual(popen.call_args.kwargs["creationflags"], getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10))

    def test_qr_pairing_rejects_old_adb_and_non_windows_console(self):
        popen = Mock()
        manager = ADBConnectionManager("adb-test", runner=self.runner, popen_factory=popen, platform_name="nt")
        self.runner.return_value = subprocess.CompletedProcess([], 0, "Version 37.0.2\n", "")
        with self.assertRaisesRegex(ADBConnectionError, "37.0.3"):
            manager.start_qr_pairing()
        manager = ADBConnectionManager("adb-test", runner=self.runner, popen_factory=popen, platform_name="posix")
        self.runner.return_value = subprocess.CompletedProcess([], 0, "Version 37.0.3\n", "")
        with self.assertRaisesRegex(ADBConnectionError, "Windows"):
            manager.start_qr_pairing()
        popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
