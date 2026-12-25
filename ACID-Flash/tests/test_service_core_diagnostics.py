import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.service_core.usb_inventory import parse_pnp_instance, parse_pnp_rows
from src.service_core.firmware_inspector import inspect_firmware_file, verify_sha256
from src.service_core.protection_status import (
    ProtectionType, ProtectionState, make_finding,
)


class UsbInventoryTests(unittest.TestCase):
    def test_parse_qualcomm_edl_pnp_instance(self):
        item = parse_pnp_instance(
            r"USB\VID_05C6&PID_9008\1234", "Qualcomm HS-USB QDLoader 9008", "OK"
        )
        self.assertEqual(item.vendor_id, "05C6")
        self.assertEqual(item.product_id, "9008")
        self.assertEqual(item.mode, "qualcomm_edl")

    def test_unknown_usb_id_stays_unknown(self):
        item = parse_pnp_instance(r"USB\VID_FFFF&PID_0001\X")
        self.assertEqual(item.mode, "unknown")

    def test_parse_pnp_rows_accepts_powershell_field_names(self):
        items = parse_pnp_rows([{
            "InstanceId": r"USB\VID_0E8D&PID_2001\X",
            "FriendlyName": "MediaTek PreLoader",
            "Status": "OK",
        }])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].vendor_id, "0E8D")
        self.assertEqual(items[0].mode, "mediatek_preloader")


class FirmwareInspectorTests(unittest.TestCase):
    def test_firmware_inspection_and_checksum(self):
        payload = b"ACID FLASH test image metadata only"
        with TemporaryDirectory() as directory:
            target = Path(directory) / "sample.img"
            target.write_bytes(payload)
            info = inspect_firmware_file(target, chunk_size=4)
        self.assertEqual(info.size_bytes, len(payload))
        self.assertEqual(info.sha256, hashlib.sha256(payload).hexdigest())
        self.assertTrue(verify_sha256(info, info.sha256.upper()))
        self.assertFalse(verify_sha256(info, "0" * 64))

    def test_missing_firmware_file_raises(self):
        with TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                inspect_firmware_file(Path(directory) / "missing.img")


class ProtectionStatusTests(unittest.TestCase):
    def test_frp_finding_routes_to_authorized_recovery(self):
        finding = make_finding(
            ProtectionType.FRP, ProtectionState.PRESENT,
            "Setup wizard requests prior account"
        )
        self.assertEqual(
            finding.recommended_route,
            "previously_synced_google_account_or_manufacturer_support",
        )


if __name__ == "__main__":
    unittest.main()
