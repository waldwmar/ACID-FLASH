import subprocess
import unittest

from src.core.lock_evidence_collector import LockEvidenceCollector


class LockEvidenceCollectorTests(unittest.TestCase):
    def test_adb_uses_fixed_read_only_allowlist(self):
        calls = []
        def runner(args, timeout=12):
            calls.append(args)
            return ("1" if "flash.locked" in " ".join(args) else "", "", 0)
        collector = LockEvidenceCollector("adb", "fastboot", runner)
        report = collector.collect("device-123", "ADB")
        self.assertEqual(len(report.captures), 5)
        self.assertTrue(all(call[0] == "adb" and "-s" in call for call in calls))
        self.assertFalse(any("reboot" in call or "erase" in call or "shell=True" in call for call in calls))

    def test_fastboot_collection_is_minimal(self):
        calls = []
        def runner(args, timeout=12):
            calls.append(args)
            return ("(bootloader) unlocked: yes", "", 0)
        report = LockEvidenceCollector(None, "fastboot", runner).collect("abc", "Fastboot")
        self.assertEqual(len(report.captures), 3)
        self.assertTrue(all("getvar" in call for call in calls))
        self.assertFalse(any("all" in call for call in calls))

    def test_sensitive_identifiers_are_redacted(self):
        safe = LockEvidenceCollector._redact("serialno: ABCD123456789012 imei=123456789012345 token=secret")
        self.assertNotIn("ABCD123456789012", safe)
        self.assertNotIn("123456789012345", safe)
        self.assertNotIn("secret", safe)

    def test_rejects_unknown_mode_and_bad_serial(self):
        collector = LockEvidenceCollector("adb", "fastboot", lambda *a, **k: ("", "", 0))
        with self.assertRaises(ValueError):
            collector.collect("abc", "shell")
        with self.assertRaises(ValueError):
            collector.collect("abc\nfastboot reboot", "ADB")

    def test_timeout_is_recorded_not_fatal(self):
        def runner(args, timeout=12):
            raise subprocess.TimeoutExpired(args, timeout)
        report = LockEvidenceCollector("adb", None, runner).collect("abc", "ADB")
        self.assertTrue(all(item.status == "TIMEOUT" for item in report.captures))


if __name__ == "__main__":
    unittest.main()
