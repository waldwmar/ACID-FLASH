import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.apk_manager import APKManager, APKManagerError, APKInspection, APKSetInspection


class APKManagerBatchTests(unittest.TestCase):
    def setUp(self):
        self.manager = APKManager("adb-test")
        self.manager.inspect_apk = Mock(return_value=APKInspection(
            path=str(Path("demo.apk").resolve()), size=123, sha256="a" * 64,
            archive_entries=3, has_manifest=True,
        ))
        self.manager._require_device = Mock()
        self.manager.install_apk = Mock(side_effect=lambda serial, *a, **k: f"Success: {serial}")

    def test_batch_checks_all_devices_before_installing(self):
        self.manager.install_apk_batch(["PHONE-A", "PHONE-B"], "demo.apk")
        self.assertEqual([call.args[0] for call in self.manager._require_device.call_args_list], ["PHONE-A", "PHONE-B"])
        self.assertEqual([call.args[0] for call in self.manager.install_apk.call_args_list], ["PHONE-A", "PHONE-B"])

    def test_batch_continues_after_one_install_failure(self):
        self.manager.install_apk.side_effect = ["Success: PHONE-A", APKManagerError("signature mismatch"), "Success: PHONE-C"]
        results = self.manager.install_apk_batch(["PHONE-A", "PHONE-B", "PHONE-C"], "demo.apk")
        self.assertEqual([item.success for item in results], [True, False, True])
        self.assertIn("signature mismatch", results[1].message)
        self.assertEqual(self.manager.install_apk.call_count, 3)

    def test_batch_preflight_failure_stops_before_any_install(self):
        self.manager._require_device.side_effect = [None, APKManagerError("unauthorized")]
        with self.assertRaisesRegex(APKManagerError, "unauthorized"):
            self.manager.install_apk_batch(["PHONE-A", "PHONE-B"], "demo.apk")
        self.manager.install_apk.assert_not_called()

    def test_batch_rejects_empty_duplicates_bad_serial_and_over_limit(self):
        for targets in ([], ["PHONE-A", "PHONE-A"], ["bad serial"], [f"PHONE-{i}" for i in range(17)]):
            with self.subTest(targets=targets[:3]):
                with self.assertRaises(APKManagerError):
                    self.manager.install_apk_batch(targets, "demo.apk")
        self.manager._require_device.assert_not_called()
        self.manager.install_apk.assert_not_called()

    def test_batch_rejects_invalid_user_before_device_preflight(self):
        with self.assertRaises(APKManagerError):
            self.manager.install_apk_batch(["PHONE-A"], "demo.apk", user_id="not-a-user")
        self.manager._require_device.assert_not_called()
        self.manager.install_apk.assert_not_called()

    def test_split_batch_preflights_all_devices_then_reports_each_result(self):
        self.manager.inspect_apk_set = Mock(return_value=APKSetInspection(
            files=("base.apk", "split_config.arm64_v8a.apk"), package="com.example.app",
            split_names=("config.arm64_v8a",), total_size=500,
        ))
        self.manager.install_apk_set = Mock(side_effect=["Success: PHONE-A", APKManagerError("device offline")])
        results = self.manager.install_apk_set_batch(["PHONE-A", "PHONE-B"], ["base.apk", "split.apk"])
        self.assertEqual([item.success for item in results], [True, False])
        self.assertEqual(self.manager.install_apk_set.call_count, 2)
        self.assertEqual([call.args[0] for call in self.manager._require_device.call_args_list], ["PHONE-A", "PHONE-B"])

    def test_split_batch_does_not_install_if_any_preflight_fails(self):
        self.manager.inspect_apk_set = Mock(return_value=APKSetInspection(
            files=("base.apk", "split.apk"), package="com.example.app", split_names=("split",), total_size=500,
        ))
        self.manager._require_device.side_effect = [None, APKManagerError("offline")]
        self.manager.install_apk_set = Mock()
        with self.assertRaisesRegex(APKManagerError, "offline"):
            self.manager.install_apk_set_batch(["PHONE-A", "PHONE-B"], ["base.apk", "split.apk"])
        self.manager.install_apk_set.assert_not_called()


if __name__ == "__main__":
    unittest.main()
