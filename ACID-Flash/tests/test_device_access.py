import subprocess
import unittest
from unittest.mock import Mock

from src.core.device_access import AndroidDeviceAccess, DeviceAccessError


class DeviceAccessTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, "", ""))
        self.access = AndroidDeviceAccess("adb-test", self.runner)

    def test_user_action_creates_standard_guest_and_managed_profiles(self):
        self.access.user_action("SERIAL", "create", name="ACID User")
        self.assertEqual(self.runner.call_args.args[0], [
            "adb-test", "-s", "SERIAL", "shell", "pm", "create-user", "ACID User"
        ])
        self.access.user_action("SERIAL", "create", name="Guest", profile_type="guest")
        self.assertEqual(self.runner.call_args.args[0][-5:], ["shell", "pm", "create-user", "--guest", "Guest"])
        self.access.user_action("SERIAL", "create", name="Work", profile_type="managed", parent_user_id=0)
        self.assertEqual(self.runner.call_args.args[0][-7:], [
            "shell", "pm", "create-user", "--profileOf", "0", "--managed", "Work"
        ])

    def test_user_action_supports_remove_switch_start_and_stop(self):
        expected = {
            "remove": ["shell", "pm", "remove-user", "10"],
            "switch": ["shell", "am", "switch-user", "10"],
            "start": ["shell", "am", "start-user", "-w", "10"],
            "stop": ["shell", "am", "stop-user", "-w", "10"],
        }
        for action, suffix in expected.items():
            self.access.user_action("SERIAL", action, user_id=10)
            self.assertEqual(self.runner.call_args.args[0][3:], suffix)

    def test_user_action_supports_restricted_and_ephemeral_profiles(self):
        self.access.user_action("SERIAL", "create", name="Restricted", profile_type="restricted")
        self.assertEqual(self.runner.call_args.args[0][-4:], ["pm", "create-user", "--restricted", "Restricted"])
        self.access.user_action("SERIAL", "create", name="Temporary", profile_type="ephemeral")
        self.assertEqual(self.runner.call_args.args[0][-4:], ["pm", "create-user", "--ephemeral", "Temporary"])

    def test_user_action_rejects_bad_names_and_ids_before_adb(self):
        with self.assertRaises(DeviceAccessError):
            self.access.user_action("SERIAL", "create", name="bad;reboot")
        with self.assertRaises(DeviceAccessError):
            self.access.user_action("SERIAL", "remove", user_id="10;reboot")
        self.runner.assert_not_called()


    def test_user_management_supports_rename_and_guest_deletion(self):
        self.access.user_action("SERIAL", "rename", user_id=10, name="New Work")
        self.assertEqual(self.runner.call_args.args[0][-5:], ["shell", "pm", "rename-user", "10", "New Work"])
        self.access.user_action("SERIAL", "mark-guest-for-deletion", user_id=11)
        self.assertEqual(self.runner.call_args.args[0][-4:], ["shell", "pm", "mark-guest-for-deletion", "11"])

    def test_user_restrictions_can_be_read_set_and_cleared(self):
        self.access.user_action("SERIAL", "set-restriction", user_id=10,
                                restriction_key="no_config_wifi", restriction_value=True)
        self.assertEqual(self.runner.call_args.args[0][-7:], [
            "shell", "pm", "set-user-restriction", "--user", "10", "no_config_wifi", "true"
        ])
        self.access.user_action("SERIAL", "set-restriction", user_id=10,
                                restriction_key="no_config_wifi", restriction_value=False)
        self.assertEqual(self.runner.call_args.args[0][-1], "false")
        self.access.user_action("SERIAL", "get-restriction", user_id=10)
        self.assertEqual(self.runner.call_args.args[0][-5:], [
            "pm", "get-user-restriction", "--user", "10", "--all"
        ])
        self.access.user_action("SERIAL", "get-restriction", user_id=10, restriction_key="no_config_wifi")
        self.assertEqual(self.runner.call_args.args[0][-1], "no_config_wifi")

    def test_user_restriction_rejects_bad_key_and_non_boolean_value(self):
        with self.assertRaises(DeviceAccessError):
            self.access.user_action("SERIAL", "set-restriction", user_id=10,
                                    restriction_key="no_config_wifi;reboot", restriction_value=True)
        with self.assertRaises(DeviceAccessError):
            self.access.user_action("SERIAL", "set-restriction", user_id=10,
                                    restriction_key="no_config_wifi", restriction_value="true")
        self.runner.assert_not_called()

    def test_user_capacity_reads_current_and_max_users(self):
        self.runner.side_effect = [
            subprocess.CompletedProcess([], 0, "10\n", ""),
            subprocess.CompletedProcess([], 0, "4\n", ""),
            subprocess.CompletedProcess([], 0, "3\n", ""),
        ]
        result = self.access.user_capacity("SERIAL")
        self.assertEqual(result["current_user"], "10")
        self.assertEqual(result["max_users"], "4")
        self.assertEqual(result["max_running_users"], "3")

    def test_privilege_status_detects_existing_su(self):
        self.runner.side_effect = [
            subprocess.CompletedProcess([], 0, "uid=2000(shell) gid=2000(shell)\n", ""),
            subprocess.CompletedProcess([], 0, "uid=0(root) gid=0(root)\n", ""),
            subprocess.CompletedProcess([], 0, "0\n", ""),
        ]
        status = self.access.privilege_status("SERIAL")
        self.assertTrue(status.root_available)
        self.assertIn("uid=0(root)", status.root_identity)

    def test_adb_root_is_scoped_to_device(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "restarting adbd as root", "")
        result = self.access.adb_root("SERIAL")
        self.assertIn("root", result)
        self.assertEqual(self.runner.call_args.args[0], ["adb-test", "-s", "SERIAL", "root"])

    def test_permission_grant_and_revoke_use_pm(self):
        self.access.permission_action("SERIAL", "com.example.app", "android.permission.CAMERA", True)
        self.assertEqual(self.runner.call_args.args[0], [
            "adb-test", "-s", "SERIAL", "shell", "pm", "grant", "--user", "0",
            "com.example.app", "android.permission.CAMERA"
        ])
        self.access.permission_action("SERIAL", "com.example.app", "android.permission.CAMERA", False, 10)
        self.assertIn("revoke", self.runner.call_args.args[0])

    def test_appop_set_is_device_scoped(self):
        self.access.appop_action("SERIAL", "com.example.app", "SYSTEM_ALERT_WINDOW", "allow")
        self.assertEqual(self.runner.call_args.args[0], [
            "adb-test", "-s", "SERIAL", "shell", "cmd", "appops", "set", "--user", "0",
            "com.example.app", "SYSTEM_ALERT_WINDOW", "allow"
        ])

    def test_package_admin_has_no_third_party_only_gate(self):
        self.access.package_action("SERIAL", "com.android.settings", "force-stop")
        self.assertEqual(self.runner.call_args.args[0], [
            "adb-test", "-s", "SERIAL", "shell", "am", "force-stop", "--user", "0", "com.android.settings"
        ])
        self.access.package_action("SERIAL", "com.android.settings", "uninstall-user", keep_data=True)
        self.assertIn("-k", self.runner.call_args.args[0])
        self.access.package_action("SERIAL", "com.android.settings", "install-existing", user_id=10)
        self.assertEqual(self.runner.call_args.args[0][-6:], [
            "cmd", "package", "install-existing", "--user", "10", "com.android.settings"
        ])

    def test_appops_accepts_android_namespaced_operation_ids(self):
        self.access.appop_action("SERIAL", "com.example.app", "android:manage_external_storage", "allow")
        self.assertIn("android:manage_external_storage", self.runner.call_args.args[0])

    def test_root_shell_and_regular_shell_are_distinct(self):
        self.access.execute_shell("SERIAL", "getprop ro.build.version.release")
        self.assertEqual(self.runner.call_args.args[0][-2:], ["shell", "getprop ro.build.version.release"])
        self.access.execute_shell("SERIAL", "id", as_root=True)
        self.assertEqual(self.runner.call_args.args[0][-3:], ["su", "-c", "id"])

    def test_rejects_bad_inputs_before_adb(self):
        for args in (
            ("bad;serial", "com.example.app", "android.permission.CAMERA", True),
            ("SERIAL", "com.example;evil", "android.permission.CAMERA", True),
            ("SERIAL", "com.example.app", "android.permission.CAMERA;id", True),
        ):
            with self.assertRaises(DeviceAccessError):
                self.access.permission_action(*args)
        with self.assertRaises(DeviceAccessError):
            self.access.execute_shell("SERIAL", "\x00bad")
        self.runner.assert_not_called()

    def test_android_refusal_is_returned(self):
        self.runner.return_value = subprocess.CompletedProcess([], 1, "", "SecurityException: not grantable")
        with self.assertRaisesRegex(DeviceAccessError, "not grantable"):
            self.access.permission_action("SERIAL", "com.example.app", "android.permission.CAMERA", True)


    def test_list_users_parses_primary_and_work_profile(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "Users:\n  UserInfo{0:Owner:13} running\n  UserInfo{10:Work:30} running\n", "")
        users = self.access.list_users("SERIAL")
        self.assertEqual([(u.user_id, u.name, u.flags) for u in users], [("0", "Owner", "13"), ("10", "Work", "30")])

    def test_list_users_falls_back_to_cmd_user_list(self):
        results = [
            ("", "unsupported", 1),
            ("Users:\nUserInfo{0:Owner:13} running", "", 0),
        ]
        calls = []
        def runner(command, **kwargs):
            calls.append(command)
            out, err, code = results.pop(0)
            return subprocess.CompletedProcess(command, code, stdout=out, stderr=err)
        access = AndroidDeviceAccess("adb", runner=runner)
        users = access.list_users("SERIAL")
        self.assertEqual(users[0].user_id, "0")
        self.assertEqual(calls[1][-3:], ["cmd", "user", "list"])

    def test_list_users_supports_simplified_oem_output(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "Users:\n0: Owner\n10: Work profile\n", "")
        users = self.access.list_users("SERIAL")
        self.assertEqual([u.user_id for u in users], ["0", "10"])

    def test_list_users_empty_output_returns_empty_tuple(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "No users\n", "")
        self.assertEqual(self.access.list_users("SERIAL"), ())


if __name__ == "__main__":
    unittest.main()
