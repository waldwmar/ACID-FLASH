"""Validated sequential Fastboot flashing queues.

The queue is deliberately limited to one connected device and one active Fastboot
mode per run. Each individual image is revalidated by FlashExecutor immediately
before it is written. The queue stops at the first failed step.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from src.core.flash_planner import (
    FlashExecutionError,
    FlashExecutionResult,
    FlashExecutor,
    FlashPlan,
    FlashPlanner,
)


_SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")


class FlashBatchError(RuntimeError):
    """Fastboot batch planning or execution was rejected."""


@dataclass(frozen=True)
class FlashQueueEntry:
    image_path: str
    partition: str
    slot: str | None = None


@dataclass(frozen=True)
class FlashBatchPlan:
    ready: bool
    serial: str
    device_mode: str
    entries: tuple[FlashQueueEntry, ...]
    plans: tuple[FlashPlan, ...]
    checks: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()

    @property
    def total_bytes(self) -> int:
        return sum(plan.image_size for plan in self.plans)

    @property
    def partitions(self) -> tuple[str, ...]:
        return tuple(plan.partition for plan in self.plans)


@dataclass(frozen=True)
class FlashBatchStepResult:
    index: int
    partition: str
    image_path: str
    status: str
    result: FlashExecutionResult | None = None
    error: str = ""


@dataclass(frozen=True)
class FlashBatchExecutionReport:
    serial: str
    completed: tuple[FlashBatchStepResult, ...]
    failed: FlashBatchStepResult | None
    skipped: tuple[FlashBatchStepResult, ...]

    @property
    def success(self) -> bool:
        return self.failed is None and not self.skipped

    @property
    def completed_count(self) -> int:
        return len(self.completed)


class FlashBatchManager:
    """Prepare and execute an explicit serial-scoped Fastboot image queue."""

    MAX_STEPS = 32

    def __init__(
        self,
        planner: FlashPlanner | None = None,
        executor: FlashExecutor | None = None,
    ) -> None:
        self.planner = planner or FlashPlanner()
        self.executor = executor or FlashExecutor()

    def prepare(
        self,
        *,
        fastboot_path: str | None,
        serial: str,
        device_mode: str,
        unlocked: str,
        entries: Iterable[FlashQueueEntry],
        partition_sizes: dict[str, int | None],
    ) -> FlashBatchPlan:
        queue_entries = tuple(entries)
        errors: list[str] = []
        checks: list[str] = []
        warnings = [
            "Sekvence nemění aktivní slot, nerestartuje zařízení a nepřepíná Fastboot/FastbootD.",
            "Při první chybě se fronta zastaví; předchozí zápisy nelze automaticky vrátit zpět.",
        ]

        if not fastboot_path or not Path(fastboot_path).is_file():
            errors.append("Fastboot executable nebyl nalezen.")
        if not _SERIAL_RE.fullmatch(serial or ""):
            errors.append("Sériové číslo zařízení chybí nebo obsahuje nepovolené znaky.")
        if device_mode not in {"Fastboot", "FastbootD"}:
            errors.append("Aktuální Fastboot režim nebylo možné jednoznačně určit.")
        if not unlocked or unlocked.strip().lower() not in {"yes", "true", "1"}:
            errors.append("Bootloader nehlásí potvrzený odemčený stav.")
        if not queue_entries:
            errors.append("Fronta je prázdná. Přidej alespoň jeden obraz.")
        if len(queue_entries) > self.MAX_STEPS:
            errors.append(f"Fronta překročila bezpečnostní limit {self.MAX_STEPS} obrazů.")

        plans: list[FlashPlan] = []
        seen_partitions: set[str] = set()
        if not errors:
            checks.append(f"Cílové zařízení: {serial}.")
            checks.append(f"Všechny kroky budou provedeny v režimu {device_mode}.")

        for index, entry in enumerate(queue_entries, start=1):
            key = (entry.partition or "").strip().casefold()
            slot_key = (entry.slot or "").strip().casefold()
            partition_key = f"{key}_{slot_key}" if slot_key and not key.endswith(("_a", "_b")) else key
            if partition_key in seen_partitions:
                errors.append(f"Krok {index}: oddíl {partition_key} je ve frontě více než jednou.")
                continue
            seen_partitions.add(partition_key)

            size_key = partition_key
            partition_size = partition_sizes.get(size_key)
            if partition_size is None:
                # Case-insensitive lookups make custom partition names less brittle.
                partition_size = next(
                    (value for name, value in partition_sizes.items() if name.casefold() == size_key),
                    None,
                )
            plan = self.planner.prepare(
                fastboot_path=fastboot_path,
                serial=serial,
                device_mode=device_mode,
                image_path=entry.image_path,
                partition=entry.partition,
                slot=entry.slot,
                unlocked=unlocked,
                partition_size=partition_size,
            )
            plans.append(plan)
            if plan.ready:
                checks.append(
                    f"Krok {index}: {plan.partition} | {plan.image_size:,} B | SHA-256 {plan.image_sha256}."
                )
            else:
                errors.extend(f"Krok {index} ({entry.partition}): {problem}" for problem in plan.errors)

        ready = bool(queue_entries) and len(queue_entries) <= self.MAX_STEPS and not errors and len(plans) == len(queue_entries)
        if ready:
            checks.append(f"Všech {len(plans)} kroků prošlo předběžnou kontrolou.")
            checks.append("Před každým zápisem se znovu ověří serial, režim, bootloader, kapacita oddílu a SHA-256 obrazu.")
        return FlashBatchPlan(
            ready=ready,
            serial=serial,
            device_mode=device_mode,
            entries=queue_entries,
            plans=tuple(plans),
            checks=tuple(checks),
            warnings=tuple(warnings),
            errors=tuple(errors),
        )

    def execute(
        self,
        plan: FlashBatchPlan,
        *,
        confirmed: bool = False,
        step_timeout: int = 1800,
    ) -> FlashBatchExecutionReport:
        if not confirmed:
            raise FlashBatchError("Fastboot fronta vyžaduje výslovné potvrzení operátorem.")
        if not isinstance(plan, FlashBatchPlan) or not plan.ready:
            raise FlashBatchError("Fronta není platná nebo neprošla předběžnou kontrolou.")
        if not plan.plans or len(plan.plans) != len(plan.entries) or len(plan.plans) > self.MAX_STEPS:
            raise FlashBatchError("Počet kroků ve frontě neodpovídá připravenému plánu.")
        if any(item.serial != plan.serial or item.mode != plan.device_mode or not item.ready for item in plan.plans):
            raise FlashBatchError("Fronta obsahuje neplatný plán nebo rozdílné cílové zařízení/režim.")

        completed: list[FlashBatchStepResult] = []
        failed: FlashBatchStepResult | None = None
        skipped: list[FlashBatchStepResult] = []
        for index, item in enumerate(plan.plans, start=1):
            try:
                result = self.executor.execute(item, confirmed=True, timeout=step_timeout)
            except (FlashExecutionError, OSError, RuntimeError, ValueError) as exc:
                failed = FlashBatchStepResult(
                    index=index, partition=item.partition, image_path=item.image_path,
                    status="failed", error=str(exc),
                )
                for skipped_index, skipped_plan in enumerate(plan.plans[index:], start=index + 1):
                    skipped.append(FlashBatchStepResult(
                        index=skipped_index, partition=skipped_plan.partition,
                        image_path=skipped_plan.image_path, status="skipped",
                        error="Přeskočeno, protože předchozí krok selhal.",
                    ))
                break
            completed.append(FlashBatchStepResult(
                index=index, partition=item.partition, image_path=item.image_path,
                status="completed", result=result,
            ))
        return FlashBatchExecutionReport(
            serial=plan.serial,
            completed=tuple(completed),
            failed=failed,
            skipped=tuple(skipped),
        )
