"""Android boot/vendor_boot image extraction and AVB inspection via AOSP tools."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable


class BootImageError(RuntimeError):
    """Raised when boot-image or AVB tooling cannot complete an operation."""


@dataclass(frozen=True)
class BootImageReport:
    image_path: str
    image_type: str
    output: str
    extracted_files: tuple[str, ...]
    command: tuple[str, ...]
    output_directory: str | None = None


@dataclass(frozen=True)
class AvbImageReport:
    image_path: str
    operation: str
    success: bool
    output: str
    command: tuple[str, ...]


class BootImageInspector:
    """Uses AOSP unpack_bootimg.py and avbtool.py without changing source images."""

    CHAIN_PARTITION_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,126}:[0-9]+:[^\r\n\x00]+\Z")

    def __init__(
        self,
        python_path: str | None = None,
        unpack_bootimg_path: str | None = None,
        avbtool_path: str | None = None,
        runner: Callable | None = None,
    ) -> None:
        self.python_path = python_path
        self.unpack_bootimg_path = unpack_bootimg_path
        self.avbtool_path = avbtool_path
        self._runner = runner or subprocess.run

    @staticmethod
    def detect_image_type(image_path: str | Path) -> str:
        image = Path(image_path).expanduser()
        if not image.is_file():
            raise BootImageError(f"Soubor nebyl nalezen: {image}")
        try:
            with image.open("rb") as stream:
                magic = stream.read(8)
        except OSError as exc:
            raise BootImageError(f"Soubor nelze přečíst: {exc}") from exc
        if magic == b"ANDROID!":
            return "Android boot/recovery image"
        if magic[:8] == b"VNDRBOOT":
            return "Android vendor_boot image"
        raise BootImageError(
            "Soubor nemá hlavičku ANDROID! ani VNDRBOOT. Vyber boot.img, recovery.img nebo vendor_boot.img."
        )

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
            raise BootImageError(f"Příkaz překročil časový limit ({timeout} s): {' '.join(command[:4])}") from exc
        except OSError as exc:
            raise BootImageError(f"Nástroj nelze spustit: {exc}") from exc

    @staticmethod
    def _output(proc: subprocess.CompletedProcess) -> str:
        return "\n".join(part.rstrip() for part in (proc.stdout or "", proc.stderr or "") if part and part.strip()).strip()

    def _python_script_command(self, script_path: str, *args: str) -> list[str]:
        if not self.python_path:
            raise BootImageError("Není nastaven Python. Vyber python.exe pro AOSP nástroje.")
        if not Path(self.python_path).is_file():
            raise BootImageError(f"Python nebyl nalezen: {self.python_path}")
        if not script_path:
            raise BootImageError("Není nastaven požadovaný AOSP Python nástroj.")
        script = Path(script_path).expanduser().resolve()
        if not script.is_file():
            raise BootImageError(f"AOSP skript nebyl nalezen: {script}")
        return [str(Path(self.python_path).expanduser()), str(script), *args]

    @staticmethod
    def _collect_files(staging: Path) -> tuple[Path, ...]:
        files: list[Path] = []
        root = staging.resolve()
        for item in staging.rglob("*"):
            if item.is_symlink():
                raise BootImageError("AOSP nástroj vytvořil symlink; výstup byl odmítnut.")
            if item.is_file():
                resolved = item.resolve()
                if root not in resolved.parents:
                    raise BootImageError("Výstup AOSP nástroje opustil pracovní složku.")
                files.append(item)
        if not files:
            raise BootImageError("unpack_bootimg skončil bez chyb, ale nevytvořil žádné soubory.")
        return tuple(sorted(files, key=lambda item: str(item.relative_to(staging)).casefold()))

    def inspect_boot_image(self, image_path: str | Path) -> BootImageReport:
        image_type = self.detect_image_type(image_path)
        image = Path(image_path).expanduser().resolve()
        if not self.unpack_bootimg_path:
            raise BootImageError("Není nastaven unpack_bootimg.py z AOSP system/tools/mkbootimg.")
        with tempfile.TemporaryDirectory(prefix="acid-boot-inspect-") as temporary:
            staging = Path(temporary) / "unpacked"
            staging.mkdir()
            command = self._python_script_command(
                self.unpack_bootimg_path,
                "--boot_img", str(image), "--out", str(staging), "--format=info",
            )
            proc = self._run(self._runner, command, 300)
            output = self._output(proc)
            if proc.returncode != 0:
                raise BootImageError(output or f"unpack_bootimg skončil s kódem {proc.returncode}.")
            files = self._collect_files(staging)
            names = tuple(str(item.relative_to(staging)) for item in files)
            return BootImageReport(str(image), image_type, output, names, tuple(command), None)

    def unpack_boot_image(
        self,
        image_path: str | Path,
        output_directory: str | Path,
    ) -> BootImageReport:
        image_type = self.detect_image_type(image_path)
        image = Path(image_path).expanduser().resolve()
        if not self.unpack_bootimg_path:
            raise BootImageError("Není nastaven unpack_bootimg.py z AOSP system/tools/mkbootimg.")
        target = Path(output_directory).expanduser().resolve()
        if target.exists():
            raise BootImageError("Cílová složka už existuje. Vyber nový název, aby nedošlo k přepsání.")
        target.parent.mkdir(parents=True, exist_ok=True)
        work_root = Path(tempfile.mkdtemp(prefix=".acid-unpack-boot-", dir=str(target.parent)))
        staging = work_root / "unpacked"
        staging.mkdir()
        try:
            command = self._python_script_command(
                self.unpack_bootimg_path,
                "--boot_img", str(image), "--out", str(staging), "--format=info",
            )
            proc = self._run(self._runner, command, 900)
            output = self._output(proc)
            if proc.returncode != 0:
                raise BootImageError(output or f"unpack_bootimg skončil s kódem {proc.returncode}.")
            files = self._collect_files(staging)
            if target.exists():
                raise BootImageError("Cílová složka během extrakce vznikla. Výsledek nebyl přepsán.")
            os.rename(staging, target)
            names = tuple(str(item.relative_to(staging)) for item in files)
            shutil.rmtree(work_root, ignore_errors=True)
            return BootImageReport(str(image), image_type, output, names, tuple(command), str(target))
        except Exception:
            shutil.rmtree(work_root, ignore_errors=True)
            raise

    def inspect_avb_image(self, image_path: str | Path) -> AvbImageReport:
        image = Path(image_path).expanduser().resolve()
        if not image.is_file():
            raise BootImageError(f"AVB image nebyl nalezen: {image}")
        if not self.avbtool_path:
            raise BootImageError("Není nastaven avbtool.py z AOSP platform/external/avb.")
        command = self._python_script_command(self.avbtool_path, "info_image", "--image", str(image))
        proc = self._run(self._runner, command, 180)
        output = self._output(proc)
        if proc.returncode != 0:
            raise BootImageError(output or f"avbtool info_image skončil s kódem {proc.returncode}.")
        return AvbImageReport(str(image), "info_image", True, output, tuple(command))

    def verify_avb_image(
        self,
        image_path: str | Path,
        public_key: str | Path | None = None,
        expected_chain_partitions: Iterable[str] = (),
    ) -> AvbImageReport:
        image = Path(image_path).expanduser().resolve()
        if not image.is_file():
            raise BootImageError(f"AVB image nebyl nalezen: {image}")
        if not self.avbtool_path:
            raise BootImageError("Není nastaven avbtool.py z AOSP platform/external/avb.")
        args = ["verify_image", "--image", str(image)]
        if public_key:
            key = Path(public_key).expanduser().resolve()
            if not key.is_file():
                raise BootImageError(f"Veřejný klíč nebyl nalezen: {key}")
            args.extend(["--key", str(key)])
        for expected in expected_chain_partitions:
            value = str(expected).strip()
            if not self.CHAIN_PARTITION_RE.fullmatch(value):
                raise BootImageError(f"Neplatný expected chain partition záznam: {value!r}")
            args.extend(["--expected_chain_partition", value])
        command = self._python_script_command(self.avbtool_path, *args)
        proc = self._run(self._runner, command, 900)
        output = self._output(proc)
        return AvbImageReport(str(image), "verify_image", proc.returncode == 0, output, tuple(command))

    def calculate_vbmeta_digest(self, image_path: str | Path, algorithm: str = "sha256") -> AvbImageReport:
        image = Path(image_path).expanduser().resolve()
        if not image.is_file():
            raise BootImageError(f"AVB image nebyl nalezen: {image}")
        if not self.avbtool_path:
            raise BootImageError("Není nastaven avbtool.py z AOSP platform/external/avb.")
        if algorithm not in {"sha256", "sha512"}:
            raise BootImageError("Podporované digest algoritmy jsou sha256 a sha512.")
        command = self._python_script_command(
            self.avbtool_path, "calculate_vbmeta_digest", "--hash_algorithm", algorithm, "--image", str(image)
        )
        proc = self._run(self._runner, command, 900)
        output = self._output(proc)
        if proc.returncode != 0:
            raise BootImageError(output or f"avbtool calculate_vbmeta_digest skončil s kódem {proc.returncode}.")
        return AvbImageReport(str(image), "calculate_vbmeta_digest", True, output, tuple(command))
