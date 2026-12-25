import hashlib

import pytest

from service_core.usb_inventory import parse_pnp_instance, parse_pnp_rows
from service_core.firmware_inspector import inspect_firmware_file, verify_sha256
from service_core.protection_status import (
    ProtectionType, ProtectionState, make_finding,
)


def test_parse_qualcomm_edl_pnp_instance():
    item = parse_pnp_instance(
        r"USB\VID_05C6&PID_9008\1234", "Qualcomm HS-USB QDLoader 9008", "OK"
    )
    assert item.vendor_id == "05C6"
    assert item.product_id == "9008"
    assert item.mode == "qualcomm_edl"


def test_unknown_usb_id_stays_unknown():
    item = parse_pnp_instance(r"USB\VID_FFFF&PID_0001\X")
    assert item.mode == "unknown"


def test_parse_pnp_rows_accepts_powershell_field_names():
    items = parse_pnp_rows([{
        "InstanceId": r"USB\VID_0E8D&PID_2001\X",
        "FriendlyName": "MediaTek PreLoader",
        "Status": "OK",
    }])
    assert len(items) == 1
    assert items[0].vendor_id == "0E8D"


def test_firmware_inspection_and_checksum(tmp_path):
    payload = b"ACID FLASH test image metadata only"
    target = tmp_path / "sample.img"
    target.write_bytes(payload)
    info = inspect_firmware_file(target, chunk_size=4)
    assert info.size_bytes == len(payload)
    assert info.sha256 == hashlib.sha256(payload).hexdigest()
    assert verify_sha256(info, info.sha256.upper())
    assert not verify_sha256(info, "0" * 64)


def test_missing_firmware_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        inspect_firmware_file(tmp_path / "missing.img")


def test_frp_finding_routes_to_authorized_recovery():
    finding = make_finding(
        ProtectionType.FRP, ProtectionState.PRESENT, "Setup wizard requests prior account"
    )
    assert finding.recommended_route == "previously_synced_google_account_or_manufacturer_support"
