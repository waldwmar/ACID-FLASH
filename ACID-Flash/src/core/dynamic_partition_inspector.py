"""Inspect and unpack Android dynamic-partition super images using AOSP tools."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable


class DynamicPartitionError(RuntimeError):
    """Raised when super-image metadata or extraction cannot be completed."""


@dataclass(frozen=True)
class DynamicPartitionReport:
    image_path: str
    slot: int
    partition_names: tuple[str, ...]
    output: str
    command: tuple[str, ...]
    preprocessing_commands: tuple[tuple[str, ...], ...] = ()


@dataclass(frozen=True)
class DynamicPartitionExtraction:
    image_path: str
    output_directory: str
    slot: int
    extracted_files: tuple[str, ...]
    command: tuple[str, ...]
    preprocessing_commands: tuple[tuple[str, ...], ...] = ()


class DynamicPartitionInspector:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    PARTITION_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,126}\Z")
    SLOT_RE = re.compile(r"[0-3]\Z")

    def __init__(
        self,
        adb_path: str | None = None,
        lpdump_path: str | None = None,
        lpunpack_path: str | None = None,
        runner: Callable | None = None,
        simg2img_path: str | None = None,
    ) -> None:
        self.adb_path = adb_path
        self.lpdump_path = lpdump_path
        self.lpunpack_path = lpunpack_path
        self.simg2img_path = simg2img_path
        self._runner = runner or subprocess.run

    @classmethod
    def _validate_slot(cls, slot: int | str) -> int:
        value = str(slot).strip()
        if not cls.SLOT_RE.fullmatch(value):
            raise DynamicPartitionError("Slot musí být celé číslo 0–3.")
        return int(value)

    @classmethod
    def _validate_partition(cls, name: str) -> str:
        value = str(name or "").strip()
        if not cls.PARTITION_RE.fullmatch(value):
            raise DynamicPartitionError(f"Neplatný název logického oddílu: {name!r}")
        return value

    @classmethod
    def _validate_serial(cls, serial: str) -> None:
        if not cls.SERIAL_RE.fullmatch(serial or ""):
            raise DynamicPartitionError("Neplatné sériové číslo ADB zařízení.")

    @staticmethod
    def is_sparse_image(image_path: str | Path) -> bool:
        """Return True when the file begins with Android sparse-image magic."""
        try:
            with Path(image_path).open("rb") as stream:
                return stream.read(4) == bytes.fromhex("3aff26ed")
        except OSError as exc:
            raise DynamicPartitionError(f"Nelze přečíst hlavičku obrazu: {exc}") from exc

    @staticmethod
    def parse_partition_names(output: str) -> tuple[str, ...]:
        """Best-effort parser for lpdump text output across AOSP versions."""
        found: list[str] = []
        patterns = (
            re.compile(r"^\s*Name:\s*([A-Za-z0-9][A-Za-z0-9_.-]{0,126})\s*$", re.I),
            re.compile(r"^\s*Partition name:\s*([A-Za-z0-9][A-Za-z0-9_.-]{0,126})\s*$", re.I),
            re.compile(r"^\s*name\s*[:=]\s*['\"]?([A-Za-z0-9][A-Za-z0-9_.-]{0,126})['\"]?\s*,?\s*$", re.I),
        )
        for line in (output or "").splitlines():
            if re.match(r"^\s*(?:Group table|Block device table|Super partition layout):", line, re.I):
                break
            for pattern in patterns:
                match = pattern.match(line)
                if match:
                    name = match.group(1)
                    if name not in found:
                        found.append(name)
                    break
        return tuple(found)

    @staticmethod
    def _run(runner: Callable, command: list[str], timeout: int) -> subprocess.CompletedProcess:
        try:
            return runner(
                command,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise DynamicPartitionError(f"Příkaz překročil časový limit ({timeout} s): {' '.join(command[:3])}") from exc
        except OSError as exc:
            raise DynamicPartitionError(f"Nástroj nelze spustit: {exc}") from exc

    @staticmethod
    def _output(proc: subprocess.CompletedProcess) -> str:
        return "\n".join(part.rstrip() for part in (proc.stdout or "", proc.stderr or "") if part and part.strip()).strip()

    def inspect_super_image(self, image_path: str | Path, slot: int | str = 0) -> DynamicPartitionReport:
        slot_number = self._validate_slot(slot)
        image = Path(image_path).expanduser().resolve()
        if not image.is_file():
            raise DynamicPartitionError(f"Soubor super.img nebyl nalezen: {image}")
        if not self.lpdump_path:
            raise DynamicPartitionError("Není nastaven lpdump. Vyber AOSP lpdump.exe v nastavení Dynamických oddílů.")
        preprocessing_commands: list[tuple[str, ...]] = []
        temporary_root: str | None = None
        lpdump_image = image
        try:
            if self.is_sparse_image(image):
                if not self.simg2img_path:
                    raise DynamicPartitionError(
                        "Vybraný super obraz je Android sparse. Nastav simg2img.exe pro převod před čtením metadat."
                    )
                temporary_root = tempfile.mkdtemp(prefix="acid-lpdump-")
                lpdump_image = Path(temporary_root) / "super.raw.img"
                preprocess = [str(self.simg2img_path), str(image), str(lpdump_image)]
                converted = self._run(self._runner, preprocess, 900)
                preprocess_output = self._output(converted)
                preprocessing_commands.append(tuple(preprocess))
                if converted.returncode != 0 or not lpdump_image.is_file() or lpdump_image.stat().st_size <= 0:
                    raise DynamicPartitionError(
                        preprocess_output or "simg2img nevytvořil raw obraz pro lpdump."
                    )
            command = [str(self.lpdump_path), f"--slot={slot_number}", str(lpdump_image)]
            proc = self._run(self._runner, command, 900 if temporary_root else 90)
            output = self._output(proc)
            if proc.returncode != 0:
                raise DynamicPartitionError(output or f"lpdump skončil s kódem {proc.returncode}.")
            if not output:
                raise DynamicPartitionError("lpdump nevrátil metadata super.img.")
            names = self.parse_partition_names(output)
            return DynamicPartitionReport(
                str(image), slot_number, names, output[:200_000], tuple(command), tuple(preprocessing_commands)
            )
        finally:
            if temporary_root:
                shutil.rmtree(temporary_root, ignore_errors=True)

    def extract_super_image(
        self,
        image_path: str | Path,
        output_directory: str | Path,
        slot: int | str = 0,
        partitions: Iterable[str] | None = None,
        additional_images: Iterable[str | Path] | None = None,
    ) -> DynamicPartitionExtraction:
        slot_number = self._validate_slot(slot)
        image = Path(image_path).expanduser().resolve()
        if not image.is_file():
            raise DynamicPartitionError(f"Soubor super.img nebyl nalezen: {image}")
        if not self.lpunpack_path:
            raise DynamicPartitionError("Není nastaven lpunpack. Vyber AOSP lpunpack.exe v nastavení Dynamických oddílů.")
        target = Path(output_directory).expanduser().resolve()
        if target.exists():
            raise DynamicPartitionError("Cílová složka už existuje. Vyber nový název, aby nedošlo k přepsání dat.")
        parent = target.parent
        parent.mkdir(parents=True, exist_ok=True)
        requested = tuple(dict.fromkeys(self._validate_partition(name) for name in (partitions or ())))
        image_list = [image]
        for extra in additional_images or ():
            extra_path = Path(extra).expanduser().resolve()
            if not extra_path.is_file():
                raise DynamicPartitionError(f"Doplňkový super obraz nebyl nalezen: {extra_path}")
            if extra_path != image and extra_path not in image_list:
                image_list.append(extra_path)
        work_root = Path(tempfile.mkdtemp(prefix=".acid-lpunpack-", dir=str(parent)))
        staging = work_root / "extracted"
        staging.mkdir()
        preprocessing_commands: list[tuple[str, ...]] = []
        unpack_images: list[Path] = []
        command: list[str] = []
        try:
            for index, source_image in enumerate(image_list):
                if self.is_sparse_image(source_image):
                    if not self.simg2img_path:
                        raise DynamicPartitionError(
                            f"{source_image.name} je Android sparse obraz. Nastav simg2img.exe; AOSP lpunpack vyžaduje raw super image."
                        )
                    converted = work_root / f"super-{index}.raw.img"
                    preprocess = [str(self.simg2img_path), str(source_image), str(converted)]
                    proc = self._run(self._runner, preprocess, 900)
                    pre_output = self._output(proc)
                    if proc.returncode != 0 or not converted.is_file() or converted.stat().st_size <= 0:
                        raise DynamicPartitionError(pre_output or f"simg2img nevytvořil raw obraz pro {source_image.name}.")
                    source_image = converted
                    preprocessing_commands.append(tuple(preprocess))
                unpack_images.append(source_image)
            command = [str(self.lpunpack_path), f"--slot={slot_number}"]
            for extra_image in unpack_images[1:]:
                command.append(f"--image={extra_image}")
            for name in requested:
                command.append(f"--partition={name}")
            command.extend([str(unpack_images[0]), str(staging)])
            proc = self._run(self._runner, command, 900)
            output = self._output(proc)
            if proc.returncode != 0:
                raise DynamicPartitionError(output or f"lpunpack skončil s kódem {proc.returncode}.")
            files: list[Path] = []
            for item in staging.rglob("*"):
                if item.is_symlink():
                    raise DynamicPartitionError("lpunpack vytvořil symlink; extrakce byla odmítnuta.")
                if item.is_file():
                    resolved = item.resolve()
                    if staging.resolve() not in resolved.parents:
                        raise DynamicPartitionError("Výstup lpunpack opustil pracovní složku.")
                    if item.stat().st_size <= 0:
                        raise DynamicPartitionError(f"lpunpack vytvořil prázdný soubor: {item.name}")
                    files.append(item)
            if not files:
                raise DynamicPartitionError("lpunpack skončil bez chyb, ale nevytvořil žádné oddíly.")
            if requested:
                produced_stems = {item.stem.casefold() for item in files}
                missing = [name for name in requested if name.casefold() not in produced_stems]
                if missing:
                    raise DynamicPartitionError("Nebyly vytvořeny vybrané oddíly: " + ", ".join(missing))
            if target.exists():
                raise DynamicPartitionError("Cílová složka během extrakce vznikla. Výsledek nebyl přepsán.")
            os.rename(staging, target)
            final_files = tuple(str(target / item.relative_to(staging)) for item in files)
            shutil.rmtree(work_root, ignore_errors=True)
            return DynamicPartitionExtraction(
                str(image), str(target), slot_number, final_files, tuple(command), tuple(preprocessing_commands)
            )
        except Exception:
            shutil.rmtree(work_root, ignore_errors=True)
            raise

    def inspect_device(self, serial: str, slot: int | str | None = None) -> dict[str, str]:
        if not self.adb_path:
            raise DynamicPartitionError("ADB nebylo nalezeno. Nastav Android Platform-Tools.")
        self._validate_serial(serial)
        report: dict[str, str] = {"Sériové číslo": serial}
        checks = (
            ("Model", ["shell", "getprop", "ro.product.model"]),
            ("Produkt", ["shell", "getprop", "ro.product.device"]),
            ("Aktivní slot (property)", ["shell", "getprop", "ro.boot.slot_suffix"]),
            ("Dynamic partitions property", ["shell", "getprop", "ro.boot.dynamic_partitions"]),
            ("Super partition property", ["shell", "getprop", "ro.boot.super_partition"]),
            ("Počet slotů", ["shell", "bootctl", "get-number-slots"]),
            ("Aktivní slot (bootctl)", ["shell", "bootctl", "get-current-slot"]),
            ("Super odkazy", ["shell", "ls", "-l", "/dev/block/by-name/super", "/dev/block/bootdevice/by-name/super"]),
            ("Logical mapper", ["shell", "ls", "-l", "/dev/block/mapper"]),
        )
        for label, suffix in checks:
            command = [str(self.adb_path), "-s", serial, *suffix]
            try:
                proc = self._run(self._runner, command, 20)
                output = self._output(proc)
                report[label] = output[:12_000] if proc.returncode == 0 and output else (output[:4_000] or f"Nedostupné (kód {proc.returncode}).")
            except DynamicPartitionError as exc:
                report[label] = str(exc)
        chosen_slot = self._validate_slot(slot) if slot is not None else None
        if chosen_slot is None:
            current = report.get("Aktivní slot (bootctl)", "").strip()
            if current in {"0", "1", "2", "3"}:
                chosen_slot = int(current)
            else:
                suffix = report.get("Aktivní slot (property)", "").strip().lower()
                chosen_slot = 0 if suffix in {"_a", "a"} else 1 if suffix in {"_b", "b"} else 0
        report["Použitý slot pro lpdump"] = str(chosen_slot)
        super_name = report.get("Super partition property", "").strip()
        if super_name and not self.PARTITION_RE.fullmatch(super_name):
            super_name = ""
        slot_suffix = report.get("Aktivní slot (property)", "").strip().lower()
        if slot_suffix and not re.fullmatch(r"_?[ab]", slot_suffix):
            slot_suffix = ""
        preferred_name = super_name + slot_suffix if super_name and slot_suffix else super_name
        candidate_names = [preferred_name, "super", "super_a" if chosen_slot == 0 else "super_b"]
        paths: list[str] = []
        for name in dict.fromkeys(item for item in candidate_names if item):
            for base in ("/dev/block/by-name", "/dev/block/bootdevice/by-name"):
                path = f"{base}/{name}"
                if path not in paths:
                    paths.append(path)
        last_output = ""
        succeeded = False
        # First use the normal shell identity on likely super block links.
        for path in paths[:4]:
            command = [str(self.adb_path), "-s", serial, "shell", "lpdump", f"--slot={chosen_slot}", path]
            try:
                proc = self._run(self._runner, command, 20)
                output = self._output(proc)
                if output:
                    last_output = f"[shell: {path}]\n{output}"
                if proc.returncode == 0 and output:
                    report["Metadata super přes zařízení"] = last_output[:50_000]
                    succeeded = True
                    break
            except DynamicPartitionError as exc:
                last_output = str(exc)
        # If shell permissions are insufficient, try an already-installed su.
        # This is read-only and does not install or change a root provider.
        if not succeeded:
            for path in paths[:2]:
                shell_command = f"lpdump --slot={chosen_slot} {path}"
                command = [str(self.adb_path), "-s", serial, "shell", "su", "-c", shell_command]
                try:
                    proc = self._run(self._runner, command, 20)
                    output = self._output(proc)
                    if output:
                        last_output = f"[su: {path}]\n{output}"
                    if proc.returncode == 0 and output:
                        report["Metadata super přes zařízení"] = last_output[:50_000]
                        succeeded = True
                        break
                except DynamicPartitionError as exc:
                    last_output = str(exc)
        if not succeeded:
            report["Metadata super přes zařízení"] = (last_output[:8_000] or
                "lpdump není dostupný, super nebyl nalezen nebo shell/su nemá oprávnění číst metadata.")
        report["Poznámka"] = (
            "Report používá pouze čtecí ADB příkazy. Metadata se nejprve čtou pod běžným shellem a poté přes již dostupné su; "
            "ACID FLASH neinstaluje root ani nemění oprávnění. Pro offline super.img použij lpdump.exe a lpunpack.exe."
        )
        return report
