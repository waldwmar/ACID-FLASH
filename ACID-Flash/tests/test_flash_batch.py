import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.flash_planner import FlashExecutionError, FlashExecutionResult
from src.core.flash_batch import (
    FlashBatchError,
    FlashBatchManager,
    FlashQueueEntry,
)


class FlashBatchPlanningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.fastboot = self.root / "fastboot.exe"
        self.fastboot.write_bytes(b"fastboot test placeholder")
        self.images = {}
        for name in ("boot", "dtbo", "vbmeta", "vendor_boot", "system"):
            path = self.root / f"{name}.img"
            path.write_bytes((name.encode("ascii") + b"-image") * 64)
            self.images[name] = path
        self.manager = FlashBatchManager()

    def tearDown(self):
        self.temp.cleanup()

    def _prepare(self, entries=None, **overrides):
        values = {
            "fastboot_path": str(self.fastboot),
            "serial": "DEVICE-123",
            "device_mode": "Fastboot",
            "unlocked": "yes",
            "entries": entries if entries is not None else (
                FlashQueueEntry(str(self.images["boot"]), "boot", "a"),
                FlashQueueEntry(str(self.images["dtbo"]), "dtbo", "a"),
            ),
            "partition_sizes": {"boot_a": 4096, "dtbo_a": 4096, "vbmeta_a": 4096,
                                "vendor_boot_a": 4096, "system_a": 4096},
        }
        values.update(overrides)
        return self.manager.prepare(**values)

    def test_prepares_multiple_unique_images_for_one_device(self):
        plan = self._prepare()
        self.assertTrue(plan.ready)
        self.assertEqual(plan.serial, "DEVICE-123")
        self.assertEqual(plan.partitions, ("boot_a", "dtbo_a"))
        self.assertEqual(len(plan.plans), 2)
        self.assertEqual(len(plan.plans[0].image_sha256), 64)

    def test_fastbootd_plan_accepts_dynamic_partitions(self):
        plan = self._prepare(
            entries=(FlashQueueEntry(str(self.images["system"]), "system", "a"),),
            device_mode="FastbootD",
        )
        self.assertTrue(plan.ready)
        self.assertEqual(plan.partitions, ("system_a",))

    def test_rejects_mixed_mode_target_before_flash(self):
        plan = self._prepare(
            entries=(FlashQueueEntry(str(self.images["system"]), "system", "a"),),
            device_mode="Fastboot",
        )
        self.assertFalse(plan.ready)
        self.assertTrue(any("FastbootD" in error for error in plan.errors))

    def test_rejects_duplicate_expanded_partition(self):
        plan = self._prepare(entries=(
            FlashQueueEntry(str(self.images["boot"]), "boot", "a"),
            FlashQueueEntry(str(self.images["dtbo"]), "boot_a", None),
        ))
        self.assertFalse(plan.ready)
        self.assertTrue(any("více než jednou" in error for error in plan.errors))

    def test_rejects_empty_queue(self):
        plan = self._prepare(entries=())
        self.assertFalse(plan.ready)
        self.assertTrue(any("prázdná" in error for error in plan.errors))

    def test_rejects_more_than_32_steps(self):
        entries = tuple(
            FlashQueueEntry(str(self.images["boot"]), f"custom_{index}", None)
            for index in range(33)
        )
        plan = self._prepare(entries=entries)
        self.assertFalse(plan.ready)
        self.assertTrue(any("32" in error for error in plan.errors))

    def test_rejects_locked_or_unknown_bootloader(self):
        for unlocked in ("no", "unknown", ""):
            with self.subTest(unlocked=unlocked):
                plan = self._prepare(unlocked=unlocked)
                self.assertFalse(plan.ready)
                self.assertTrue(any("odemčený" in error for error in plan.errors))

    def test_rejects_missing_partition_capacity(self):
        plan = self._prepare(partition_sizes={})
        self.assertFalse(plan.ready)
        self.assertTrue(any("Velikost cílového oddílu" in error for error in plan.errors))

    def test_rejects_protected_frp_partition(self):
        plan = self._prepare(entries=(FlashQueueEntry(str(self.images["boot"]), "frp", None),))
        self.assertFalse(plan.ready)
        self.assertTrue(any("FRP" in error for error in plan.errors))

    def test_rejects_invalid_serial(self):
        plan = self._prepare(serial="DEVICE;wipe")
        self.assertFalse(plan.ready)
        self.assertTrue(any("Sériové číslo" in error for error in plan.errors))


class FlashBatchExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.fastboot = self.root / "fastboot.exe"
        self.fastboot.write_bytes(b"fastboot")
        self.images = []
        entries = []
        sizes = {}
        for index, name in enumerate(("boot", "dtbo", "vbmeta")):
            image = self.root / f"{name}.img"
            image.write_bytes((name + "-payload").encode("ascii"))
            self.images.append(image)
            partition = f"{name}_a"
            sizes[partition] = 4096
            entries.append(FlashQueueEntry(str(image), name, "a"))
        self.plan = FlashBatchManager().prepare(
            fastboot_path=str(self.fastboot), serial="DEVICE-123", device_mode="Fastboot",
            unlocked="yes", entries=entries, partition_sizes=sizes,
        )
        self.assertTrue(self.plan.ready)

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def _result(plan, index):
        return FlashExecutionResult(
            serial=plan.serial, partition=plan.partition, image_path=plan.image_path,
            image_size=plan.image_size, image_sha256=plan.image_sha256,
            stdout=f"step {index} OKAY", stderr="", command=plan.command_preview,
        )

    def test_confirmation_is_required(self):
        manager = FlashBatchManager(executor=Mock())
        with self.assertRaises(FlashBatchError):
            manager.execute(self.plan, confirmed=False)

    def test_executes_steps_sequentially_in_queue_order(self):
        executor = Mock()
        executor.execute.side_effect = [self._result(plan, index) for index, plan in enumerate(self.plan.plans, 1)]
        report = FlashBatchManager(executor=executor).execute(self.plan, confirmed=True)
        self.assertTrue(report.success)
        self.assertEqual(report.completed_count, 3)
        self.assertIsNone(report.failed)
        self.assertEqual([x.partition for x in report.completed], ["boot_a", "dtbo_a", "vbmeta_a"])
        self.assertEqual(executor.execute.call_count, 3)

    def test_stops_at_first_failure_and_marks_remaining_as_skipped(self):
        executor = Mock()
        executor.execute.side_effect = [
            self._result(self.plan.plans[0], 1),
            FlashExecutionError("partition-size changed"),
        ]
        report = FlashBatchManager(executor=executor).execute(self.plan, confirmed=True)
        self.assertFalse(report.success)
        self.assertEqual(report.completed_count, 1)
        self.assertEqual(report.failed.index, 2)
        self.assertEqual(report.failed.status, "failed")
        self.assertEqual(len(report.skipped), 1)
        self.assertEqual(report.skipped[0].index, 3)
        self.assertEqual(executor.execute.call_count, 2)

    def test_refuses_unprepared_plan(self):
        bad = type(self.plan)(
            ready=False, serial=self.plan.serial, device_mode=self.plan.device_mode,
            entries=self.plan.entries, plans=self.plan.plans, errors=("not ready",),
        )
        with self.assertRaises(FlashBatchError):
            FlashBatchManager(executor=Mock()).execute(bad, confirmed=True)

    def test_rejects_corrupted_plan_with_mixed_serial(self):
        from dataclasses import replace
        changed = replace(self.plan.plans[1], serial="OTHER")
        bad = replace(self.plan, plans=(self.plan.plans[0], changed, self.plan.plans[2]))
        with self.assertRaises(FlashBatchError):
            FlashBatchManager(executor=Mock()).execute(bad, confirmed=True)

    def test_image_changes_are_caught_by_per_step_executor(self):
        executor = Mock()
        executor.execute.side_effect = [self._result(self.plan.plans[0], 1), FlashExecutionError("SHA-256 se změnil")]
        report = FlashBatchManager(executor=executor).execute(self.plan, confirmed=True)
        self.assertEqual(report.completed_count, 1)
        self.assertEqual(report.failed.index, 2)
        self.assertEqual(report.skipped[0].status, "skipped")


if __name__ == "__main__":
    unittest.main()
