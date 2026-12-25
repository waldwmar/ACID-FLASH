import subprocess
import unittest
from unittest.mock import Mock

from src.core.package_inspector import AndroidPackageInspector, PackageInspectorError


class PackageInspectorTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock()
        self.inspector = AndroidPackageInspector("adb-test", self.runner)

    def test_inventory_parses_paths_uids_and_package_class(self):
        records = self.inspector.parse_inventory(
            "package:/data/app/~~random/base.apk=com.example.user uid:10123\n"
            "package:/system/priv-app/Settings/Settings.apk=com.android.settings uid:1000\n",
            "package:com.example.user\n", "package:com.android.settings\n",
        )
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].package, "com.android.settings")
        self.assertEqual(records[0].package_type, "Systémová aplikace")
        self.assertEqual(records[1].apk_path, "/data/app/~~random/base.apk")
        self.assertEqual(records[1].uid, "10123")
        self.assertEqual(records[1].package_type, "Uživatelská aplikace")

    def test_inventory_uses_only_fixed_serial_scoped_package_manager_commands(self):
        self.runner.side_effect = [
            subprocess.CompletedProcess([], 0, "package:/data/app/a.apk=com.example.a uid:10101", ""),
            subprocess.CompletedProcess([], 0, "package:com.example.a", ""),
            subprocess.CompletedProcess([], 0, "", ""),
        ]
        records = self.inspector.inventory("SERIAL-1")
        self.assertEqual(records[0].package, "com.example.a")
        self.assertEqual(self.runner.call_count, 3)
        for call in self.runner.call_args_list:
            self.assertEqual(call.args[0][:3], ["adb-test", "-s", "SERIAL-1"])
            self.assertIn(call.args[0][3:7], [
                ["shell", "pm", "list", "packages"],
                ["shell", "pm", "list", "packages"],
                ["shell", "pm", "list", "packages"],
            ])

    def test_inventory_falls_back_when_oem_pm_does_not_support_uid_flag(self):
        self.runner.side_effect = [
            subprocess.CompletedProcess([], 1, "", "Unknown option: -U"),
            subprocess.CompletedProcess([], 0, "package:/data/app/a.apk=com.example.a", ""),
            subprocess.CompletedProcess([], 0, "package:com.example.a", ""),
            subprocess.CompletedProcess([], 0, "", ""),
        ]
        records = self.inspector.inventory("SERIAL")
        self.assertEqual(records[0].package, "com.example.a")
        self.assertEqual(records[0].uid, "Nezjištěno")
        self.assertEqual(self.runner.call_count, 4)

    def test_detail_parser_extracts_versions_sdk_permissions_and_enabled_state(self):
        text = """Packages:\n  Package [com.example.app]\n    codePath=/data/app/com.example.app\n    versionCode=123 minSdk=23 targetSdk=35\n    versionName=4.5.6\n    installerPackageName=com.android.vending\n    userId=10123\n    dataDir=/data/user/0/com.example.app\n    requested permissions:\n      android.permission.INTERNET\n      android.permission.CAMERA\n    install permissions:\n      android.permission.INTERNET: granted=true\n      android.permission.CAMERA: granted=false\n    User 0: ceDataInode=123 installed=true hidden=false suspended=false stopped=false enabled=1\n"""
        record = self.inspector.parse_details(
            "com.example.app", text,
            "package:/data/app/com.example.app/base.apk\npackage:/data/app/com.example.app/split_config.apk",
        )
        self.assertEqual(record.version_name, "4.5.6")
        self.assertEqual(record.version_code, "123")
        self.assertEqual(record.min_sdk, "23")
        self.assertEqual(record.target_sdk, "35")
        self.assertEqual(record.installer, "com.android.vending")
        self.assertEqual(record.enabled_state, "Povoleno")
        self.assertEqual(record.installed, "true")
        self.assertEqual(len(record.requested_permissions), 2)
        self.assertEqual(record.granted_permissions, ("android.permission.INTERNET",))
        self.assertIn("split_config.apk", record.apk_path)

    def test_inspect_validates_package_and_serial_before_running(self):
        with self.assertRaises(PackageInspectorError):
            self.inspector.inspect("SERIAL", "com.example;reboot")
        with self.assertRaises(PackageInspectorError):
            self.inspector.inspect("BAD SERIAL", "com.example.app")
        self.runner.assert_not_called()

    def test_inspect_requires_package_to_be_installed(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "package:com.example.other", "")
        with self.assertRaisesRegex(PackageInspectorError, "není v zařízení"):
            self.inspector.inspect("SERIAL", "com.example.app")
        self.assertEqual(self.runner.call_count, 1)

    def test_detail_inspection_uses_scoped_fixed_commands(self):
        self.runner.side_effect = [
            subprocess.CompletedProcess([], 0, "package:com.example.app", ""),
            subprocess.CompletedProcess([], 0, "versionName=1.0 versionCode=1", ""),
            subprocess.CompletedProcess([], 0, "package:/data/app/a/base.apk", ""),
        ]
        record = self.inspector.inspect("SERIAL", "com.example.app")
        self.assertEqual(record.package, "com.example.app")
        self.assertEqual(self.runner.call_count, 3)
        self.assertEqual(self.runner.call_args_list[1].args[0][-2:], ["package", "com.example.app"])
        self.assertEqual(self.runner.call_args_list[2].args[0][-2:], ["path", "com.example.app"])

    def test_missing_adb_and_bad_serial_are_rejected(self):
        with self.assertRaises(PackageInspectorError):
            AndroidPackageInspector(None).inventory("SERIAL")
        with self.assertRaises(PackageInspectorError):
            self.inspector.inventory("SERIAL;id")
        self.runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
