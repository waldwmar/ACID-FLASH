"""Build Android super images with the AOSP lpmake utility."""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from src.core.img_analyzer import ImageAnalyzer, ImageAnalysisError


class DynamicPartitionBuildError(RuntimeError):
    """Raised when a dynamic super image cannot be built safely."""


@dataclass(frozen=True)
class PartitionInput:
    name: str
    size: int
    attributes: str = "none"
    group: str = "default"
    image_path: str | None = None


@dataclass(frozen=True)
class GroupInput:
    name: str
    size: int


@dataclass(frozen=True)
class SuperImageBuildResult:
    output_path: str
    file_size: int
    sha256: str
    sparse: bool
    command: tuple[str, ...]
    output: str
    partitions: tuple[str, ...]
    groups: tuple[str, ...]


class DynamicPartitionBuilder:
    NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,126}\Z")
    DEVICE_SIZE_RE = re.compile(r"(?:auto|[0-9]{1,20})\Z", re.I)
    SECTOR_SIZE = 512
    MIN_METADATA_SIZE = 512

    def __init__(self, lpmake_path: str | None = None, runner: Callable | None = None,
                 image_analyzer: ImageAnalyzer | None = None) -> None:
        self.lpmake_path = lpmake_path
        self._runner = runner or subprocess.run
        self._image_analyzer = image_analyzer or ImageAnalyzer()

    @classmethod
    def _validate_name(cls, value: str, kind: str) -> str:
        name = str(value or "").strip()
        if not cls.NAME_RE.fullmatch(name):
            raise DynamicPartitionBuildError(f"Neplatný název {kind}: {value!r}")
        return name

    @staticmethod
    def _positive_integer(value: int | str, label: str, minimum: int = 1) -> int:
        try:
            number = int(value)
        except (TypeError, ValueError) as exc:
            raise DynamicPartitionBuildError(f"{label} musí být celé číslo.") from exc
        if number < minimum:
            raise DynamicPartitionBuildError(f"{label} musí být alespoň {minimum}.")
        return number

    @staticmethod
    def _run(runner: Callable, command: list[str], timeout: int) -> subprocess.CompletedProcess:
        try:
            return runner(command, capture_output=True, text=True, errors="replace", timeout=timeout,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired as exc:
            raise DynamicPartitionBuildError(
                f"lpmake překročil časový limit ({timeout} s)."
            ) from exc
        except OSError as exc:
            raise DynamicPartitionBuildError(f"lpmake nelze spustit: {exc}") from exc

    @staticmethod
    def _output(proc: subprocess.CompletedProcess) -> str:
        return "\n".join(part.rstrip() for part in (proc.stdout or "", proc.stderr or "")
                         if part and part.strip()).strip()

    def _image_logical_size(self, image: Path) -> int:
        try:
            return self._image_analyzer.inspect(image).logical_size
        except (OSError, ImageAnalysisError) as exc:
            raise DynamicPartitionBuildError(f"Nelze zkontrolovat vstupní IMG {image.name}: {exc}") from exc

    def build(
        self,
        output_path: str | Path,
        device_size: int | str,
        metadata_size: int,
        metadata_slots: int,
        partitions: Iterable[PartitionInput],
        groups: Iterable[GroupInput] = (),
        *,
        sparse: bool = True,
        block_size: int = 4096,
        alignment: int = 1_048_576,
        alignment_offset: int = 0,
        super_name: str | None = None,
        force_full_image: bool = True,
        auto_slot_suffixing: bool = False,
        virtual_ab: bool = False,
    ) -> SuperImageBuildResult:
        if not self.lpmake_path or not Path(self.lpmake_path).is_file():
            raise DynamicPartitionBuildError("Není nastaven platný lpmake.exe z AOSP system/extras/partition_tools.")

        device_text = str(device_size).strip().lower()
        if not self.DEVICE_SIZE_RE.fullmatch(device_text):
            raise DynamicPartitionBuildError("Velikost super musí být počet bajtů nebo 'auto'.")
        exact_device_size = None if device_text == "auto" else int(device_text)
        if exact_device_size is not None and exact_device_size % self.SECTOR_SIZE:
            raise DynamicPartitionBuildError("Velikost zařízení musí být dělitelná 512 B.")

        meta = self._positive_integer(metadata_size, "Metadata size", self.MIN_METADATA_SIZE)
        slots = self._positive_integer(metadata_slots, "Metadata slots")
        if slots > 0xFFFFFFFF:
            raise DynamicPartitionBuildError("Metadata slots překračuje 32bitový rozsah AOSP lpmake.")
        block = self._positive_integer(block_size, "Block size")
        if block & (block - 1):
            raise DynamicPartitionBuildError("Block size musí být mocnina dvou.")
        align = self._positive_integer(alignment, "Alignment")
        if align % block:
            raise DynamicPartitionBuildError("Alignment musí být násobkem block size.")
        offset = int(alignment_offset)
        if offset < 0 or offset >= align:
            raise DynamicPartitionBuildError("Alignment offset musí být nezáporný a menší než alignment.")
        super_label = self._validate_name(super_name, "super name") if super_name else None

        partition_list = list(partitions)
        group_list = list(groups)
        if not partition_list:
            raise DynamicPartitionBuildError("Je nutné definovat alespoň jeden logický oddíl.")
        normalized_groups: dict[str, int] = {}
        for group in group_list:
            name = self._validate_name(group.name, "group")
            size = self._positive_integer(group.size, f"Velikost skupiny {name}")
            if name.casefold() in {item.casefold() for item in normalized_groups}:
                raise DynamicPartitionBuildError(f"Skupina {name} je definována vícekrát.")
            normalized_groups[name] = size

        normalized_partitions: list[tuple[PartitionInput, str, Path | None, int | None]] = []
        names: set[str] = set()
        totals: dict[str, int] = {}
        total_partition_bytes = 0
        for partition in partition_list:
            name = self._validate_name(partition.name, "partition")
            folded = name.casefold()
            if folded in names:
                raise DynamicPartitionBuildError(f"Oddíl {name} je definován vícekrát.")
            names.add(folded)
            size = self._positive_integer(partition.size, f"Velikost oddílu {name}")
            if size % self.SECTOR_SIZE:
                raise DynamicPartitionBuildError(f"Velikost oddílu {name} musí být dělitelná 512 B.")
            attributes = str(partition.attributes or "none").strip().lower()
            if attributes not in {"none", "readonly"}:
                raise DynamicPartitionBuildError(f"Neplatné atributy oddílu {name}: {attributes}")
            group = self._validate_name(partition.group or "default", "group")
            if normalized_groups and group not in normalized_groups:
                raise DynamicPartitionBuildError(f"Oddíl {name} odkazuje na nedefinovanou skupinu {group}.")
            if not normalized_groups and group != "default":
                raise DynamicPartitionBuildError(f"Oddíl {name} odkazuje na nedefinovanou skupinu {group}.")
            image = Path(partition.image_path).expanduser().resolve() if partition.image_path else None
            logical_size = None
            if image:
                if not image.is_file():
                    raise DynamicPartitionBuildError(f"Vstupní obraz oddílu {name} nebyl nalezen: {image}")
                logical_size = self._image_logical_size(image)
                if logical_size > size:
                    raise DynamicPartitionBuildError(
                        f"Obraz {image.name} ({logical_size:,} B) je větší než oddíl {name} ({size:,} B)."
                    )
            if image and not sparse:
                raise DynamicPartitionBuildError("Parametr --image lze použít pouze při sestavení sparse obrazu.")
            if sparse and image is None:
                # Metadata-only partitions are valid; lpmake leaves the contents uninitialized.
                pass
            totals[group] = totals.get(group, 0) + size
            total_partition_bytes += size
            normalized_partitions.append((partition, name, image, logical_size))

        for name, limit in normalized_groups.items():
            actual = totals.get(name, 0)
            if actual > limit:
                raise DynamicPartitionBuildError(
                    f"Skupina {name} má oddíly o velikosti {actual:,} B, což překračuje limit {limit:,} B."
                )
        if exact_device_size is not None:
            required_minimum = total_partition_bytes + meta * slots
            if required_minimum > exact_device_size:
                raise DynamicPartitionBuildError(
                    f"Součet oddílů a metadat ({required_minimum:,} B) překračuje velikost super ({exact_device_size:,} B)."
                )

        target = Path(output_path).expanduser().resolve()
        if target.exists():
            raise DynamicPartitionBuildError("Výstup už existuje. Vyber jiný název; existující soubor nebude přepsán.")
        target.parent.mkdir(parents=True, exist_ok=True)
        work_root = Path(tempfile.mkdtemp(prefix=".acid-lpmake-", dir=str(target.parent)))
        temporary_output = work_root / target.name
        command = [
            str(Path(self.lpmake_path).expanduser()),
            "--device-size", device_text,
            "--metadata-size", str(meta),
            "--metadata-slots", str(slots),
        ]
        for group in group_list:
            command.extend(["--group", f"{group.name}:{int(group.size)}"])
        for partition, name, image, _logical_size in normalized_partitions:
            group = self._validate_name(partition.group or "default", "group")
            data = f"{name}:{partition.attributes or 'none'}:{int(partition.size)}"
            if normalized_groups or group != "default":
                data += f":{group}"
            command.extend(["--partition", data])
            if image:
                command.extend(["--image", f"{name}={image}"])
        command.extend([
            "--block-size", str(block),
            "--alignment", str(align),
            "--alignment-offset", str(offset),
            "--output", str(temporary_output),
        ])
        if super_label:
            command.extend(["--super-name", super_label])
        if sparse:
            command.append("--sparse")
        if force_full_image:
            command.append("--force-full-image")
        if auto_slot_suffixing:
            command.append("--auto-slot-suffixing")
        if virtual_ab:
            command.append("--virtual-ab")

        try:
            proc = self._run(self._runner, command, 1800)
            output = self._output(proc)
            if proc.returncode != 0:
                raise DynamicPartitionBuildError(output or f"lpmake skončil s kódem {proc.returncode}.")
            if not temporary_output.is_file() or temporary_output.stat().st_size <= 0:
                raise DynamicPartitionBuildError("lpmake nevrátil platný neprázdný výstupní obraz.")
            if target.exists():
                raise DynamicPartitionBuildError("Cílový soubor vznikl během sestavování; výsledek nebyl přepsán.")
            digest = hashlib.sha256()
            with temporary_output.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            file_size = temporary_output.stat().st_size
            os.rename(temporary_output, target)
            shutil.rmtree(work_root, ignore_errors=True)
            return SuperImageBuildResult(
                str(target), file_size, digest.hexdigest(), sparse, tuple(command), output,
                tuple(item[1] for item in normalized_partitions), tuple(normalized_groups),
            )
        except Exception:
            shutil.rmtree(work_root, ignore_errors=True)
            raise
