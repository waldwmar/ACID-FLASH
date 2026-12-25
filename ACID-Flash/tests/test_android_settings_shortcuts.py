import subprocess
import unittest
from unittest.mock import Mock

from src.core.android_settings_shortcuts import AndroidSettingsShortcuts, AndroidSettingsShortcutError


def result(code=0, out="", err=""):
    return subprocess.CompletedProcess([], code, out, err)


class AndroidSettingsShortcutsTests(unittest.TestCase):
    def test_builds_serial_scoped_developer_shortcut(self):
        command = AndroidSettingsShortcuts.build_command("adb", "SER123", "developer")
        self.assertEqual(command, ["adb", "-s", "SER123", "shell", "am", "start", "-a", "android.settings.APPLICATION_DEVELOPMENT_SETTINGS"])

    def test_app_details_requires_valid_package(self):
        command = AndroidSettingsShortcuts.build_command("adb", "SER123", "app_details", "com.example.app")
        self.assertEqual(command[-2:], ["-d", "package:com.example.app"])
        for bad in ("", "../bad", "com.example;rm", "com..bad", "1bad.name"):
            with self.subTest(package=bad), self.assertRaises(AndroidSettingsShortcutError):
                AndroidSettingsShortcuts.build_command("adb", "SER123", "app_details", bad)

    def test_unknown_action_and_unneeded_package_rejected(self):
        with self.assertRaises(AndroidSettingsShortcutError):
            AndroidSettingsShortcuts.build_command("adb", "SER123", "arbitrary")
        with self.assertRaises(AndroidSettingsShortcutError):
            AndroidSettingsShortcuts.build_command("adb", "SER123", "developer", "com.example.app")

    def test_bad_serial_rejected(self):
        with self.assertRaises(AndroidSettingsShortcutError):
            AndroidSettingsShortcuts.build_command("adb", "SER;evil", "developer")

    def test_requires_authorized_device(self):
        runner = Mock(return_value=result(code=1, out="unauthorized"))
        tool = AndroidSettingsShortcuts("adb", runner=runner)
        with self.assertRaisesRegex(AndroidSettingsShortcutError, "autorizováno"):
            tool.open("SER123", "developer")
        runner.assert_called_once()

    def test_opens_only_allowlisted_intent_after_adb_authorization(self):
        runner = Mock(side_effect=[result(out="device\n"), result(out="Starting: Intent { act=android.settings.WIFI_SETTINGS }\n")])
        tool = AndroidSettingsShortcuts("adb", runner=runner)
        output = tool.open("SER123", "wifi")
        self.assertIn("Wi-Fi", output)
        self.assertEqual(runner.call_args_list[1].args[0][-2:], ["-a", "android.settings.WIFI_SETTINGS"])

    def test_reports_oem_rejected_action(self):
        runner = Mock(side_effect=[result(out="device\n"), result(code=1, err="Activity not found")])
        tool = AndroidSettingsShortcuts("adb", runner=runner)
        with self.assertRaisesRegex(AndroidSettingsShortcutError, "Activity not found"):
            tool.open("SER123", "system")


if __name__ == "__main__":
    unittest.main()
