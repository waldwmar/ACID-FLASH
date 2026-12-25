import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.destructive_actions import (
    DestructiveActionManager, DestructiveActionError,
)


class DestructiveActionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.fastboot = Path(self.temp.name) / "fastboot.exe"
        self.adb = Path(self.temp.name) / "adb.exe"
        self.fastboot.write_bytes(b"fastboot")
        self.adb.write_bytes(b"adb")

    def tearDown(self):
        self.temp.cleanup()

    def test_fastboot_wipe_requires_connected_unlocked_device(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "ZX1 fastboot", ""),
            subprocess.CompletedProcess([], 0, "(bootloader) unlocked: yes", ""),
        ])
        manager = DestructiveActionManager(str(self.adb), str(self.fastboot), runner=runner)
        plan = manager.prepare_fastboot_wipe("ZX1")
        self.assertEqual(plan.serial, "ZX1")
        self.assertEqual(list(plan.command_args), [str(self.fastboot.resolve()), "-s", "ZX1", "-w"])

    def test_fastboot_wipe_rejects_locked_or_unknown_bootloader(self):
        for value in ("no", "unknown"):
            with self.subTest(value=value):
                runner = Mock(side_effect=[
                    subprocess.CompletedProcess([], 0, "ZX1 fastboot", ""),
                    subprocess.CompletedProcess([], 0, f"(bootloader) unlocked: {value}", ""),
                ])
                manager = DestructiveActionManager(str(self.adb), str(self.fastboot), runner=runner)
                with self.assertRaises(DestructiveActionError):
                    manager.prepare_fastboot_wipe("ZX1")

    def test_fastboot_wipe_requires_exact_confirmation_and_revalidates(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "ZX1 fastboot", ""),
            subprocess.CompletedProcess([], 0, "(bootloader) unlocked: yes", ""),
            subprocess.CompletedProcess([], 0, "ZX1 fastboot", ""),
            subprocess.CompletedProcess([], 0, "(bootloader) unlocked: yes", ""),
            subprocess.CompletedProcess([], 0, "Erasing userdata... OKAY", ""),
        ])
        manager = DestructiveActionManager(str(self.adb), str(self.fastboot), runner=runner)
        plan = manager.prepare_fastboot_wipe("ZX1")
        with self.assertRaises(DestructiveActionError):
            manager.execute_fastboot_wipe(plan, confirmation_phrase="ano")
        result = manager.execute_fastboot_wipe(plan, confirmation_phrase="SMAZAT VSECHNA DATA")
        self.assertIn("Erasing userdata", result)
        self.assertEqual(runner.call_args.args[0], [str(self.fastboot.resolve()), "-s", "ZX1", "-w"])

    def test_app_data_clear_is_serial_and_package_scoped_and_confirmed(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "device", ""),
            subprocess.CompletedProcess([], 0, "Success", ""),
        ])
        manager = DestructiveActionManager(str(self.adb), str(self.fastboot), runner=runner)
        with self.assertRaises(DestructiveActionError):
            manager.clear_app_data("ZX1", "com.example.app", confirmation_phrase="clear")
        result = manager.clear_app_data("ZX1", "com.example.app", confirmation_phrase="VYMAZAT DATA APLIKACE")
        self.assertIn("com.example.app", result)
        self.assertEqual(runner.call_args.args[0], [str(self.adb.resolve()), "-s", "ZX1", "shell", "pm", "clear", "com.example.app"])

    def test_app_data_clear_rejects_invalid_package_and_non_device_state(self):
        runner = Mock(return_value=subprocess.CompletedProcess([], 0, "unauthorized", ""))
        manager = DestructiveActionManager(str(self.adb), str(self.fastboot), runner=runner)
        with self.assertRaises(DestructiveActionError):
            manager.clear_app_data("ZX1", "bad package", confirmation_phrase="VYMAZAT DATA APLIKACE")
        with self.assertRaises(DestructiveActionError):
            manager.clear_app_data("ZX1", "com.example.app", confirmation_phrase="VYMAZAT DATA APLIKACE")


if __name__ == "__main__":
    unittest.main()

class AdditionalServiceActionsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.fastboot = Path(self.temp.name) / "fastboot.exe"
        self.adb = Path(self.temp.name) / "adb.exe"
        self.fastboot.write_bytes(b"fastboot")
        self.adb.write_bytes(b"adb")

    def tearDown(self): self.temp.cleanup()

    def test_account_settings_opens_system_ui_only(self):
        runner = Mock(side_effect=[subprocess.CompletedProcess([], 0, "device", ""), subprocess.CompletedProcess([], 0, "Starting: Intent", "")])
        manager = DestructiveActionManager(str(self.adb), str(self.fastboot), runner=runner)
        with self.assertRaises(DestructiveActionError):
            manager.open_android_account_settings("ZX1", confirmation_phrase="yes")
        manager.open_android_account_settings("ZX1", confirmation_phrase="OTEVRIT NASTAVENI UCTU")
        self.assertEqual(runner.call_args.args[0][-6:], ["ZX1", "shell", "am", "start", "-a", "android.settings.SYNC_SETTINGS"])

    def test_reboot_targets_are_allowlisted(self):
        runner = Mock(return_value=subprocess.CompletedProcess([], 0, "device", ""))
        manager = DestructiveActionManager(str(self.adb), str(self.fastboot), runner=runner)
        manager.reboot_android("ZX1", "recovery")
        self.assertEqual(runner.call_args.args[0][-2:], ["reboot", "recovery"])
        with self.assertRaises(DestructiveActionError): manager.reboot_android("ZX1", "arbitrary")

    def test_fastboot_erase_is_allowlisted_and_confirmed(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "ZX1 fastboot", ""),
            subprocess.CompletedProcess([], 0, "Erasing cache OKAY", ""),
        ])
        manager = DestructiveActionManager(str(self.adb), str(self.fastboot), runner=runner)
        with self.assertRaises(DestructiveActionError):
            manager.erase_fastboot_partition("ZX1", "cache", confirmation_phrase="yes")
        with self.assertRaises(DestructiveActionError):
            manager.erase_fastboot_partition("ZX1", "frp", confirmation_phrase="VYMAZAT ODDIL")
        result = manager.erase_fastboot_partition("ZX1", "cache", confirmation_phrase="VYMAZAT ODDIL")
        self.assertIn("Erasing cache", result)
        self.assertEqual(runner.call_args.args[0][-4:], ["-s", "ZX1", "erase", "cache"])
