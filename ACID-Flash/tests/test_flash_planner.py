import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.flash_planner import (
    FlashExecutor, FlashExecutionError, FlashPlanner,
)


class FlashPlannerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.fastboot = self.root / "fastboot.exe"
        self.fastboot.write_bytes(b"mock executable")
        self.image = self.root / "boot.img"
        self.image.write_bytes(b"x" * 1024)
        self.planner = FlashPlanner()

    def tearDown(self):
        self.temp.cleanup()

    def _plan(self, **overrides):
        values = {
            "fastboot_path": str(self.fastboot),
            "serial": "DEVICE-123",
            "device_mode": "Fastboot",
            "image_path": self.image,
            "partition": "boot",
            "slot": "a",
            "unlocked": "yes",
            "partition_size": 4096,
        }
        values.update(overrides)
        return self.planner.prepare(**values)

    def test_builds_executable_plan_for_valid_slot_image(self):
        plan = self._plan()
        self.assertTrue(plan.ready)
        self.assertEqual(plan.partition, "boot_a")
        self.assertEqual(plan.command_args[-2], "boot_a")
        self.assertEqual(plan.command_args[-1], str(self.image.resolve()))
        self.assertIn("flash", plan.command_args)
        self.assertEqual(len(plan.image_sha256), 64)

    def test_requires_explicit_a_or_b_slot_for_common_ab_partition(self):
        plan = self._plan(slot=None)
        self.assertFalse(plan.ready)
        self.assertTrue(any("výběr slotu" in error for error in plan.errors))
        self.assertEqual(plan.command_args, [])

    def test_blocks_locked_or_unknown_bootloader_state(self):
        for state in ("no", "unknown", ""):
            with self.subTest(state=state):
                plan = self._plan(unlocked=state)
                self.assertFalse(plan.ready)
                self.assertTrue(any("bootloader" in error.lower() for error in plan.errors))

    def test_blocks_image_larger_than_partition(self):
        plan = self._plan(partition_size=512)
        self.assertFalse(plan.ready)
        self.assertTrue(any("větší než oddíl" in error for error in plan.errors))

    def test_requires_fastbootd_for_dynamic_system_partitions(self):
        plan = self._plan(partition="system", slot="a", device_mode="Fastboot")
        self.assertFalse(plan.ready)
        self.assertTrue(any("FastbootD" in error for error in plan.errors))

    def test_allows_system_only_in_fastbootd(self):
        plan = self._plan(partition="system", slot="a", device_mode="FastbootD")
        self.assertTrue(plan.ready)
        self.assertEqual(plan.partition, "system_a")

    def test_allows_custom_partition_name_after_device_preflight(self):
        plan = self._plan(partition="cust", slot=None)
        self.assertTrue(plan.ready)
        self.assertEqual(plan.partition, "cust")
        self.assertTrue(plan.warnings)

    def test_allows_custom_slot_partition(self):
        plan = self._plan(partition="vendor_custom", slot="b")
        self.assertTrue(plan.ready)
        self.assertEqual(plan.partition, "vendor_custom_b")

    def test_allows_extended_custom_partition_labels(self):
        plan = self._plan(partition="VENDOR-custom.2", slot=None)
        self.assertTrue(plan.ready)
        self.assertEqual(plan.partition, "VENDOR-custom.2")
        self.assertTrue(plan.warnings)

    def test_blocks_frp_partition(self):
        plan = self._plan(partition="frp", slot=None)
        self.assertFalse(plan.ready)
        self.assertTrue(any("FRP" in error for error in plan.errors))

    def test_rejects_non_image_archive(self):
        zip_file = self.root / "rom.zip"
        zip_file.write_bytes(b"zip")
        plan = self._plan(image_path=zip_file)
        self.assertFalse(plan.ready)
        self.assertTrue(any("samostatný obraz" in error for error in plan.errors))

    def test_allows_supported_vendor_binary_extensions(self):
        file_path = self.root / "abl.elf"
        file_path.write_bytes(b"vendor-bootloader-image")
        plan = self._plan(image_path=file_path, partition="abl", slot=None)
        self.assertTrue(plan.ready)

    def test_never_returns_command_when_fastboot_is_missing(self):
        plan = self._plan(fastboot_path=None)
        self.assertFalse(plan.ready)
        self.assertEqual(plan.command_args, [])
        self.assertEqual(plan.command_preview, "")


class FlashExecutorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.fastboot = self.root / "fastboot.exe"
        self.fastboot.write_bytes(b"mock executable")
        self.image = self.root / "boot.img"
        self.image.write_bytes(b"test-boot-image")
        self.plan = FlashPlanner().prepare(
            fastboot_path=str(self.fastboot), serial="DEVICE-123", device_mode="Fastboot",
            image_path=self.image, partition="boot", slot="a", unlocked="yes", partition_size=4096,
        )

    def tearDown(self):
        self.temp.cleanup()

    def _runner(self):
        outputs = [
            subprocess.CompletedProcess([], 0, "DEVICE-123 fastboot\n", ""),
            subprocess.CompletedProcess([], 0, "", "(bootloader) unlocked: yes\n"),
            subprocess.CompletedProcess([], 0, "", "(bootloader) is-userspace: no\n"),
            subprocess.CompletedProcess([], 0, "", "(bootloader) partition-size:boot_a: 0x1000\n"),
            subprocess.CompletedProcess([], 0, "Sending 'boot_a' (1 KB) OKAY\nWriting 'boot_a' OKAY\nFinished. Total time: 0.1s\n", ""),
        ]
        return Mock(side_effect=outputs)

    def test_requires_explicit_confirmation(self):
        executor = FlashExecutor(self._runner())
        with self.assertRaises(FlashExecutionError):
            executor.execute(self.plan, confirmed=False)

    def test_revalidates_device_and_executes_fastboot_flash(self):
        runner = self._runner()
        result = FlashExecutor(runner).execute(self.plan, confirmed=True)
        self.assertEqual(result.serial, "DEVICE-123")
        self.assertEqual(result.partition, "boot_a")
        self.assertIn("Finished", result.stdout)
        self.assertEqual(runner.call_count, 5)
        self.assertEqual(runner.call_args.args[0], self.plan.command_args)

    def test_stops_when_selected_serial_is_not_connected(self):
        runner = Mock(return_value=subprocess.CompletedProcess([], 0, "OTHER fastboot\n", ""))
        with self.assertRaisesRegex(FlashExecutionError, "už není"):
            FlashExecutor(runner).execute(self.plan, confirmed=True)
        self.assertEqual(runner.call_count, 1)

    def test_stops_when_bootloader_relocked(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "DEVICE-123 fastboot\n", ""),
            subprocess.CompletedProcess([], 0, "", "(bootloader) unlocked: no\n"),
        ])
        with self.assertRaisesRegex(FlashExecutionError, "Bootloader"):
            FlashExecutor(runner).execute(self.plan, confirmed=True)
        self.assertEqual(runner.call_count, 2)

    def test_stops_when_image_changes_after_preflight(self):
        runner = self._runner()
        self.image.write_bytes(b"changed")
        with self.assertRaisesRegex(FlashExecutionError, "změněn"):
            FlashExecutor(runner).execute(self.plan, confirmed=True)
        runner.assert_not_called()

    def test_stops_when_fastboot_mode_changes(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "DEVICE-123 fastboot\n", ""),
            subprocess.CompletedProcess([], 0, "", "(bootloader) unlocked: yes\n"),
            subprocess.CompletedProcess([], 0, "", "(bootloader) is-userspace: yes\n"),
        ])
        with self.assertRaisesRegex(FlashExecutionError, "Režim zařízení se změnil"):
            FlashExecutor(runner).execute(self.plan, confirmed=True)


if __name__ == "__main__":
    unittest.main()
