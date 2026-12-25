import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from src.core.android_runtime import (
    AndroidAdbTarget,
    AndroidRuntimeError,
    AndroidSDKManager,
)


class AndroidSDKManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "Android" / "Sdk"
        self.root.mkdir(parents=True)
        self.manager = AndroidSDKManager(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def _tool(self, relative: str):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("tool", encoding="utf-8")
        return path

    def test_discovers_platform_tools_emulator_and_command_line_tools(self):
        adb = self._tool("platform-tools/adb")
        fastboot = self._tool("platform-tools/fastboot")
        emulator = self._tool("emulator/emulator")
        sdkmanager = self._tool("cmdline-tools/latest/bin/sdkmanager")
        avdmanager = self._tool("cmdline-tools/latest/bin/avdmanager")

        status = self.manager.status()
        self.assertEqual(status.adb_path, str(adb.resolve()))
        self.assertEqual(status.fastboot_path, str(fastboot.resolve()))
        self.assertEqual(status.emulator_path, str(emulator.resolve()))
        self.assertEqual(status.sdkmanager_path, str(sdkmanager.resolve()))
        self.assertEqual(status.avdmanager_path, str(avdmanager.resolve()))
        self.assertTrue(status.ready_for_device_tools)
        self.assertTrue(status.ready_for_emulator)

    def test_explicit_adb_override_is_used_when_file_exists(self):
        adb = self._tool("custom-adb")
        manager = AndroidSDKManager(self.root, adb_path=adb)
        self.assertEqual(manager.status().adb_path, str(adb.resolve()))

    def test_invalid_sdk_root_is_rejected(self):
        with self.assertRaises(AndroidRuntimeError):
            self.manager.set_sdk_root(self.root / "missing")

    def test_package_id_validation_rejects_shell_metacharacters(self):
        self.assertEqual(AndroidSDKManager._normalise_package_name("platform-tools"), "platform-tools")
        self.assertEqual(AndroidSDKManager._normalise_package_name("system-images/android-35/google_apis/x86_64"),
                         "system-images;android-35;google_apis;x86_64")
        for value in (";whoami", "platform-tools & del *", "../platform-tools", "foo;;bar"):
            with self.subTest(value=value), self.assertRaises(AndroidRuntimeError):
                AndroidSDKManager._normalise_package_name(value)

    def test_sdk_install_requires_explicit_license_consent(self):
        with self.assertRaisesRegex(AndroidRuntimeError, "licencí"):
            self.manager.install_packages(["platform-tools"], accept_licenses=False)

    def test_legacy_sdkmanager_install_command_uses_sdk_root_and_checked_packages(self):
        sdkmanager = self._tool("cmdline-tools/latest/bin/sdkmanager")
        with patch.object(AndroidSDKManager, "_run", return_value=("Installed", "", 0)) as run:
            result = self.manager.install_packages(
                ["platform-tools", "platforms;android-35"], accept_licenses=True
            )
        self.assertIn("Installed", result)
        args = run.call_args.args[0]
        self.assertEqual(args[0], str(sdkmanager.resolve()))
        self.assertIn(f"--sdk_root={self.root}", args)
        self.assertEqual(args[-2:], ["platform-tools", "platforms;android-35"])
        self.assertEqual(run.call_args.kwargs["input_text"], "y\n" * 80)

    def test_android_cli_package_command_uses_slash_delimited_package_ids(self):
        cli = self._tool("cmdline-tools/latest/bin/android")
        with patch.object(AndroidSDKManager, "_run", return_value=("ok", "", 0)) as run:
            self.manager.install_packages(
                ["system-images;android-35;google_apis;x86_64"], accept_licenses=True
            )
        args = run.call_args.args[0]
        self.assertEqual(args[0], str(cli.resolve()))
        self.assertIn(f"--sdk={self.root}", args)
        self.assertEqual(args[-1], "system-images/android-35/google_apis/x86_64")

    def test_android_cli_apk_install_targets_exact_device_and_enables_delta(self):
        cli = self._tool("cmdline-tools/latest/bin/android")
        apk = Path(self.temp.name) / "sample app.apk"
        apk.write_bytes(b"not-a-real-apk-for-command-test")
        with patch.object(AndroidSDKManager, "_run", return_value=("Installed", "", 0)) as run:
            result = self.manager.install_apk_with_android_cli("R58N123ABC", apk)
        self.assertIn("Installed", result)
        args = run.call_args.args[0]
        self.assertEqual(args[0], str(cli.resolve()))
        self.assertIn(f"--sdk={self.root}", args)
        self.assertIn("install", args)
        self.assertIn("--device=R58N123ABC", args)
        self.assertIn(f"--apks={apk.resolve()}", args)
        self.assertIn("--install-options=-r", args)
        self.assertIn("--use-delta-install", args)

    def test_android_cli_apk_install_rejects_invalid_serial_and_file(self):
        self._tool("cmdline-tools/latest/bin/android")
        apk = Path(self.temp.name) / "sample.apk"
        apk.write_bytes(b"apk")
        with patch.object(AndroidSDKManager, "_run") as run:
            with self.assertRaises(AndroidRuntimeError):
                self.manager.install_apk_with_android_cli("R58;rm -rf /", apk)
            with self.assertRaises(AndroidRuntimeError):
                self.manager.install_apk_with_android_cli("R58N123ABC", apk.with_suffix(".txt"))
        run.assert_not_called()

    def test_android_cli_apk_install_requires_cli(self):
        apk = Path(self.temp.name) / "sample.apk"
        apk.write_bytes(b"apk")
        with patch.object(self.manager, "discover_tools", return_value={"android_cli": None}):
            with self.assertRaisesRegex(AndroidRuntimeError, "Android CLI nebylo nalezeno"):
                self.manager.install_apk_with_android_cli("R58N123ABC", apk)

    def test_list_avds_filters_unexpected_lines(self):
        emulator = self._tool("emulator/emulator")
        with patch.object(AndroidSDKManager, "_run", return_value=("Pixel_API_35\nACID-35\n\ninvalid AVD\n", "", 0)):
            self.assertEqual(self.manager.list_avds(), ["ACID-35", "Pixel_API_35"])

    def test_create_avd_requires_installed_system_image(self):
        self._tool("cmdline-tools/latest/bin/avdmanager")
        with patch.object(AndroidSDKManager, "list_avds", return_value=[]):
            with self.assertRaisesRegex(AndroidRuntimeError, "Chybí system image"):
                self.manager.create_avd("ACID-35", api_level="35")

    def test_create_avd_validates_name_and_api(self):
        with self.assertRaises(AndroidRuntimeError):
            self.manager.create_avd("../../bad", "35")
        with self.assertRaises(AndroidRuntimeError):
            self.manager.create_avd("ACID", "api-35")

    def test_create_avd_runs_avdmanager_and_verifies_created_device(self):
        avdmanager = self._tool("cmdline-tools/latest/bin/avdmanager")
        (self.root / "system-images" / "android-35" / "google_apis" / "x86_64").mkdir(parents=True)
        with patch.object(AndroidSDKManager, "list_avds", side_effect=[[], ["ACID-35"]]), \
             patch.object(AndroidSDKManager, "_run", return_value=("Created", "", 0)) as run:
            result = self.manager.create_avd("ACID-35", "35")
        self.assertIn("Created", result)
        args = run.call_args.args[0]
        self.assertEqual(args[0], str(avdmanager.resolve()))
        self.assertIn("system-images;android-35;google_apis;x86_64", args)

    def test_create_avd_accepts_a_known_hardware_profile_with_spaces(self):
        avdmanager = self._tool("cmdline-tools/latest/bin/avdmanager")
        (self.root / "system-images" / "android-35" / "google_apis" / "x86_64").mkdir(parents=True)
        with patch.object(AndroidSDKManager, "list_avds", side_effect=[[], ["ACID-Nexus"]]), \
             patch.object(AndroidSDKManager, "_run", return_value=("Created", "", 0)) as run:
            self.manager.create_avd("ACID-Nexus", "35", device_profile="Nexus 5X")
        self.assertIn("Nexus 5X", run.call_args.args[0])

    def test_start_emulator_uses_avd_name_and_nonblocking_detached_process(self):
        emulator = self._tool("emulator/emulator")
        fake_process = Mock(pid=456)
        with patch.object(AndroidSDKManager, "list_avds", return_value=["ACID-35"]), \
             patch("src.core.android_runtime.subprocess.Popen", return_value=fake_process) as popen:
            result = self.manager.start_emulator("ACID-35", cold_boot=True, gpu_mode="swiftshader")
        args = popen.call_args.args[0]
        self.assertEqual(args[:4], [str(emulator.resolve()), "-avd", "ACID-35", "-gpu"])
        self.assertIn("-no-snapshot-load", args)
        self.assertTrue(popen.call_args.kwargs["start_new_session"] == (os.name != "nt"))
        self.assertIn("PID 456", result)

    def test_start_emulator_rejects_unknown_avd(self):
        self._tool("emulator/emulator")
        with patch.object(AndroidSDKManager, "list_avds", return_value=[]):
            with self.assertRaises(AndroidRuntimeError):
                self.manager.start_emulator("UNKNOWN")

    def test_list_adb_targets_returns_only_emulator_serials(self):
        self._tool("platform-tools/adb")
        output = """List of devices attached
emulator-5554 device product:sdk_gphone64_x86_64 model:emu64x64
emulator-5556 unauthorized usb:1-1
R58N123ABC device product:a54x model:SM-A546B
"""
        with patch.object(AndroidSDKManager, "_run", return_value=(output, "", 0)):
            targets = self.manager.list_adb_targets()
        self.assertEqual([x.serial for x in targets], ["emulator-5554", "emulator-5556"])
        self.assertTrue(targets[0].is_emulator)
        self.assertFalse(targets[1].state == "device")

    def test_stop_emulator_refuses_physical_devices(self):
        with self.assertRaises(AndroidRuntimeError):
            self.manager.stop_emulator("R58N123ABC")

    def test_stop_emulator_is_serial_scoped(self):
        adb = self._tool("platform-tools/adb")
        with patch.object(AndroidSDKManager, "_run", return_value=("OK", "", 0)) as run:
            self.manager.stop_emulator("emulator-5554")
        self.assertEqual(run.call_args.args[0], [str(adb.resolve()), "-s", "emulator-5554", "emu", "kill"])

    def test_wait_for_emulator_waits_for_boot_complete(self):
        adb = self._tool("platform-tools/adb")
        with patch.object(AndroidSDKManager, "list_adb_targets", return_value=[AndroidAdbTarget("emulator-5554", "device")]), \
             patch.object(AndroidSDKManager, "_run", return_value=("1\n", "", 0)) as run:
            serial = self.manager.wait_for_emulator(timeout=1, poll_interval=0.1)
        self.assertEqual(serial, "emulator-5554")
        self.assertEqual(run.call_args.args[0], [str(adb.resolve()), "-s", "emulator-5554", "shell", "getprop", "sys.boot_completed"])

    def test_acceleration_check_calls_emulator_accel_check(self):
        emulator = self._tool("emulator/emulator")
        with patch.object(AndroidSDKManager, "_run", return_value=("accel:", "", 0)) as run:
            self.manager.acceleration_check()
        self.assertEqual(run.call_args.args[0], [str(emulator.resolve()), "-accel-check"])


if __name__ == "__main__":
    unittest.main()
