from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from src.core.bugreport_inspector import BugreportInspector, BugreportInspectorError


SAMPLE = """Build fingerprint: 'google/panther/panther:14/UP1A/123:user/release-keys'
[ro.product.model]: [Pixel 7]
[ro.product.manufacturer]: [Google]
[ro.product.device]: [panther]
[ro.build.version.release]: [14]
[ro.build.version.sdk]: [34]
[ro.build.version.security_patch]: [2026-11-05]
DUMP OF SERVICE battery:
  level: 88
DUMP OF SERVICE meminfo:
SYSTEM LOG:
12-25 12:00:00.001  1234  1234 E AndroidRuntime: FATAL EXCEPTION: main
12-25 12:00:00.002  1234  1234 E ActivityManager: ANR in com.example.app
12-25 12:00:00.003  1234  1234 F libc: Fatal signal 11 (SIGSEGV)
12-25 12:00:00.004  1234  1234 E AndroidRuntime: java.lang.OutOfMemoryError: failed
12-25 12:00:00.005  1234  1234 W ActivityManager: Permission Denial: opening provider
12-25 12:00:00.006  1234  1234 E Watchdog: WATCHDOG KILLING SYSTEM PROCESS
"""


class BugreportInspectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.inspector = BugreportInspector()

    def tearDown(self):
        self.temp.cleanup()

    def _zip(self, name="bugreport-sample.zip", member="bugreport-sample.txt", content=SAMPLE):
        target = self.root / name
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(member, content)
        return target

    def test_reads_bugreport_and_extracts_device_metadata(self):
        path = self._zip()
        report = self.inspector.inspect(path)
        metadata = dict(report.metadata)
        self.assertEqual(metadata["Model"], "Pixel 7")
        self.assertEqual(metadata["Výrobce"], "Google")
        self.assertEqual(metadata["Codename"], "panther")
        self.assertEqual(metadata["Android"], "14")
        self.assertEqual(metadata["Bezpečnostní záplata"], "2026-11-05")
        self.assertEqual(report.text_member, "bugreport-sample.txt")
        self.assertEqual(len(report.archive_sha256), 64)

    def test_detects_diagnostics_sections_and_issue_counts(self):
        report = self.inspector.inspect(self._zip())
        self.assertIn("Baterie", report.sections)
        self.assertIn("Paměť RAM", report.sections)
        self.assertIn("Systémový Logcat", report.sections)
        self.assertEqual(dict(report.issue_counts)["Java FATAL EXCEPTION"], 1)
        self.assertEqual(report.issue_total, 6)
        self.assertIn("orientační", report.render_text())

    def test_prefers_named_bugreport_text_over_other_text_files(self):
        target = self.root / "multi.zip"
        with zipfile.ZipFile(target, "w") as archive:
            archive.writestr("notes.txt", "not the report")
            archive.writestr("bugreport-device.txt", SAMPLE)
        self.assertEqual(self.inspector.inspect(target).text_member, "bugreport-device.txt")

    def test_non_zip_missing_file_and_wrong_extension_are_rejected(self):
        missing = self.root / "missing.zip"
        with self.assertRaises(BugreportInspectorError):
            self.inspector.inspect(missing)
        text = self.root / "not-a-zip.txt"
        text.write_text("x", encoding="utf-8")
        with self.assertRaises(BugreportInspectorError):
            self.inspector.inspect(text)
        fake = self.root / "broken.zip"
        fake.write_bytes(b"not a zip")
        with self.assertRaises(BugreportInspectorError):
            self.inspector.inspect(fake)

    def test_rejects_archive_path_traversal(self):
        target = self.root / "unsafe.zip"
        with zipfile.ZipFile(target, "w") as archive:
            archive.writestr("../evil.txt", SAMPLE)
        with self.assertRaisesRegex(BugreportInspectorError, "nebezpečnou cestu"):
            self.inspector.inspect(target)

    def test_rejects_excessive_member_count_and_uncompressed_size(self):
        target = self.root / "too-many.zip"
        with zipfile.ZipFile(target, "w") as archive:
            for index in range(4):
                archive.writestr(f"file-{index}.dat", "x")
            archive.writestr("bugreport.txt", SAMPLE)
        old = self.inspector.MAX_MEMBERS
        self.inspector.MAX_MEMBERS = 2
        try:
            with self.assertRaisesRegex(BugreportInspectorError, "20 000"):
                self.inspector.inspect(target)
        finally:
            self.inspector.MAX_MEMBERS = old

        target2 = self.root / "too-large-expanded.zip"
        with zipfile.ZipFile(target2, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.writestr("bugreport.txt", SAMPLE)
            archive.writestr("large.bin", b"x" * 1024)
        old = self.inspector.MAX_TOTAL_UNCOMPRESSED_BYTES
        self.inspector.MAX_TOTAL_UNCOMPRESSED_BYTES = 100
        try:
            with self.assertRaisesRegex(BugreportInspectorError, "256 MB"):
                self.inspector.inspect(target2)
        finally:
            self.inspector.MAX_TOTAL_UNCOMPRESSED_BYTES = old

    def test_rejects_oversized_archive_and_text_report(self):
        target = self._zip()
        old = self.inspector.MAX_ARCHIVE_BYTES
        self.inspector.MAX_ARCHIVE_BYTES = 1
        try:
            with self.assertRaisesRegex(BugreportInspectorError, "512 MB"):
                self.inspector.inspect(target)
        finally:
            self.inspector.MAX_ARCHIVE_BYTES = old

        old_text = self.inspector.MAX_TEXT_BYTES
        self.inspector.MAX_TEXT_BYTES = 5
        try:
            with self.assertRaisesRegex(BugreportInspectorError, "do 100 MB"):
                self.inspector.inspect(target)
        finally:
            self.inspector.MAX_TEXT_BYTES = old_text

    def test_archive_is_not_extracted_to_disk(self):
        path = self._zip(member="folder/bugreport.txt")
        before = set(self.root.rglob("*"))
        self.inspector.inspect(path)
        after = set(self.root.rglob("*"))
        self.assertEqual(before, after)

    def test_reports_unknown_metadata_instead_of_guessing(self):
        report = self.inspector.inspect(self._zip(content="SYSTEM LOG:\nno metadata here"))
        self.assertEqual(dict(report.metadata)["Model"], "Nezjištěno")

    def test_extracts_advanced_findings_with_bounded_evidence(self):
        advanced = """DUMP OF SERVICE activity:
10-01 10:00:00.001 E ActivityManager: am_anr: ANR in com.example.app
10-01 10:00:00.002 E system_server: deadlock detected waiting to lock <0x1234>
10-01 10:00:00.003 I lmkd: Killing 1234 com.example.app to free 512kB
10-01 10:00:00.004 I ActivityManager: am_proc_start: com.example.app
10-01 10:00:00.005 W PowerManager: PARTIAL_WAKE_LOCK held by com.example.app
10-01 10:00:00.006 W thermalservice: Thermal Status: SEVERE thermal throttling
10-01 10:00:00.007 I ConnectivityService: NetworkMonitor validation failed
10-01 10:00:00.008 I BroadcastQueue: historical broadcasts include com.example.app
"""
        report = self.inspector.inspect(self._zip(content=advanced))
        findings = {item.category: item for item in report.findings}
        expected = {
            "ANR / nereagující aplikace",
            "Deadlock / čekání zámků",
            "Nízká paměť / ukončování procesů",
            "Životní cyklus procesů",
            "Spotřeba / wakelocky",
            "Tepelný stav",
            "Síťová konektivita",
            "Broadcasty",
        }
        self.assertTrue(expected.issubset(findings))
        self.assertTrue(all(len(item.evidence) <= 3 for item in findings.values()))
        self.assertIn("DŮKAZY A ROZŠÍŘENÉ NÁLEZY", report.render_text())
        self.assertIn("waiting to lock", report.render_text())

    def test_normal_service_headers_and_mutex_metadata_do_not_create_fault_findings(self):
        content = """DUMP OF SERVICE thermalservice:
DUMP OF SERVICE power:
DUMP OF SERVICE activity:
DALVIK THREADS (2):
  held mutexes= "mutator lock"(shared held)
  lmkd service started
"""
        report = self.inspector.inspect(self._zip(content=content))
        categories = {finding.category for finding in report.findings}
        self.assertNotIn("Tepelný stav", categories)
        self.assertNotIn("Deadlock / čekání zámků", categories)
        self.assertNotIn("Spotřeba / wakelocky", categories)
        self.assertNotIn("Nízká paměť / ukončování procesů", categories)

    def test_advanced_bugreport_sections_are_recognized(self):
        report = self.inspector.inspect(self._zip(content=(
            "DUMP OF SERVICE activity:\nDUMP OF SERVICE procstats:\n"
            "DUMP OF SERVICE batterystats:\nDUMP OF SERVICE broadcast:\n"
            "DUMP OF SERVICE connectivity:\nVM TRACES AT LAST ANR:\n"
        )))
        self.assertIn("Procesy a ActivityManager", report.sections)
        self.assertIn("Batterystats / spotřeba", report.sections)
        self.assertIn("Historie broadcastů", report.sections)
        self.assertIn("VM stack traces", report.sections)


if __name__ == "__main__":
    unittest.main()
