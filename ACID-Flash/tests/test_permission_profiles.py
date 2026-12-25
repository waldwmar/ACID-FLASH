import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.encrypted_data import SecureVaultManager
from src.core.permission_profiles import (
    PermissionProfile,
    PermissionProfileError,
    PermissionProfileManager,
)


class PermissionProfileTests(unittest.TestCase):
    DUMP = """Packages:
  Package [com.example.app] (abcd):
    requested permissions:
      android.permission.CAMERA
      android.permission.RECORD_AUDIO
      android.permission.ACCESS_FINE_LOCATION
    User 0:
      install permissions:
        android.permission.INTERNET: granted=true
      runtime permissions:
        android.permission.CAMERA: granted=true, flags=[ USER_SET ]
        android.permission.RECORD_AUDIO: granted=false, flags=[ USER_SET ]
    User 10:
      install permissions:
        android.permission.INTERNET: granted=true
      runtime permissions:
        android.permission.CAMERA: granted=false, flags=[ USER_SET ]
        android.permission.RECORD_AUDIO: granted=true, flags=[ USER_SET ]
"""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.runner = Mock()
        self.manager = PermissionProfileManager("adb-test", runner=self.runner)

    def tearDown(self):
        self.temp.cleanup()

    def test_parser_reads_only_selected_android_user(self):
        requested, runtime = self.manager.parse_package_dump(self.DUMP, "10")
        self.assertIn("android.permission.CAMERA", requested)
        self.assertEqual(runtime["android.permission.CAMERA"], False)
        self.assertEqual(runtime["android.permission.RECORD_AUDIO"], True)

    def test_parser_does_not_mix_user_zero_into_work_profile(self):
        _, runtime = self.manager.parse_package_dump(self.DUMP, "10")
        self.assertNotEqual(runtime["android.permission.CAMERA"], True)

    def test_parser_rejects_missing_user(self):
        with self.assertRaises(PermissionProfileError):
            self.manager.parse_package_dump(self.DUMP, "12")

    def test_parser_requires_user_scoped_runtime_section(self):
        dump = """requested permissions:\n  android.permission.CAMERA\nUser 10:\n  install permissions:\n    android.permission.INTERNET: granted=true\n"""
        with self.assertRaises(PermissionProfileError):
            self.manager.parse_package_dump(dump, "10")

    def test_parser_allows_package_with_no_requested_runtime_permissions(self):
        dump = """Package [com.example.app]:\n  requested permissions:\n  User 10:\n    install permissions:\n      android.permission.INTERNET: granted=true\n"""
        self.assertEqual(self.manager.parse_package_dump(dump, "10"), ((), {}))

    def test_appops_parser_extracts_known_modes_only(self):
        output = """CAMERA: allow; time=+1h23m
SYSTEM_ALERT_WINDOW: ignore; rejectTime=+2m
WRITE_SETTINGS: default
SOME_UNKNOWN: enabled
"""
        parsed = self.manager.parse_app_ops(output)
        self.assertEqual(parsed, {
            "CAMERA": "allow",
            "SYSTEM_ALERT_WINDOW": "ignore",
            "WRITE_SETTINGS": "default",
        })

    def test_capture_is_serial_and_user_scoped(self):
        self.runner.side_effect = [
            subprocess.CompletedProcess([], 0, "package:com.example.app\n", ""),
            subprocess.CompletedProcess([], 0, self.DUMP, ""),
            subprocess.CompletedProcess([], 0, "CAMERA: allow; time=+1h\n", ""),
            subprocess.CompletedProcess([], 0, "Pixel test", ""),
            subprocess.CompletedProcess([], 0, "15", ""),
        ]
        profile = self.manager.capture("SERIAL", "com.example.app", "10")
        self.assertEqual(profile.source_user_id, "10")
        self.assertEqual(profile.runtime_permissions["android.permission.CAMERA"], False)
        self.assertEqual(profile.app_ops["CAMERA"], "allow")
        self.assertEqual(self.runner.call_args_list[0].args[0], [
            "adb-test", "-s", "SERIAL", "shell", "pm", "list", "packages", "--user", "10"
        ])

    def test_capture_rejects_package_not_installed_for_user(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "package:com.other.app\n", "")
        with self.assertRaises(PermissionProfileError):
            self.manager.capture("SERIAL", "com.example.app", "10")
        self.assertEqual(self.runner.call_count, 1)

    def test_capture_falls_back_to_legacy_appops_command(self):
        self.runner.side_effect = [
            subprocess.CompletedProcess([], 0, "package:com.example.app\n", ""),
            subprocess.CompletedProcess([], 0, self.DUMP, ""),
            subprocess.CompletedProcess([], 1, "", "unknown cmd"),
            subprocess.CompletedProcess([], 0, "CAMERA: foreground\n", ""),
            subprocess.CompletedProcess([], 0, "Pixel", ""),
            subprocess.CompletedProcess([], 0, "14", ""),
        ]
        profile = self.manager.capture("SERIAL", "com.example.app", "0")
        self.assertEqual(profile.app_ops["CAMERA"], "foreground")
        self.assertEqual(self.runner.call_count, 6)

    def test_encrypted_profile_round_trip(self):
        profile = PermissionProfile(
            package="com.example.app",
            source_serial="SERIAL",
            source_model="Pixel test",
            android_release="15",
            source_user_id="10",
            created_at="2026-12-24T00:00:00+00:00",
            runtime_permissions={"android.permission.CAMERA": True},
            app_ops={"CAMERA": "allow"},
            warnings=("test warning",),
        )
        manager = PermissionProfileManager("adb-test", vault_manager=SecureVaultManager())
        vault = self.root / "profile.acidvault"
        manager.export_encrypted(profile, vault, "long secure passphrase")
        imported = manager.import_encrypted(vault, "long secure passphrase")
        self.assertEqual(imported, profile)

    def test_encrypted_profile_rejects_wrong_password(self):
        profile = PermissionProfile(
            package="com.example.app", source_serial="SERIAL", source_model="Pixel",
            android_release="15", source_user_id="0", created_at="now",
            runtime_permissions={}, app_ops={},
        )
        manager = PermissionProfileManager("adb-test", vault_manager=SecureVaultManager())
        vault = self.root / "profile.acidvault"
        manager.export_encrypted(profile, vault, "long secure passphrase")
        with self.assertRaises(PermissionProfileError):
            manager.import_encrypted(vault, "wrong long passphrase")

    def test_export_requires_acidvault_extension_and_no_overwrite(self):
        profile = PermissionProfile(
            package="com.example.app", source_serial="SERIAL", source_model="Pixel",
            android_release="15", source_user_id="0", created_at="now",
            runtime_permissions={}, app_ops={},
        )
        manager = PermissionProfileManager("adb-test", vault_manager=SecureVaultManager())
        with self.assertRaises(PermissionProfileError):
            manager.export_encrypted(profile, self.root / "profile.zip", "long secure passphrase")
        existing = self.root / "profile.acidvault"
        existing.write_bytes(b"not overwritable")
        with self.assertRaises(PermissionProfileError):
            manager.export_encrypted(profile, existing, "long secure passphrase")
        self.assertEqual(existing.read_bytes(), b"not overwritable")

    def test_profile_validation_rejects_invalid_package_and_permission(self):
        payload = {
            "format": "acid-flash-permission-profile", "version": 1,
            "package": "com.example.app",
            "source": {"serial": "SERIAL", "model": "Pixel", "android_release": "15", "user_id": "0"},
            "created_at": "now",
            "runtime_permissions": {"not-a-permission": True},
            "app_ops": {}, "warnings": [],
        }
        with self.assertRaises(PermissionProfileError):
            self.manager.validate_profile_dict(payload)

    def test_restore_grants_and_revokes_only_target_declared_permissions(self):
        self.runner.side_effect = [
            subprocess.CompletedProcess([], 0, "package:com.example.app\n", ""),
            subprocess.CompletedProcess([], 0, self.DUMP, ""),
            subprocess.CompletedProcess([], 0, "", ""),
            subprocess.CompletedProcess([], 0, "", ""),
            subprocess.CompletedProcess([], 0, "", ""),
        ]
        profile = PermissionProfile(
            package="com.example.app", source_serial="OLD", source_model="Pixel",
            android_release="14", source_user_id="0", created_at="now",
            runtime_permissions={
                "android.permission.CAMERA": True,
                "android.permission.RECORD_AUDIO": False,
                "android.permission.READ_SMS": True,
            },
            app_ops={"CAMERA": "allow"},
        )
        report = self.manager.restore("NEW", profile, "10")
        self.assertEqual(report.applied, 3)
        self.assertEqual(report.skipped, 1)
        calls = [call.args[0] for call in self.runner.call_args_list]
        self.assertIn(["adb-test", "-s", "NEW", "shell", "pm", "grant", "--user", "10", "com.example.app", "android.permission.CAMERA"], calls)
        self.assertIn(["adb-test", "-s", "NEW", "shell", "pm", "revoke", "--user", "10", "com.example.app", "android.permission.RECORD_AUDIO"], calls)
        self.assertIn(["adb-test", "-s", "NEW", "shell", "cmd", "appops", "set", "--user", "10", "com.example.app", "CAMERA", "allow"], calls)

    def test_restore_checks_target_package_before_changing_anything(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "package:com.other.app\n", "")
        profile = PermissionProfile(
            package="com.example.app", source_serial="OLD", source_model="Pixel",
            android_release="14", source_user_id="0", created_at="now",
            runtime_permissions={"android.permission.CAMERA": True}, app_ops={},
        )
        with self.assertRaises(PermissionProfileError):
            self.manager.restore("NEW", profile, "0")
        self.assertEqual(self.runner.call_count, 1)

    def test_restore_skips_permissions_not_declared_by_target_version(self):
        self.runner.side_effect = [
            subprocess.CompletedProcess([], 0, "package:com.example.app\n", ""),
            subprocess.CompletedProcess([], 0, self.DUMP.replace("android.permission.CAMERA", "android.permission.CAMERA"), ""),
            subprocess.CompletedProcess([], 0, "", ""),
        ]
        profile = PermissionProfile(
            package="com.example.app", source_serial="OLD", source_model="Pixel",
            android_release="14", source_user_id="0", created_at="now",
            runtime_permissions={"android.permission.SEND_SMS": True}, app_ops={},
        )
        report = self.manager.restore("NEW", profile, "10")
        self.assertEqual(report.applied, 0)
        self.assertEqual(report.skipped, 1)
        self.assertEqual(self.runner.call_count, 2)

    def test_restore_records_android_rejections_without_aborting_report(self):
        self.runner.side_effect = [
            subprocess.CompletedProcess([], 0, "package:com.example.app\n", ""),
            subprocess.CompletedProcess([], 0, self.DUMP, ""),
            subprocess.CompletedProcess([], 1, "", "Operation not allowed"),
        ]
        profile = PermissionProfile(
            package="com.example.app", source_serial="OLD", source_model="Pixel",
            android_release="14", source_user_id="0", created_at="now",
            runtime_permissions={"android.permission.CAMERA": True}, app_ops={},
        )
        report = self.manager.restore("NEW", profile, "0")
        self.assertEqual(report.failed, 1)
        self.assertIn("Operation not allowed", report.actions[0].detail)

    def test_invalid_serial_and_user_are_rejected(self):
        with self.assertRaises(PermissionProfileError):
            self.manager.capture("SERIAL;id", "com.example.app", "0")
        with self.assertRaises(PermissionProfileError):
            self.manager.capture("SERIAL", "com.example.app", "10;pm")
        self.runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
