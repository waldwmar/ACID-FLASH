import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.core.remote_operations import (
    AndroidManagementClient,
    ManagedAndroidDevice,
    RemoteOperationsError,
    open_android_account_settings,
)


class FakeResponse:
    def __init__(self, value):
        self.value = json.dumps(value).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.value


class RemoteOperationsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.key = Path(self.temp.name) / "service-account.json"
        self.key.write_text('{"type":"service_account"}', encoding="utf-8")
        self.calls = []
        self.responses = []

        def fake_open(request, timeout=30):
            self.calls.append((request, timeout))
            if not self.responses:
                return FakeResponse({"name": "operation/default"})
            return FakeResponse(self.responses.pop(0))

        self.client = AndroidManagementClient(
            "enterprise-123", self.key, token_provider=lambda: "test-token", urlopen=fake_open
        )
        self.company_device = ManagedAndroidDevice(
            name="enterprises/enterprise-123/devices/device-abc",
            device_id="device-abc", manufacturer="Google", model="Pixel 8",
            serial_number="SERIAL123", management_mode="DEVICE_OWNER",
            ownership="COMPANY_OWNED", state="ACTIVE",
        )
        self.personal_work_device = ManagedAndroidDevice(
            name="enterprises/enterprise-123/devices/device-work",
            device_id="device-work", manufacturer="Samsung", model="Galaxy",
            serial_number="SERIALWORK", management_mode="PROFILE_OWNER",
            ownership="PERSONALLY_OWNED", state="ACTIVE",
        )

    def tearDown(self):
        self.temp.cleanup()

    def _last_payload(self):
        request, _timeout = self.calls[-1]
        return json.loads(request.data.decode("utf-8")) if request.data else None

    def test_enterprise_prefix_is_normalized(self):
        client = AndroidManagementClient(
            "enterprises/enterprise-123", self.key, token_provider=lambda: "x", urlopen=lambda *_a, **_k: FakeResponse({})
        )
        self.assertEqual(client.enterprise_id, "enterprise-123")

    def test_invalid_enterprise_id_rejected(self):
        with self.assertRaises(RemoteOperationsError):
            AndroidManagementClient("../other", self.key, token_provider=lambda: "x")

    def test_list_devices_paginates_and_maps_metadata(self):
        self.responses.extend([
            {"devices": [{
                "name": "enterprises/enterprise-123/devices/d1",
                "managementMode": "DEVICE_OWNER", "ownership": "COMPANY_OWNED", "state": "ACTIVE",
                "hardwareInfo": {"manufacturer": "Google", "model": "Pixel 8", "serialNumber": "s1"},
            }], "nextPageToken": "next"},
            {"devices": [{
                "name": "enterprises/enterprise-123/devices/d2",
                "managementMode": "PROFILE_OWNER", "ownership": "PERSONALLY_OWNED", "state": "ACTIVE",
            }]},
        ])
        rows = self.client.list_devices(page_size=1)
        self.assertEqual([x.device_id for x in rows], ["d1", "d2"])
        self.assertEqual(rows[0].display_name, "Google Pixel 8")
        self.assertEqual(len(self.calls), 2)

    def test_lock_command_is_sent(self):
        result = self.client.issue_command(self.personal_work_device, "LOCK")
        self.assertEqual(result.command_type, "LOCK")
        self.assertEqual(self._last_payload(), {"type": "LOCK"})
        self.assertIn("androidmanagement.googleapis.com", self.calls[-1][0].full_url)
        self.assertEqual(self.calls[-1][0].get_header("Authorization"), "Bearer test-token")

    def test_reset_password_requires_fully_managed_and_never_echoes_password(self):
        result = self.client.issue_command(self.company_device, "RESET_PASSWORD", new_password="Secret#123")
        self.assertEqual(self._last_payload()["newPassword"], "Secret#123")
        self.assertNotIn("Secret#123", repr(result))
        with self.assertRaises(RemoteOperationsError):
            self.client.issue_command(self.personal_work_device, "RESET_PASSWORD", new_password="Secret#123")

    def test_wipe_preserves_frp_when_selected(self):
        self.client.issue_command(
            self.company_device, "WIPE", preserve_frp_data=True, confirmation_device_id="device-abc"
        )
        self.assertEqual(self._last_payload(), {
            "type": "WIPE", "wipeParams": {"wipeDataFlags": ["PRESERVE_RESET_PROTECTION_DATA"]}
        })

    def test_wipe_clear_frp_uses_documented_default_only_for_company_owned(self):
        self.client.issue_command(
            self.company_device, "WIPE", preserve_frp_data=False, confirmation_device_id="device-abc"
        )
        self.assertEqual(self._last_payload(), {"type": "WIPE"})
        with self.assertRaises(RemoteOperationsError):
            self.client.issue_command(
                self.personal_work_device, "WIPE", preserve_frp_data=False, confirmation_device_id="device-work"
            )

    def test_wipe_requires_exact_device_confirmation(self):
        with self.assertRaises(RemoteOperationsError):
            self.client.issue_command(self.company_device, "WIPE", confirmation_device_id="wrong")

    def test_personal_profile_wipe_is_allowed_only_when_preserving_frp(self):
        self.client.issue_command(
            self.personal_work_device, "WIPE", preserve_frp_data=True, confirmation_device_id="device-work"
        )
        self.assertEqual(self._last_payload()["type"], "WIPE")

    def test_relinquish_ownership_requires_company_owned_profile_owner(self):
        company_profile = ManagedAndroidDevice(
            name="enterprises/enterprise-123/devices/cope",
            device_id="cope", manufacturer="Samsung", model="Galaxy",
            serial_number="COPE1", management_mode="PROFILE_OWNER",
            ownership="COMPANY_OWNED", state="ACTIVE",
        )
        self.client.issue_command(company_profile, "RELINQUISH_OWNERSHIP", confirmation_device_id="cope")
        self.assertEqual(self._last_payload(), {"type": "RELINQUISH_OWNERSHIP"})
        with self.assertRaises(RemoteOperationsError):
            self.client.issue_command(self.personal_work_device, "RELINQUISH_OWNERSHIP", confirmation_device_id="device-work")

    def test_unmanaged_or_foreign_device_is_rejected(self):
        foreign = ManagedAndroidDevice(
            name="enterprises/other/devices/x", device_id="x", manufacturer="", model="",
            serial_number="", management_mode="DEVICE_OWNER", ownership="COMPANY_OWNED", state="ACTIVE",
        )
        with self.assertRaises(RemoteOperationsError):
            self.client.issue_command(foreign, "LOCK")

    def test_get_operation_reads_only_enterprise_device_operation(self):
        self.responses.append({"name": "operation/abc", "done": True})
        value = self.client.get_operation("enterprises/enterprise-123/devices/device-abc/operations/op-1")
        self.assertTrue(value["done"])
        self.assertTrue(self.calls[-1][0].full_url.endswith("/devices/device-abc/operations/op-1"))

    def test_get_operation_rejects_foreign_or_invalid_resource_name(self):
        with self.assertRaises(RemoteOperationsError):
            self.client.get_operation("enterprises/other/devices/x/operations/y")

    @patch("src.core.remote_operations.subprocess.run")
    def test_open_android_account_settings_uses_adb_and_exact_serial(self, run):
        run.return_value.returncode = 0
        run.return_value.stdout = "Starting: Intent"
        run.return_value.stderr = ""
        text = open_android_account_settings("adb.exe", "ABC123")
        self.assertIn("Starting: Intent", text)
        args = run.call_args.args[0]
        self.assertEqual(args, ["adb.exe", "-s", "ABC123", "shell", "am", "start", "-a", "android.settings.SYNC_SETTINGS"])

    def test_open_android_account_settings_rejects_bad_serial(self):
        with self.assertRaises(RemoteOperationsError):
            open_android_account_settings("adb.exe", "../unauthorized")


if __name__ == "__main__":
    unittest.main()
