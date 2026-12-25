"""Safely add or replace logical partitions in local AOSP super images with lpadd."""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from src.core.dynamic_partition_inspector import DynamicPartitionError, DynamicPartitionInspector
from src.core.img_analyzer import ImageAnalyzer, ImageAnalysisError


class DynamicPartitionEditError(RuntimeError):
    """Raised when an lpadd operation cannot be completed or verified."""


@dataclass(frozen=True)
class DynamicPartitionEditResult:
    source_path: str
    output_path: str
    partition_name: str
    group_name: str
    operation: str
    image_path: str | None
    readonly: bool
    file_size: int
    sha256: str
    source_sha256: str
    command: tuple[str, ...]
    verify_command: tuple[str, ...]
    output: str
    metadata_output: str


class DynamicPartitionEditor:
    """Run AOSP lpadd against a staged copy, never against the user's source file."""

    NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,126}\Z")
    MIN_FREE_OVERHEAD = 32 * 1024 * 1024

    def __init__(
        self,
        lpadd_path: str | None = None,
        lpdump_path: str | None = None,
        simg2img_path: str | None = None,
        runner: Callable | None = None,
        image_analyzer: ImageAnalyzer | None = None,
    ) -> None:
        self.lpadd_path = lpadd_path
        self.lpdump_path = lpdump_path
        self.simg2img_path = simg2img_path
        self._runner = runner or subprocess.run
        self._image_analyzer = image_analyzer or ImageAnalyzer()

    @classmethod
    def _validate_name(cls, value: str, label: str) -> str:
        clean = str(value or "").strip()
        if not cls.NAME_RE.fullmatch(clean):
            raise DynamicPartitionEditError(f"Neplatný {label}: {value!r}")
        return clean

    @staticmethod
    def _output(proc: subprocess.CompletedProcess) -> str:
        return "\n".join(
            part.rstrip() for part in (proc.stdout or "", proc.stderr or "") if part and part.strip()
        ).strip()

    def _run(self, command: list[str], timeout: int, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        try:
            return self._runner(
                command,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout,
                env=env,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise DynamicPartitionEditError(f"AOSP nástroj překročil časový limit ({timeout} s).") from exc
        except OSError as exc:
            raise DynamicPartitionEditError(f"AOSP nástroj nelze spustit: {exc}") from exc

    @staticmethod
    def parse_group_names(output: str) -> tuple[str, ...]:
        """Read group names only from the lpdump Group table section."""
        lines = (output or "").splitlines()
        start = next((index for index, line in enumerate(lines)
                      if line.strip().casefold() == "group table:"), None)
        if start is None:
            return ()
        names: list[str] = []
        for line in lines[start + 1:]:
            stripped = line.strip()
            if stripped.casefold() in {"partition table:", "block device table:", "super partition layout:"}:
                break
            item = re.match(r"Name\s*:\s*([A-Za-z0-9][A-Za-z0-9_.-]{0,126})\s*\Z", stripped, re.I)
            if item and item.group(1) not in names:
                names.append(item.group(1))
        return tuple(names)

    @staticmethod
    def parse_partition_groups(output: str) -> dict[str, str]:
        """Return partition -> group assignments from lpdump's partition table."""
        lines = (output or "").splitlines()
        start = next((index for index, line in enumerate(lines)
                      if line.strip().casefold() == "partition table:"), None)
        if start is None:
            return {}
        assignments: dict[str, str] = {}
        current_partition: str | None = None
        for line in lines[start + 1:]:
            stripped = line.strip()
            if stripped.casefold() in {"block device table:", "group table:", "super partition layout:"}:
                break
            name_match = re.match(r"Name\s*:\s*([A-Za-z0-9][A-Za-z0-9_.-]{0,126})\s*\Z", stripped, re.I)
            group_match = re.match(r"Group\s*:\s*([A-Za-z0-9][A-Za-z0-9_.-]{0,126})\s*\Z", stripped, re.I)
            if name_match:
                current_partition = name_match.group(1)
            elif group_match and current_partition:
                assignments[current_partition] = group_match.group(1)
        return assignments

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def _logical_size(self, path: Path) -> int:
        if DynamicPartitionInspector.is_sparse_image(path):
            try:
                return self._image_analyzer.inspect(path).logical_size
            except (OSError, ImageAnalysisError) as exc:
                raise DynamicPartitionEditError(f"Nelze zjistit logickou velikost sparse obrazu {path.name}: {exc}") from exc
        return path.stat().st_size

    def edit(
        self,
        source_super: str | Path,
        output_super: str | Path,
        partition_name: str,
        group_name: str,
        image_path: str | Path | None = None,
        *,
        replace: bool = False,
        readonly: bool = False,
    ) -> DynamicPartitionEditResult:
        if not self.lpadd_path or not Path(self.lpadd_path).is_file():
            raise DynamicPartitionEditError("Není nastaven platný lpadd.exe z AOSP system/extras/partition_tools.")
        if not self.lpdump_path or not Path(self.lpdump_path).is_file():
            raise DynamicPartitionEditError("Není nastaven platný lpdump.exe. Po úpravě je nutné ověřit metadata.")

        source = Path(source_super).expanduser().resolve()
        target = Path(output_super).expanduser().resolve()
        partition = self._validate_name(partition_name, "název oddílu")
        group = self._validate_name(group_name, "název skupiny")
        image = Path(image_path).expanduser().resolve() if image_path else None

        if not source.is_file() or source.stat().st_size <= 0:
            raise DynamicPartitionEditError(f"Zdrojový super obraz neexistuje nebo je prázdný: {source}")
        if target == source:
            raise DynamicPartitionEditError("Výstupní cesta nesmí být stejná jako zdroj. lpadd poběží nad pracovní kopií.")
        if target.exists():
            raise DynamicPartitionEditError("Výstupní soubor už existuje. Vyber jiný název; žádný soubor nebude přepsán.")
        if image and (not image.is_file() or image.stat().st_size <= 0):
            raise DynamicPartitionEditError(f"Vstupní partition image neexistuje nebo je prázdný: {image}")
        if image and image == source:
            raise DynamicPartitionEditError("Stejný soubor nemůže být současně super.img i vstupní image oddílu.")

        inspector = DynamicPartitionInspector(
            lpdump_path=self.lpdump_path,
            runner=self._runner,
            simg2img_path=self.simg2img_path,
        )
        try:
            before = inspector.inspect_super_image(source, slot=0)
        except DynamicPartitionError as exc:
            raise DynamicPartitionEditError(f"Nelze načíst metadata zdrojového super obrazu: {exc}") from exc
        existing_partitions = set(before.partition_names)
        existing_groups = set(self.parse_group_names(before.output))
        if not existing_groups:
            raise DynamicPartitionEditError(
                "lpdump nevrátil Group table. Nelze bezpečně ověřit cílovou skupinu; zkontroluj verzi AOSP lpdump."
            )
        if group not in existing_groups:
            raise DynamicPartitionEditError(
                f"Skupina {group!r} v super.img neexistuje. Dostupné skupiny: {', '.join(sorted(existing_groups))}."
            )
        if replace and partition not in existing_partitions:
            raise DynamicPartitionEditError(f"Oddíl {partition!r} neexistuje; nelze použít režim --replace.")
        if not replace and partition in existing_partitions:
            raise DynamicPartitionEditError(
                f"Oddíl {partition!r} už existuje. Zapni nahrazení (--replace), nebo zvol jiný název."
            )

        target.parent.mkdir(parents=True, exist_ok=True)
        work_root = Path(tempfile.mkdtemp(prefix=".acid-lpadd-", dir=str(target.parent)))
        staged_super = work_root / source.name
        try:
            super_size = source.stat().st_size
            super_logical_size = self._logical_size(source)
            image_logical_size = self._logical_size(image) if image else 0
            # The staged copy, a possible unsparsed super, and a possible unsparsed
            # input image all coexist while lpadd handles sparse inputs.
            estimated_extra = super_size + (super_logical_size if DynamicPartitionInspector.is_sparse_image(source) else 0)
            if image and DynamicPartitionInspector.is_sparse_image(image):
                estimated_extra += image_logical_size
            estimated_extra += self.MIN_FREE_OVERHEAD
            free_space = shutil.disk_usage(work_root).free
            if free_space < estimated_extra:
                raise DynamicPartitionEditError(
                    f"Na pracovním disku je málo místa pro bezpečnou úpravu super.img. "
                    f"Volno: {free_space:,} B; odhad potřeby navíc: {estimated_extra:,} B. "
                    "Uvolni místo nebo změň umístění výstupu."
                )

            source_digest = self._sha256(source)
            shutil.copy2(source, staged_super)
            if self._sha256(source) != source_digest:
                raise DynamicPartitionEditError("Zdrojový super obraz se změnil během přípravy. Operace byla zrušena.")

            command = [str(Path(self.lpadd_path).expanduser()), "--readonly"] if readonly else [str(Path(self.lpadd_path).expanduser())]
            if replace:
                command.append("--replace")
            command.extend([str(staged_super), partition, group])
            if image:
                command.append(str(image))

            env = os.environ.copy()
            env["TMPDIR"] = str(work_root)
            env["TMP"] = str(work_root)
            env["TEMP"] = str(work_root)
            proc = self._run(command, 2400, env=env)
            output = self._output(proc)
            if proc.returncode != 0:
                raise DynamicPartitionEditError(output or f"lpadd skončil s kódem {proc.returncode}.")
            if not staged_super.is_file() or staged_super.stat().st_size <= 0:
                raise DynamicPartitionEditError("lpadd nevytvořil platný výstupní super obraz.")

            try:
                after = inspector.inspect_super_image(staged_super, slot=0)
            except DynamicPartitionError as exc:
                raise DynamicPartitionEditError(f"lpadd skončil, ale výstupní metadata nelze ověřit: {exc}") from exc
            if partition not in set(after.partition_names):
                raise DynamicPartitionEditError(
                    f"Výstupní metadata neobsahují oddíl {partition!r}; výsledek nebyl publikován."
                )
            after_groups = set(self.parse_group_names(after.output))
            if group not in after_groups:
                raise DynamicPartitionEditError(
                    f"Výstupní metadata neobsahují skupinu {group!r}; výsledek nebyl publikován."
                )
            partition_groups = self.parse_partition_groups(after.output)
            actual_group = partition_groups.get(partition)
            if actual_group != group:
                raise DynamicPartitionEditError(
                    f"Oddíl {partition!r} je v metadatech přiřazen do skupiny {actual_group!r}, "
                    f"nikoli {group!r}; výsledek nebyl publikován."
                )
            if target.exists():
                raise DynamicPartitionEditError("Cílový soubor vznikl během úpravy. Nebyl přepsán.")
            if self._sha256(source) != source_digest:
                raise DynamicPartitionEditError("Zdrojový super obraz se během lpadd změnil; výsledek nebyl publikován.")

            digest = self._sha256(staged_super)
            file_size = staged_super.stat().st_size
            os.rename(staged_super, target)
            return DynamicPartitionEditResult(
                str(source), str(target), partition, group, "replace" if replace else "add",
                str(image) if image else None, bool(readonly), file_size, digest, source_digest,
                tuple(command), tuple(after.command), output, after.output,
            )
        except DynamicPartitionEditError:
            raise
        except (OSError, shutil.Error) as exc:
            raise DynamicPartitionEditError(f"Úprava super.img selhala: {exc}") from exc
        finally:
            shutil.rmtree(work_root, ignore_errors=True)
