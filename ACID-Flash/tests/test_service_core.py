import unittest
from src.service_core.detector import DeviceDetector
from src.service_core.models import DeviceIdentity, DeviceMode, ServiceCapability
from src.service_core.planner import OperationPlanner, OperationRequest, PlanStatus
from src.service_core.profiles import DeviceProfile, default_registry


class DeviceDetectorTests(unittest.TestCase):
    def test_qualcomm_edl_usb_id(self):
        self.assertEqual(DeviceDetector.classify_usb("05c6", "9008").mode, DeviceMode.QUALCOMM_EDL)

    def test_mediatek_brom_usb_id(self):
        self.assertEqual(DeviceDetector.classify_usb("0e8d", "0003").mode, DeviceMode.MEDIATEK_BROM)

    def test_unknown_usb_id_is_not_guessed(self):
        item = DeviceDetector.classify_usb("ffff", "1234")
        self.assertEqual(item.mode, DeviceMode.UNKNOWN)
        self.assertTrue(item.warnings)


class ProfileAndPlannerTests(unittest.TestCase):
    def test_fastboot_profile_is_matched(self):
        identity = DeviceIdentity(DeviceMode.FASTBOOT, manufacturer="Android", model="generic")
        self.assertTrue(default_registry().match(identity))

    def test_bootloader_unlock_requires_explicit_authorization(self):
        profile = DeviceProfile("test", "Android", supported_modes=(DeviceMode.FASTBOOT,),
            capabilities=frozenset({ServiceCapability.BOOTLOADER_UNLOCK}))
        identity = DeviceIdentity(DeviceMode.FASTBOOT, manufacturer="Android")
        result = OperationPlanner().plan(identity, profile, OperationRequest(ServiceCapability.BOOTLOADER_UNLOCK))
        self.assertEqual(result.status, PlanStatus.NEEDS_AUTHORIZATION)

    def test_frp_bypass_is_blocked(self):
        profile = DeviceProfile("test", "Android", supported_modes=(DeviceMode.ADB,),
            capabilities=frozenset({ServiceCapability.FRP_RECOVERY}))
        identity = DeviceIdentity(DeviceMode.ADB, manufacturer="Android")
        result = OperationPlanner().plan(identity, profile, OperationRequest(ServiceCapability.FRP_RECOVERY, True, True))
        self.assertEqual(result.status, PlanStatus.BLOCKED)


if __name__ == "__main__":
    unittest.main()
