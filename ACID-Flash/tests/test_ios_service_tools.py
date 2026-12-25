import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.ios_service_tools import IOSServiceTools, IOSServiceToolsError


UDID = "0123456789abcdef0123456789abcdef01234567"


class IOSServiceToolsTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, "OK", ""))
        self.tools = IOSServiceTools("/tools", self.runner)
        self.tools._tool = Mock(side_effect=lambda name: f"/tools/{name}.exe")

    def called(self):
        return self.runner.call_args.args[0]

    def test_pair_command_targets_udid(self):
        self.tools.pairing(UDID, "pair")
        self.assertEqual(self.called(), ["/tools/idevicepair.exe", "-u", UDID, "pair"])

    def test_pairing_rejects_unknown_action(self):
        with self.assertRaises(IOSServiceToolsError):
            self.tools.pairing(UDID, "activate")
        self.runner.assert_not_called()

    def test_unpair_is_supported(self):
        self.tools.pairing(UDID, "unpair")
        self.assertEqual(self.called()[-1], "unpair")

    def test_list_apps_supports_all_scopes(self):
        for scope in ("user", "system", "all"):
            self.tools.list_apps(UDID, scope)
            self.assertEqual(self.called()[-1], f"--{scope}")

    def test_list_apps_rejects_invalid_scope(self):
        with self.assertRaises(IOSServiceToolsError):
            self.tools.list_apps(UDID, "root")

    def test_erase_restore_rejects_ipsw_with_symlink_payload(self):
        import zipfile, plistlib, stat
        with tempfile.TemporaryDirectory() as td:
            ipsw = Path(td) / "symlink.ipsw"
            with zipfile.ZipFile(ipsw, "w") as archive:
                archive.writestr("BuildManifest.plist", plistlib.dumps({"BuildIdentities": []}))
                link = zipfile.ZipInfo("Firmware/link")
                link.create_system = 3
                link.external_attr = (stat.S_IFLNK | 0o777) << 16
                archive.writestr(link, "../../outside")
            with self.assertRaisesRegex(IOSServiceToolsError, "symbolický odkaz"):
                self.tools.erase_restore(UDID, str(ipsw), confirmation_phrase="ERASE AND RESTORE IOS")
        self.runner.assert_not_called()

    def test_install_ipa_builds_command_with_path_as_one_argument(self):
        with tempfile.TemporaryDirectory() as td:
            ipa = Path(td) / "my app.ipa"
            ipa.write_bytes(b"ipa")
            self.tools.install_ipa(UDID, str(ipa))
            self.assertEqual(self.called(), [
                "/tools/ideviceinstaller.exe", "-u", UDID, "-w", "install", str(ipa.resolve())
            ])

    def test_install_requires_existing_ipa(self):
        with self.assertRaises(IOSServiceToolsError):
            self.tools.install_ipa(UDID, "/missing/file.ipa")
        self.runner.assert_not_called()

    def test_install_rejects_other_extension(self):
        with tempfile.TemporaryDirectory() as td:
            apk = Path(td) / "app.apk"
            apk.write_bytes(b"x")
            with self.assertRaises(IOSServiceToolsError):
                self.tools.install_ipa(UDID, str(apk))

    def test_erase_restore_requires_explicit_confirmation_and_local_ipsw(self):
        with tempfile.TemporaryDirectory() as td:
            ipsw = Path(td) / "firmware.ipsw"
            import zipfile, plistlib
            with zipfile.ZipFile(ipsw, "w") as archive:
                archive.writestr("BuildManifest.plist", plistlib.dumps({"BuildIdentities": []}))
                archive.writestr("Restore.plist", plistlib.dumps({}))
            with self.assertRaises(IOSServiceToolsError):
                self.tools.erase_restore(UDID, str(ipsw), confirmation_phrase="yes")
            self.runner.assert_not_called()
            self.tools.erase_restore(UDID, str(ipsw), confirmation_phrase="ERASE AND RESTORE IOS")
            self.assertEqual(self.called(), [
                "/tools/idevicerestore.exe", "--erase", "--udid", UDID, str(ipsw.resolve())
            ])

    def test_erase_restore_rejects_non_ipsw_or_missing_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            invalid = Path(td) / "firmware.ipsw"
            invalid.write_bytes(b"not an ipsw")
            with self.assertRaises(IOSServiceToolsError):
                self.tools.erase_restore(UDID, str(invalid), confirmation_phrase="ERASE AND RESTORE IOS")
            missing = Path(td) / "missing-manifest.ipsw"
            import zipfile, plistlib
            with zipfile.ZipFile(missing, "w") as archive:
                archive.writestr("Restore.plist", plistlib.dumps({}))
            with self.assertRaises(IOSServiceToolsError):
                self.tools.erase_restore(UDID, str(missing), confirmation_phrase="ERASE AND RESTORE IOS")
            self.runner.assert_not_called()

    def test_uninstall_targets_bundle_identifier(self):
        self.tools.uninstall_app(UDID, "com.example.test")
        self.assertEqual(self.called()[-1], "com.example.test")

    def test_uninstall_rejects_shell_metacharacters(self):
        with self.assertRaises(IOSServiceToolsError):
            self.tools.uninstall_app(UDID, "com.example;shutdown")
        self.runner.assert_not_called()

    def test_device_restart_shutdown_sleep(self):
        for action in ("restart", "shutdown", "sleep"):
            self.tools.device_action(UDID, action)
            self.assertEqual(self.called()[-1], action)

    def test_recovery_command_uses_udid_position(self):
        self.tools.enter_recovery(UDID)
        self.assertEqual(self.called(), ["/tools/ideviceenterrecovery.exe", UDID])

    def test_screenshot_saves_tiff_and_checks_output(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "screen.tiff"
            def runner(args, **kwargs):
                target.write_bytes(b"II*\x00screen")
                return subprocess.CompletedProcess(args, 0, "saved", "")
            self.tools._runner = runner
            result = self.tools.screenshot(UDID, str(target))
            self.assertTrue(target.exists())
            self.assertIn(str(target), result)

    def test_screenshot_refuses_overwrite_without_explicit_flag(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "screen.tiff"
            target.write_bytes(b"existing")
            with self.assertRaises(IOSServiceToolsError):
                self.tools.screenshot(UDID, str(target))

    def test_developer_mode_uses_command_before_options(self):
        self.tools.developer_mode(UDID, "enable")
        self.assertEqual(self.called(), ["/tools/idevicedevmodectl.exe", "enable", "-u", UDID])

    def test_developer_mode_rejects_unknown_operation(self):
        with self.assertRaises(IOSServiceToolsError):
            self.tools.developer_mode(UDID, "bypass")

    def test_developer_image_mount(self):
        with tempfile.TemporaryDirectory() as td:
            image_dir = Path(td) / "DeveloperDiskImage"
            image_dir.mkdir()
            self.tools.developer_image(UDID, "mount", str(image_dir))
            self.assertEqual(self.called()[-2:], ["mount", str(image_dir.resolve())])

    def test_developer_image_list_and_dev_mode_status(self):
        self.tools.developer_image(UDID, "list")
        self.assertEqual(self.called()[-1], "list")
        self.tools.developer_image(UDID, "devmodestatus")
        self.assertEqual(self.called()[-1], "devmodestatus")

    def test_invalid_udid_blocks_all_service_commands(self):
        with self.assertRaises(IOSServiceToolsError):
            self.tools.device_action("abc;restart", "restart")
        self.runner.assert_not_called()

    def test_nonzero_exit_surfaces_vendor_error(self):
        self.runner.return_value = subprocess.CompletedProcess([], 2, "", "Trust dialog was denied")
        with self.assertRaisesRegex(IOSServiceToolsError, "Trust dialog"):
            self.tools.pairing(UDID, "pair")

    def test_timeout_is_reported(self):
        self.runner.side_effect = subprocess.TimeoutExpired("ideviceinstaller", 60)
        with self.assertRaisesRegex(IOSServiceToolsError, "časový limit"):
            self.tools.list_apps(UDID)

    def test_crash_report_export_keeps_original_by_default(self):
        with tempfile.TemporaryDirectory() as td:
            self.tools.export_crash_reports(UDID, td)
            args = self.called()
            self.assertIn("-k", args)
            self.assertIn("-e", args)
            self.assertEqual(args[-1], str(Path(td).resolve()))

    def test_crash_report_export_can_move_reports(self):
        with tempfile.TemporaryDirectory() as td:
            self.tools.export_crash_reports(UDID, td, keep_on_device=False, extract=False, filter_name="SpringBoard")
            args = self.called()
            self.assertNotIn("-k", args)
            self.assertNotIn("-e", args)
            self.assertEqual(args[-3:-1], ["-f", "SpringBoard"])

    def test_crash_report_filter_is_passed_as_single_argument(self):
        with tempfile.TemporaryDirectory() as td:
            self.tools.export_crash_reports(UDID, td, filter_name="Report Crash; no shell")
            self.assertIn("Report Crash; no shell", self.called())

    def test_list_processes_uses_syslog_pidlist(self):
        self.tools.list_processes(UDID)
        self.assertEqual(self.called(), ["/tools/idevicesyslog.exe", "-u", UDID, "pidlist"])

    def test_syslog_capture_writes_output_file_and_stops_process(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "device.log"
            class FakeProcess:
                def __init__(self):
                    self.sent_signal = None
                def poll(self):
                    return None
                def send_signal(self, sig):
                    self.sent_signal = sig
                def terminate(self):
                    self.sent_signal = "terminate"
                def communicate(self, timeout=None):
                    return (None, "")
                def kill(self):
                    self.sent_signal = "kill"
            fake = FakeProcess()
            def popen(args, **kwargs):
                target.write_text("device log line", encoding="utf-8")
                return fake
            self.tools._popen = popen
            import src.core.ios_service_tools as module
            original_sleep = module.time.sleep
            module.time.sleep = lambda _duration: None
            try:
                result = self.tools.capture_syslog(UDID, str(target), duration_seconds=10)
            finally:
                module.time.sleep = original_sleep
            self.assertIn("Syslog uložen", result)
            self.assertTrue(fake.sent_signal is not None)

    def test_syslog_rejects_duration_outside_bounds(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(IOSServiceToolsError):
                self.tools.capture_syslog(UDID, str(Path(td) / "x.log"), duration_seconds=601)

    def test_syslog_refuses_overwrite_without_explicit_flag(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "x.log"
            target.write_text("old", encoding="utf-8")
            with self.assertRaises(IOSServiceToolsError):
                self.tools.capture_syslog(UDID, str(target))


if __name__ == "__main__":
    unittest.main()
