"""Compare logical partition metadata between two Android super images."""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from src.core.dynamic_partition_inspector import DynamicPartitionError, DynamicPartitionInspector


class DynamicPartitionCompareError(RuntimeError):
    """Raised when super-image metadata cannot be compared."""


@dataclass(frozen=True)
class LogicalPartitionMetadata:
    name: str
    group: str
    attributes: str
    size_bytes: int
    extents: tuple[str, ...]


@dataclass(frozen=True)
class PartitionGroupMetadata:
    name: str
    maximum_size: int | None


@dataclass(frozen=True)
class SuperMetadata:
    image_path: str
    slot: int
    metadata_version: str
    metadata_size: int | None
    metadata_max_size: int | None
    metadata_slots: int | None
    partitions: tuple[LogicalPartitionMetadata, ...]
    groups: tuple[PartitionGroupMetadata, ...]
    block_devices: tuple[tuple[str, int | None], ...]
    raw_output: str


@dataclass(frozen=True)
class SuperImageChange:
    category: str
    name: str
    before: str
    after: str
    details: str


@dataclass(frozen=True)
class SuperImageComparison:
    first_image: str
    second_image: str
    first_slot: int
    second_slot: int
    first_partition_count: int
    second_partition_count: int
    unchanged_partition_count: int
    changes: tuple[SuperImageChange, ...]
    metadata_changes: tuple[str, ...]
    csv_text: str
    first_metadata: SuperMetadata
    second_metadata: SuperMetadata

    @property
    def identical(self) -> bool:
        return not self.changes and not self.metadata_changes


