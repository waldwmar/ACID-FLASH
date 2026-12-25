from __future__ import annotations

import unittest

from src.core.bugreport_compare import compare_bugreports
from src.core.bugreport_inspector import BugreportReport


def report(name, metadata=None, sections=(), counts=None):
    return BugreportReport(
        archive_name=name,
        text_member=f"{name}.txt",
        archive_size=100,
        text_size=80,
        archive_sha256="0" * 64,
        metadata=tuple((metadata or {"Model": "Pixel 7", "Výrobce": "Google", "Codename": "panther", "Android": "14"}).items()),
        sections=tuple(sections),
        issue_counts=tuple((counts or {"ANR": 1, "Java crash": 2}).items()),
        warnings=(),
    )


class BugreportCompareTests(unittest.TestCase):
    def test_detects_reduced_and_increased_issue_counts(self):
        before = report("before", counts={"ANR": 3, "Java crash": 1})
        after = report("after", counts={"ANR": 1, "Java crash": 4})
        result = compare_bugreports(before, after)
        deltas = {item.label: item.delta for item in result.issue_deltas}
        self.assertEqual(deltas["ANR"], -2)
        self.assertEqual(deltas["Java crash"], 3)

    def test_detects_build_metadata_changes(self):
        before = report("before", metadata={"Model": "Pixel 7", "Výrobce": "Google", "Codename": "panther", "Android": "14"})
        after = report("after", metadata={"Model": "Pixel 7", "Výrobce": "Google", "Codename": "panther", "Android": "15"})
        result = compare_bugreports(before, after)
        self.assertEqual(result.metadata_changes, (("Android", "14", "15"),))
        self.assertFalse(result.identity_mismatch)

    def test_warns_when_device_identity_does_not_match(self):
        before = report("before")
        after = report("after", metadata={"Model": "Pixel 8", "Výrobce": "Google", "Codename": "shiba"})
        result = compare_bugreports(before, after)
        self.assertTrue(result.identity_mismatch)
        self.assertIn("Identita zařízení se mezi reporty liší", result.render_text())

    def test_missing_identity_metadata_does_not_create_false_mismatch(self):
        before = report("before", metadata={"Model": "Nezjištěno"})
        after = report("after", metadata={"Model": "Pixel 7"})
        self.assertFalse(compare_bugreports(before, after).identity_mismatch)

    def test_detects_added_and_removed_diagnostic_sections(self):
        result = compare_bugreports(
            report("before", sections=("Baterie", "Paměť RAM")),
            report("after", sections=("Baterie", "Konektivita")),
        )
        self.assertEqual(result.added_sections, ("Konektivita",))
        self.assertEqual(result.removed_sections, ("Paměť RAM",))

    def test_rendered_report_explains_delta_direction_and_heuristics(self):
        result = compare_bugreports(
            report("before", counts={"ANR": 3}),
            report("after", counts={"ANR": 1}),
        )
        rendered = result.render_text()
        self.assertIn("ANR: 3 → 1 (-2)", rendered)
        self.assertIn("kladný rozdíl znamená více", rendered)
        self.assertIn("pouze lokální a read-only", rendered)

    def test_requires_two_inspector_reports(self):
        with self.assertRaises(TypeError):
            compare_bugreports("before", "after")

    def test_same_report_has_zero_issue_deltas(self):
        item = report("same", counts={"ANR": 2})
        result = compare_bugreports(item, item)
        self.assertEqual(result.changed_metadata_count, 0)
        self.assertEqual(result.changed_issue_categories, 0)
        self.assertTrue(all(delta.delta == 0 for delta in result.issue_deltas))


if __name__ == "__main__":
    unittest.main()
