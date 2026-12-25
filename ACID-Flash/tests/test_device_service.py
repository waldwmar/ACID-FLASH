import unittest
from unittest.mock import patch

from src.core.device_service import Device, DeviceService


class DeviceServiceTests(unittest.TestCase):
    def setUp(self):
        self.service = DeviceService()
        self.service.adb = "adb-test"
        self.service.fastboot = "fastboot-test"

    def test_reads_android_properties(self):
        sample = (
            "[ro.product.model]: [Pixel Test]\n"
            "[ro.product.manufacturer]: [Example]\n"
            "[ro.product.device]: [test]\n"
            "[ro.build.version.release]: [14]\n"
            "[ro.build.version.sdk]: [34]\n"
            "[ro.build.version.security_patch]: [2025-01-05]\n"
        )
        with patch.object(DeviceService, "_run", return_value=(sample, "", 0)) as run:
            info = self.service.device_info(Device("SERIAL", "ADB", "device"))
        self.assertEqual(info["Model"], "Pixel Test")
        self.assertEqual(info["Výrobce"], "Example")
        self.assertEqual(info["Android"], "14")
        self.assertEqual(info["SDK"], "34")
        self.assertEqual(run.call_args.args[0], ["adb-test", "-s", "SERIAL", "shell", "getprop"])

    def test_diagnostic_uses_fixed_read_only_allowlist(self):
        with patch.object(DeviceService, "_run", return_value=("level: 100", "", 0)) as run:
            output = self.service.run_diagnostic("SERIAL", "ADB", "Baterie")
        self.assertEqual(output, "level: 100")
        self.assertEqual(run.call_args.args[0], ["adb-test", "-s", "SERIAL", "shell", "dumpsys", "battery"])

    def test_unknown_diagnostic_does_not_run_a_command(self):
        with patch.object(DeviceService, "_run") as run:
            output = self.service.run_diagnostic("SERIAL", "ADB", "arbitrary shell command")
        self.assertIn("Neznámá", output)
        run.assert_not_called()

    def test_fastboot_query_is_scoped_to_selected_serial(self):
        with patch.object(DeviceService, "_run", return_value=("", "(bootloader) product: test-device", 0)) as run:
            output = self.service.run_diagnostic("FB-SERIAL", "Fastboot", "Produkt")
        self.assertIn("product: test-device", output)
        self.assertEqual(run.call_args.args[0], ["fastboot-test", "-s", "FB-SERIAL", "getvar", "product"])

    def test_fastboot_preflight_reads_mode_unlock_and_partition_size(self):
        responses = [
            ("", "(bootloader) product: panther", 0),
            ("", "(bootloader) current-slot: a", 0),
            ("", "(bootloader) unlocked: yes", 0),
            ("", "(bootloader) is-userspace: no", 0),
            ("", "(bootloader) partition-size:boot_a: 0x0000000000800000", 0),
        ]
        with patch.object(DeviceService, "_run", side_effect=responses) as run:
            result = self.service.fastboot_preflight("SERIAL-1", "boot_a")
        self.assertEqual(result["product"], "panther")
        self.assertEqual(result["current_slot"], "a")
        self.assertEqual(result["unlocked"], "yes")
        self.assertEqual(result["mode"], "Fastboot")
        self.assertEqual(result["partition_size"], 0x800000)
        self.assertEqual(result["partition_status"], "present")
        self.assertEqual(run.call_count, 5)

    def test_fastboot_preflight_detects_fastbootd(self):
        responses = [
            ("", "product: panther", 0),
            ("", "current-slot: b", 0),
            ("", "unlocked: yes", 0),
            ("", "is-userspace: yes", 0),
            ("", "partition-size:system_b: 0x0000000010000000", 0),
        ]
        with patch.object(DeviceService, "_run", side_effect=responses):
            result = self.service.fastboot_preflight("SERIAL-2", "system_b")
        self.assertEqual(result["mode"], "FastbootD")
        self.assertEqual(result["partition_size"], 0x10000000)

    def test_fastboot_preflight_rejects_invalid_serial_before_running(self):
        with patch.object(DeviceService, "_run") as run:
            with self.assertRaises(ValueError):
                self.service.fastboot_preflight("bad serial; reboot", "boot_a")
        run.assert_not_called()

    def test_extended_diagnostics_collects_curated_read_only_report(self):
        props = (
            "[ro.product.model]: [Pixel Test]\n"
            "[ro.product.manufacturer]: [Google]\n"
            "[ro.product.device]: [test]\n"
            "[ro.build.fingerprint]: [google/test/build]\n"
            "[ro.build.version.security_patch]: [2026-11-05]\n"
            "[ro.crypto.state]: [encrypted]\n"
            "[ro.crypto.type]: [file]\n"
            "[ro.crypto.metadata.enabled]: [true]\n"
            "[ro.crypto.volume.filenames_mode]: [aes-256-cts]\n"
            "[vold.decrypt]: [trigger_restart_framework]\n"
        )
        responses = [
            (props, "", 0),
            ("level: 100\nstatus: 5", "", 0),
            ("Filesystem Size Used Avail Use% Mounted on", "", 0),
            ("Physical size: 1080x2400", "", 0),
            ("Physical density: 420", "", 0),
            ("Enforcing", "", 0),
            ("/system/bin/busybox", "", 0),
            ("/system/xbin/su", "", 0),
        ]
        with patch.object(DeviceService, "_run", side_effect=responses) as run:
            report = self.service.extended_diagnostics("SERIAL-1")
        self.assertEqual(report["Model"], "Pixel Test")
        self.assertEqual(report["Build fingerprint"], "google/test/build")
        self.assertEqual(report["Baterie"], "level: 100\nstatus: 5")
        self.assertEqual(report["SELinux režim"], "Enforcing")
        self.assertEqual(report["Šifrování"], "encrypted")
        self.assertEqual(report["Typ šifrování"], "file")
        self.assertEqual(report["Šifrování metadat"], "true")
        self.assertIn("FBE", report["Interpretace šifrování"])
        self.assertEqual(report["BusyBox"], "Nalezen: /system/bin/busybox")
        self.assertIn("není potvrzením", report["Poznámka k root"])
        self.assertEqual(run.call_count, 8)
        self.assertTrue(all(call.args[0][0] == "adb-test" for call in run.call_args_list))

    def test_extended_diagnostics_rejects_bad_serial_before_running(self):
        with patch.object(DeviceService, "_run") as run:
            with self.assertRaises(ValueError):
                self.service.extended_diagnostics("bad serial; reboot")
        run.assert_not_called()

    def test_detects_adb_sideload_state_as_recovery_mode(self):
        with patch.object(DeviceService, "_run", side_effect=[
            ("List of devices attached\nSERIAL-RECOVERY sideload\n", "", 0),
            ("", "", 0),
        ]):
            devices, errors = self.service.scan()
        self.assertEqual(errors, [])
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0].mode, "Recovery ADB")
        self.assertEqual(devices[0].state, "sideload")


if __name__ == "__main__":
    unittest.main()
