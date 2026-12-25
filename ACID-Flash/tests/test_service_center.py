import tempfile
import unittest
from pathlib import Path

from src.core.service_center import (
    CHECK_RESULTS,
    RISK_STATUSES,
    ServiceCenter,
    ServiceCenterError,
    is_valid_imei,
)


class ServiceCenterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        base = Path(self.temp.name)
        self.store = ServiceCenter(base / "service.sqlite3", base / "attachments")

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def create_ticket(self, **overrides):
        args = {
            "category": "repair", "device_type": "phone", "manufacturer": "Google",
            "model": "Pixel 8", "serial": "SN-12345", "imei1": "490154203237518",
            "owner_name": "Test Customer", "issue_reported": "Cracked screen",
            "authorization_received": True, "operator": "technician",
        }
        args.update(overrides)
        return self.store.create_ticket(**args)

    def test_imei_luhn(self):
        self.assertTrue(is_valid_imei("490154203237518"))
        self.assertFalse(is_valid_imei("490154203237519"))
        self.assertFalse(is_valid_imei("123"))
        self.assertFalse(is_valid_imei("49015420323751A"))

    def test_create_ticket_initializes_checklist_and_audit(self):
        code = self.create_ticket()
        ticket = self.store.get_ticket(code)
        self.assertEqual(ticket["status"], "RECEIVED")
        self.assertGreaterEqual(len(ticket["checks"]), 30)
        self.assertEqual(ticket["events"][0]["event_type"], "TICKET_CREATED")

    def test_rejects_bad_imei(self):
        with self.assertRaises(ServiceCenterError):
            self.create_ticket(imei1="490154203237519")

    def test_requires_device_identity(self):
        with self.assertRaises(ServiceCenterError):
            self.store.create_ticket(model="Pixel", manufacturer="Google")

    def test_duplicate_device_lookup(self):
        first = self.create_ticket()
        self.create_ticket(serial="SN-999", imei1="356938035643809")
        duplicates = self.store.find_duplicate_device(imei="490154203237518")
        self.assertEqual(len(duplicates), 1)
        self.assertEqual(duplicates[0]["ticket_code"], first)

    def test_status_graph_and_audit_event(self):
        code = self.create_ticket()
        self.store.update_status(code, "DIAGNOSIS", operator="tech")
        self.store.update_status(code, "IN_REPAIR", operator="tech")
        self.store.update_status(code, "QUALITY_CHECK", operator="tech")
        self.store.update_status(code, "READY", operator="tech")
        self.store.update_status(code, "DELIVERED", operator="tech")
        self.assertEqual(self.store.get_ticket(code)["status"], "DELIVERED")
        with self.assertRaises(ServiceCenterError):
            self.store.update_status(code, "IN_REPAIR", operator="tech")

    def test_rejects_invalid_status_transition(self):
        code = self.create_ticket()
        with self.assertRaises(ServiceCenterError):
            self.store.update_status(code, "DELIVERED", operator="tech")

    def test_record_check_and_grade(self):
        code = self.create_ticket()
        self.store.record_check(code, "display", "FAIL", note="Cracked glass", operator="tech")
        self.store.set_grade(code, "C", notes="Visible screen damage", operator="tech")
        ticket = self.store.get_ticket(code)
        display = next(row for row in ticket["checks"] if row["code"] == "display")
        self.assertEqual(display["result"], "FAIL")
        self.assertEqual(ticket["grade"], "C")

    def test_unknown_check_is_rejected(self):
        code = self.create_ticket()
        with self.assertRaises(ServiceCenterError):
            self.store.record_check(code, "made_up", "PASS")

    def test_work_item_and_estimates(self):
        code = self.create_ticket()
        self.store.add_work_item(code, "PART", "Display assembly", quantity=1, unit_cost=90, unit_price=140, operator="tech")
        ticket = self.store.get_ticket(code)
        self.assertEqual(ticket["work_items"][0]["description"], "Display assembly")
        self.assertEqual(ticket["work_items"][0]["unit_price"], 140)

    def test_external_check_requires_provider_for_decisive_result(self):
        code = self.create_ticket()
        with self.assertRaises(ServiceCenterError):
            self.store.record_risk_check(code, "", "IMEI_BLACKLIST", "CLEAR")
        self.store.record_risk_check(code, "GSMA Device Check", "IMEI_BLACKLIST", "INCONCLUSIVE", details="No API credentials", operator="tech")
        self.assertEqual(self.store.get_ticket(code)["risk_checks"][0]["status"], "INCONCLUSIVE")

    def test_attachment_copy_and_hash(self):
        code = self.create_ticket()
        source = Path(self.temp.name) / "front.png"
        source.write_bytes(b"not a real png but test bytes")
        record = self.store.add_attachment(code, source, stage="INTAKE", caption="Front view", operator="tech")
        self.assertTrue(Path(record["path"]).exists())
        self.assertEqual(len(record["sha256"]), 64)

    def test_attachment_rejects_unknown_file_type(self):
        code = self.create_ticket()
        source = Path(self.temp.name) / "payload.exe"
        source.write_bytes(b"x")
        with self.assertRaises(ServiceCenterError):
            self.store.add_attachment(code, source)

    def test_search_and_dashboard(self):
        self.create_ticket()
        self.create_ticket(category="buyback", serial="OTHER-SERIAL", imei1="356938035643809")
        self.assertEqual(len(self.store.list_tickets(query="Pixel")), 2)
        summary = self.store.dashboard()
        self.assertEqual(summary["TOTAL"], 2)
        self.assertEqual(summary["OPEN"], 2)

    def test_html_report_contains_clear_disclaimer(self):
        code = self.create_ticket()
        output = Path(self.temp.name) / "report.html"
        self.store.export_html(code, output)
        report = output.read_text(encoding="utf-8")
        self.assertIn("není nezávislou certifikací", report.casefold())
        self.assertIn(code, report)

    def test_events_are_append_only(self):
        code = self.create_ticket()
        ticket_id = self.store._ticket_id(code)
        with self.assertRaises(Exception):
            self.store._conn.execute("UPDATE events SET details='tampered' WHERE ticket_id=?", (ticket_id,))


if __name__ == "__main__":
    unittest.main()
