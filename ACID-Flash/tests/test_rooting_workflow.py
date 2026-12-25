import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
import subprocess

from src.core.rooting_workflow import RootingWorkflow, RootingWorkflowError


def result(code=0, out="", err=""):
    return subprocess.CompletedProcess(args=[], returncode=code, stdout=out, stderr=err)


class RootingWorkflowTests(unittest.TestCase):
    def test_validate_android_boot_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "boot.img"
            image.write_bytes(b"ANDROID!" + b"\x00" * (600 * 1024))
            self.assertEqual(RootingWorkflow.validate_image(image), image.resolve())

    def test_validate_vendor_boot_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "vendor_boot.img"
            image.write_bytes(b"VNDRBOOT" + b"\x00" * (600 * 1024))
            self.assertEqual(RootingWorkflow.validate_image(image), image.resolve())

    def test_rejects_non_boot_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "system.img"
            image.write_bytes(b"not an android boot image" + b"\x00" * (600 * 1024))
            with self.assertRaises(RootingWorkflowError):
                RootingWorkflow.validate_image(image)

    def test_rejects_unknown_partition(self):
        workflow = RootingWorkflow("adb", "fastboot", runner=Mock())
        with self.assertRaises(RootingWorkflowError):
            workflow.flash_patched_image("SER123", "system", "boot.img")

    def test_hash_is_sha256(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.img"
            path.write_bytes(b"abc")
            self.assertEqual(RootingWorkflow.sha256(path), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_remote_path_must_be_in_shared_storage(self):
        workflow = RootingWorkflow("adb", "fastboot", runner=Mock())
        with self.assertRaises(RootingWorkflowError):
            workflow.pull_patched_image("SER123", "/data/system/secret", "/tmp/out.img")

    def test_fastboot_partition_discovery_lists_nonzero_candidates(self):
        runner = Mock(side_effect=[
            result(out="SER123 fastboot\n"),
            result(err="(bootloader) partition-size:init_boot: 0x02000000\n"),
            result(err="(bootloader) partition-size:boot: 0x04000000\n"),
            result(code=1, err="FAILED (unknown variable)"),
            result(err="(bootloader) partition-size:recovery: 0x01000000\n"),
        ])
        workflow = RootingWorkflow("adb", "fastboot", runner=runner)
        self.assertEqual(workflow.inspect_fastboot_partitions("SER123"), ["init_boot", "boot", "recovery"])

    def test_fastboot_partition_discovery_requires_selected_serial(self):
        runner = Mock(return_value=result(out="OTHER fastboot\n"))
        workflow = RootingWorkflow("adb", "fastboot", runner=runner)
        with self.assertRaisesRegex(RootingWorkflowError, "není připojeno"):
            workflow.inspect_fastboot_partitions("SER123")

    def test_flash_requires_partition_to_exist_on_selected_device(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "patched.img"
            image.write_bytes(b"ANDROID!" + b"\x00" * (600 * 1024))
            runner = Mock(side_effect=[
                result(out="SER123 fastboot\n"),
                result(err="(bootloader) unlocked: yes\n"),
                result(out="SER123 fastboot\n"),
                result(err="(bootloader) partition-size:init_boot: 0x02000000\n"),
                result(code=1, err="FAILED (unknown variable)"),
                result(err="(bootloader) partition-size:boot: 0x04000000\n"),
                result(code=1, err="FAILED (unknown variable)"),
                result(err="(bootloader) partition-size:vendor_boot: 0x01000000\n"),
                result(out="OKAY [  0.1s ]\nFinished. Total time: 0.1s\n"),
            ])
            workflow = RootingWorkflow("adb", "fastboot", runner=runner)
            with self.assertRaisesRegex(RootingWorkflowError, "nebyl na tomto zařízení potvrzen"):
                workflow.flash_patched_image("SER123", "vendor_boot", image)
            self.assertFalse(any(call.args[0][1:3] == ["flash", "vendor_boot"] for call in runner.call_args_list))

    def test_flash_uses_selected_serial_and_confirmed_partition(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "patched.img"
            image.write_bytes(b"ANDROID!" + b"\x00" * (600 * 1024))
            runner = Mock(side_effect=[
                result(out="SER123 fastboot\n"),
                result(err="(bootloader) unlocked: yes\n"),
                result(out="SER123 fastboot\n"),
                result(err="(bootloader) partition-size:init_boot: 0x02000000\n"),
                result(code=1, err="FAILED (unknown variable)"),
                result(err="(bootloader) partition-size:boot: 0x04000000\n"),
                result(code=1, err="FAILED (unknown variable)"),
                result(err="(bootloader) partition-size:init_boot: 0x02000000\n"),
                result(out="OKAY [  0.1s ]\nFinished. Total time: 0.1s\n"),
            ])
            workflow = RootingWorkflow("adb", "fastboot", runner=runner)
            result_data = workflow.flash_patched_image("SER123", "init_boot", image)
            self.assertEqual(result_data["partition"], "init_boot")
            flash_call = runner.call_args_list[-1].args[0]
            self.assertEqual(flash_call[:4], ["fastboot", "-s", "SER123", "flash"])
            self.assertEqual(flash_call[4], "init_boot")

    def test_flash_rejects_image_larger_than_partition(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "patched.img"
            image.write_bytes(b"ANDROID!" + b"\x00" * (600 * 1024))
            runner = Mock(side_effect=[
                result(out="SER123 fastboot\n"),
                result(err="(bootloader) unlocked: yes\n"),
                result(out="SER123 fastboot\n"),
                result(err="(bootloader) partition-size:init_boot: 0x00080000\n"),
                result(code=1, err="FAILED (unknown variable)"),
                result(err="(bootloader) partition-size:boot: 0x04000000\n"),
                result(code=1, err="FAILED (unknown variable)"),
                result(err="(bootloader) partition-size:init_boot: 0x00080000\n"),
            ])
            workflow = RootingWorkflow("adb", "fastboot", runner=runner)
            with self.assertRaisesRegex(RootingWorkflowError, "přesáhl kapacitu"):
                workflow.flash_patched_image("SER123", "init_boot", image)
            self.assertEqual(runner.call_count, 8)


if __name__ == "__main__":
    unittest.main()