class DynamicPartitionComparator:
    NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,126}\Z")
    EXTENT_RE = re.compile(r"^\s*\d+\s*\.\.\s*(\d+)\s+(.*)$")
    VALUE_RE = re.compile(r"^\s*([^:]+):\s*(.*?)\s*$")

    def __init__(self, inspector: DynamicPartitionInspector) -> None:
        self.inspector = inspector

    @classmethod
    def parse_lpdump(cls, image_path: str | Path, slot: int | str, output: str) -> SuperMetadata:
        text = output or ""
        slot_text = str(slot).strip()
        if not re.fullmatch(r"[0-3]", slot_text):
            raise DynamicPartitionCompareError("Slot musí být celé číslo 0–3.")

        def number(label: str) -> int | None:
            match = re.search(rf"^\s*{re.escape(label)}:\s*([0-9]+)(?:\s+bytes)?\s*$", text, re.I | re.M)
            return int(match.group(1)) if match else None

        version_match = re.search(r"^\s*Metadata version:\s*(.*?)\s*$", text, re.I | re.M)
        partition_section = re.search(
            r"^\s*Partition table:\s*(.*?)(?=^\s*Block device table:)",
            text,
            re.I | re.M | re.S,
        )
        if not partition_section:
            raise DynamicPartitionCompareError("lpdump nevrátil čitelnou Partition table.")

        partitions: list[LogicalPartitionMetadata] = []
        current: dict[str, object] | None = None

        def finish_partition() -> None:
            nonlocal current
            if not current:
                return
            name = str(current.get("name") or "")
            group = str(current.get("group") or "")
            attrs = str(current.get("attributes") or "none")
            extents = tuple(current.get("extents") or ())
            size = int(current.get("size") or 0)
            if not size:
                sectors = 0
                for extent in extents:
                    match = re.match(r"(\d+)\s*\.\.\s*(\d+)", extent)
                    if match:
                        sectors += max(0, int(match.group(2)) - int(match.group(1)) + 1)
                size = sectors * 512
            if name:
                partitions.append(LogicalPartitionMetadata(name, group, attrs, size, extents))
            current = None

        for line in partition_section.group(1).splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            match = cls.VALUE_RE.match(line)
            if match:
                key, value = match.group(1).strip().casefold(), match.group(2).strip()
                if key == "name":
                    finish_partition()
                    if cls.NAME_RE.fullmatch(value):
                        current = {"name": value, "extents": []}
                elif current is not None and key == "group":
                    current["group"] = value
                elif current is not None and key == "attributes":
                    current["attributes"] = value or "none"
                elif current is not None and key == "size" and value.lower().endswith("bytes"):
                    size_match = re.match(r"([0-9]+)", value)
                    if size_match:
                        current["size"] = int(size_match.group(1))
                continue
            if current is not None and (extent_match := cls.EXTENT_RE.match(line)):
                current["extents"].append(stripped)
        finish_partition()

        groups: list[PartitionGroupMetadata] = []
        group_match = re.search(r"^\s*Group table:\s*(.*)$", text, re.I | re.M | re.S)
        if group_match:
            current_group: str | None = None
            for line in group_match.group(1).splitlines():
                match = cls.VALUE_RE.match(line)
                if not match:
                    continue
                key, value = match.group(1).strip().casefold(), match.group(2).strip()
                if key == "name" and cls.NAME_RE.fullmatch(value):
                    if current_group:
                        groups.append(PartitionGroupMetadata(current_group, None))
                    current_group = value
                elif key == "maximum size" and current_group:
                    size_match = re.match(r"([0-9]+)", value)
                    if size_match:
                        groups.append(PartitionGroupMetadata(current_group, int(size_match.group(1))))
                        current_group = None
            if current_group:
                groups.append(PartitionGroupMetadata(current_group, None))

        block_devices: list[tuple[str, int | None]] = []
        block_match = re.search(r"^\s*Block device table:\s*(.*?)(?=^\s*Group table:|\Z)", text, re.I | re.M | re.S)
        if block_match:
            current_device: str | None = None
            for line in block_match.group(1).splitlines():
                match = cls.VALUE_RE.match(line)
                if not match:
                    continue
                key, value = match.group(1).strip().casefold(), match.group(2).strip()
                if key == "partition name":
                    if current_device:
                        block_devices.append((current_device, None))
                    current_device = value
                elif key == "size" and current_device:
                    size_match = re.match(r"([0-9]+)", value)
                    block_devices.append((current_device, int(size_match.group(1)) if size_match else None))
                    current_device = None
            if current_device:
                block_devices.append((current_device, None))

        if not partitions:
            raise DynamicPartitionCompareError("Parser lpdump nenašel žádné logické oddíly.")
        return SuperMetadata(
            str(Path(image_path).expanduser().resolve()),
            int(slot_text),
            version_match.group(1).strip() if version_match else "unknown",
            number("Metadata size"),
            number("Metadata max size"),
            number("Metadata slot count"),
            tuple(partitions),
            tuple(groups),
            tuple(block_devices),
            text,
        )

    @staticmethod
    def _format_partition(item: LogicalPartitionMetadata | None) -> str:
        if item is None:
            return "—"
        return (
            f"size={item.size_bytes} B; group={item.group or 'unknown'}; "
            f"attributes={item.attributes}; extents={len(item.extents)}"
        )

    @staticmethod
    def _csv(changes: Iterable[SuperImageChange]) -> str:
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(("Kategorie", "Název", "Před", "Po", "Rozdíl"))
        for item in changes:
            writer.writerow((item.category, item.name, item.before, item.after, item.details))
        return stream.getvalue()

    def compare(
        self,
        first_image: str | Path,
        second_image: str | Path,
        first_slot: int | str = 0,
        second_slot: int | str = 0,
    ) -> SuperImageComparison:
        first = Path(first_image).expanduser().resolve()
        second = Path(second_image).expanduser().resolve()
        if not first.is_file() or first.stat().st_size <= 0:
            raise DynamicPartitionCompareError(f"První super obraz neexistuje nebo je prázdný: {first}")
        if not second.is_file() or second.stat().st_size <= 0:
            raise DynamicPartitionCompareError(f"Druhý super obraz neexistuje nebo je prázdný: {second}")
        if not self.inspector.lpdump_path or not Path(self.inspector.lpdump_path).is_file():
            raise DynamicPartitionCompareError("Není nastaven platný lpdump.exe.")
        try:
            first_report = self.inspector.inspect_super_image(first, first_slot)
            second_report = self.inspector.inspect_super_image(second, second_slot)
        except DynamicPartitionError as exc:
            raise DynamicPartitionCompareError(str(exc)) from exc
        left = self.parse_lpdump(first, first_slot, first_report.output)
        right = self.parse_lpdump(second, second_slot, second_report.output)

        left_parts = {item.name: item for item in left.partitions}
        right_parts = {item.name: item for item in right.partitions}
        changes: list[SuperImageChange] = []
        unchanged = 0
        for name in sorted(set(left_parts) | set(right_parts)):
            before = left_parts.get(name)
            after = right_parts.get(name)
            if before is None:
                changes.append(SuperImageChange("Přidaný oddíl", name, "—", self._format_partition(after), "Oddíl je pouze v druhém obrazu."))
                continue
            if after is None:
                changes.append(SuperImageChange("Odebraný oddíl", name, self._format_partition(before), "—", "Oddíl je pouze v prvním obrazu."))
                continue
            details: list[str] = []
            if before.size_bytes != after.size_bytes:
                details.append(f"velikost {before.size_bytes} → {after.size_bytes} B")
            if before.group != after.group:
                details.append(f"skupina {before.group} → {after.group}")
            if before.attributes != after.attributes:
                details.append(f"atributy {before.attributes} → {after.attributes}")
            if before.extents != after.extents:
                details.append("změnilo se rozložení extentů")
            if details:
                changes.append(SuperImageChange(
                    "Změněný oddíl", name, self._format_partition(before), self._format_partition(after), "; ".join(details)
                ))
            else:
                unchanged += 1

        left_groups = {item.name: item for item in left.groups}
        right_groups = {item.name: item for item in right.groups}
        for name in sorted(set(left_groups) | set(right_groups)):
            before = left_groups.get(name)
            after = right_groups.get(name)
            if before is None:
                changes.append(SuperImageChange("Přidaná skupina", name, "—", f"maximum={after.maximum_size}", "Skupina je pouze v druhém obrazu."))
            elif after is None:
                changes.append(SuperImageChange("Odebraná skupina", name, f"maximum={before.maximum_size}", "—", "Skupina je pouze v prvním obrazu."))
            elif before.maximum_size != after.maximum_size:
                changes.append(SuperImageChange(
                    "Změněná skupina", name, f"maximum={before.maximum_size}", f"maximum={after.maximum_size}", "Změnil se limit skupiny."
                ))

        metadata_changes: list[str] = []
        metadata_csv_changes: list[SuperImageChange] = []
        for label, a, b in (
            ("Metadata version", left.metadata_version, right.metadata_version),
            ("Metadata size", left.metadata_size, right.metadata_size),
            ("Metadata max size", left.metadata_max_size, right.metadata_max_size),
            ("Metadata slot count", left.metadata_slots, right.metadata_slots),
            ("Block devices", left.block_devices, right.block_devices),
        ):
            if a != b:
                metadata_changes.append(f"{label}: {a} → {b}")
                metadata_csv_changes.append(
                    SuperImageChange("Metadata", label, str(a), str(b), "Hodnota se liší.")
                )

        all_csv_changes = [*changes, *metadata_csv_changes]
        return SuperImageComparison(
            str(first), str(second), left.slot, right.slot, len(left.partitions), len(right.partitions),
            unchanged, tuple(changes), tuple(metadata_changes), self._csv(all_csv_changes), left, right,
        )
