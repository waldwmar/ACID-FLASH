import unittest
from src.core.lock_service_center import LockServiceCenter

class LockServiceCenterTests(unittest.TestCase):
    def test_detects_frp_without_bypass(self):
        report = LockServiceCenter.analyze("FRP_LOCK: PRESENT", "Pixel", True)
        item = next(x for x in report.findings if x.lock_type.startswith("FRP"))
        self.assertEqual(item.status, "INDICATOR_FOUND")
        self.assertEqual(item.automated_bypass, "NOT_SUPPORTED")
        self.assertIn("Google", item.authorized_resolution)

    def test_detects_activation_and_mdm(self):
        report = LockServiceCenter.analyze("Activation Lock enabled\nDevice Owner: com.company.mdm")
        self.assertTrue(any(x.lock_type == "Apple Activation Lock" and x.status == "INDICATOR_FOUND" for x in report.findings))
        self.assertTrue(any(x.lock_type == "MDM / Device Policy" and x.status == "INDICATOR_FOUND" for x in report.findings))

    def test_bootloader_state(self):
        report = LockServiceCenter.analyze("Device unlocked: true")
        item = next(x for x in report.findings if x.lock_type == "Bootloader")
        self.assertEqual(item.status, "UNLOCKED")

    def test_no_evidence_is_not_claimed_unlocked(self):
        report = LockServiceCenter.analyze("ordinary log line")
        self.assertTrue(any(x.status == "NOT_DETECTED_IN_SUPPLIED_EVIDENCE" for x in report.findings))

    def test_input_limit(self):
        with self.assertRaises(ValueError):
            LockServiceCenter.analyze("x" * 2_000_001)

    def test_secret_redaction(self):
        report = LockServiceCenter.analyze("FRP_LOCK: PRESENT\nBearer: abc123")
        joined = report.to_text()
        self.assertNotIn("abc123", joined)

if __name__ == "__main__":
    unittest.main()
