"""Streaming Android Sparse Image to RAW image conversion.

The converter validates the complete sparse chunk stream, expands DONT_CARE
chunks as zero-filled output, validates in-stream and header CRC32 values when
present, and only replaces an existing output after a successful conversion.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import struct
import tempfile
import zlib
from dataclasses import dataclass
from pathlib import Path

from src.core.img_analyzer import (
    SPARSE_MAGIC,
    SPARSE_CHUNK_RAW,
    SPARSE_CHUNK_FILL,
    SPARSE_CHUNK_DONT_CARE,
    SPARSE_CHUNK_CRC32,
    ImageAnalyzer,
    ImageAnalysisError,
)


class SparseConversionError(ValueError):
    """Invalid sparse image or unsafe conversion request."""


@dataclass(frozen=True)
class SparseConversionReport:
    source: str
    destination: str
    logical_size: int
    sha256: str
    crc32: str


class SparseImageConverter:
    CHUNK_BYTES = 1024 * 1024
    MAX_OUTPUT_SIZE = 64 * 1024 * 1024 * 1024
    MAX_HEADER_SIZE = 4096
    MAX_CHUNKS = 2_000_000

    def __init__(self, analyzer: ImageAnalyzer | None = None) -> None:
        self.analyzer = analyzer or ImageAnalyzer()

    def convert(
        self,
        source: str | Path,
        output_dir: str | Path,
        overwrite: bool = False,
        max_output_size: int | None = None,
    ) -> SparseConversionReport:
        source_path = Path(source).expanduser().resolve()
        if not source_path.is_file():
            raise FileNotFoundError(f"Vstupní soubor neexistuje: {source_path}")

        try:
            analysis = self.analyzer.inspect(source_path)
        except ImageAnalysisError as exc:
            raise SparseConversionError(str(exc)) from exc
        if analysis.sparse is None:
            raise SparseConversionError("Vybraný soubor není platný Android Sparse Image.")

        limit = self.MAX_OUTPUT_SIZE if max_output_size is None else int(max_output_size)
        if limit <= 0:
            raise SparseConversionError("Limit výstupní velikosti musí být kladný.")
        logical_size = analysis.sparse.logical_size
        if logical_size > limit:
            raise SparseConversionError(
                f"RAW obraz by měl {logical_size:,} B a překračuje limit {limit:,} B."
            )

        output_root = Path(output_dir).expanduser().resolve()
        output_root.mkdir(parents=True, exist_ok=True)
        free_space = shutil.disk_usage(output_root).free
        if logical_size > free_space:
            raise SparseConversionError(
                f"Pro RAW výstup není na cílovém disku dost místa: "
                f"potřeba {logical_size:,} B, volno {free_space:,} B."
            )
        destination = output_root / f"{source_path.stem}.raw.img"
        if destination.resolve() == source_path:
            raise SparseConversionError("Výstup nesmí přepsat zdrojový Sparse IMG.")
        if destination.exists() and not overwrite:
            raise FileExistsError(f"Výstup již existuje: {destination}")

        temp_path: Path | None = None
        try:
            fd, temp_name = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp", dir=output_root)
            os.close(fd)
            temp_path = Path(temp_name)
            result_crc, result_sha = self._expand(source_path, temp_path, logical_size)
            if temp_path.stat().st_size != logical_size:
                raise SparseConversionError("Výsledná RAW velikost neodpovídá deklarované logické velikosti.")
            temp_path.replace(destination)
            temp_path = None
            return SparseConversionReport(
                source=str(source_path), destination=str(destination), logical_size=logical_size,
                sha256=result_sha, crc32=f"{result_crc:08x}",
            )
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def _expand(self, source: Path, destination: Path, expected_size: int) -> tuple[int, str]:
        with source.open("rb") as inp, destination.open("w+b") as out:
            header = inp.read(28)
            if len(header) != 28:
                raise SparseConversionError("Sparse hlavička je zkrácená.")
            magic, major, minor, file_header_size, chunk_header_size, block_size, total_blocks, total_chunks, image_checksum = struct.unpack(
                "<IHHHHIIII", header
            )
            if magic != SPARSE_MAGIC or major != 1:
                raise SparseConversionError("Neplatná nebo nepodporovaná Android Sparse hlavička.")
            if not (28 <= file_header_size <= self.MAX_HEADER_SIZE):
                raise SparseConversionError("Neplatná délka sparse hlavičky.")
            if not (12 <= chunk_header_size <= self.MAX_HEADER_SIZE):
                raise SparseConversionError("Neplatná délka hlavičky chunku.")
            if block_size < 512 or block_size > 1024 * 1024 or block_size & (block_size - 1):
                raise SparseConversionError("Neplatná velikost sparse bloku.")
            if total_chunks > self.MAX_CHUNKS or total_blocks <= 0:
                raise SparseConversionError("Neplatný počet sparse bloků nebo chunků.")
            if total_blocks * block_size != expected_size:
                raise SparseConversionError("Logická velikost se změnila mezi analýzou a konverzí.")

            inp.seek(file_header_size)
            crc = 0
            sha = hashlib.sha256()
            produced_blocks = 0

            def write_and_hash(data: bytes) -> None:
                nonlocal crc
                out.write(data)
                crc = zlib.crc32(data, crc)
                sha.update(data)

            def write_zeros(length: int) -> None:
                zero = b"\x00" * min(self.CHUNK_BYTES, max(1, length))
                remaining = length
                while remaining:
                    part = zero[:min(len(zero), remaining)]
                    write_and_hash(part)
                    remaining -= len(part)

            for index in range(total_chunks):
                chunk_header = inp.read(chunk_header_size)
                if len(chunk_header) != chunk_header_size:
                    raise SparseConversionError(f"Sparse chunk {index} má zkrácenou hlavičku.")
                chunk_type, _reserved, chunk_blocks, total_size = struct.unpack_from("<HHII", chunk_header, 0)
                if total_size < chunk_header_size:
                    raise SparseConversionError(f"Sparse chunk {index} má neplatnou délku.")
                data_size = total_size - chunk_header_size
                expected_bytes = chunk_blocks * block_size

                if chunk_type == SPARSE_CHUNK_RAW:
                    if data_size != expected_bytes or chunk_blocks == 0:
                        raise SparseConversionError(f"RAW chunk {index} má neplatnou velikost.")
                    remaining = data_size
                    while remaining:
                        part = inp.read(min(self.CHUNK_BYTES, remaining))
                        if not part:
                            raise SparseConversionError(f"RAW chunk {index} je zkrácený.")
                        write_and_hash(part)
                        remaining -= len(part)
                    produced_blocks += chunk_blocks

                elif chunk_type == SPARSE_CHUNK_FILL:
                    if data_size != 4 or chunk_blocks == 0:
                        raise SparseConversionError(f"FILL chunk {index} musí mít čtyřbajtový vzor a neprázdný rozsah.")
                    pattern = inp.read(4)
                    if len(pattern) != 4:
                        raise SparseConversionError(f"FILL chunk {index} nemá úplný vzor.")
                    remaining = expected_bytes
                    repeats_per_write = max(1, self.CHUNK_BYTES // 4)
                    buffer = pattern * repeats_per_write
                    while remaining:
                        part = buffer[:min(len(buffer), remaining)]
                        write_and_hash(part)
                        remaining -= len(part)
                    produced_blocks += chunk_blocks

                elif chunk_type == SPARSE_CHUNK_DONT_CARE:
                    if data_size != 0 or chunk_blocks == 0:
                        raise SparseConversionError(f"DONT_CARE chunk {index} má neplatnou strukturu.")
                    write_zeros(expected_bytes)
                    produced_blocks += chunk_blocks

                elif chunk_type == SPARSE_CHUNK_CRC32:
                    if chunk_blocks != 0 or data_size != 4:
                        raise SparseConversionError(f"CRC32 chunk {index} má neplatnou strukturu.")
                    expected_crc_raw = inp.read(4)
                    if len(expected_crc_raw) != 4:
                        raise SparseConversionError(f"CRC32 chunk {index} je zkrácený.")
                    expected_crc = struct.unpack("<I", expected_crc_raw)[0]
                    if (crc & 0xFFFFFFFF) != expected_crc:
                        raise SparseConversionError(f"CRC32 chunk {index} neodpovídá dosud rozbaleným datům.")
                else:
                    raise SparseConversionError(f"Neznámý typ sparse chunku 0x{chunk_type:04X}.")

                # The declared chunk size includes its complete header. Reading
                # the base header above plus data is sufficient; skip any
                # future header extension bytes explicitly.
                header_extension = chunk_header_size - 12
                if header_extension:
                    # Header extension bytes were included in the initial
                    # read, so no additional stream movement is required.
                    pass

            if produced_blocks != total_blocks:
                raise SparseConversionError("Součet rozbalených bloků nesouhlasí s hlavičkou.")
            if inp.read(1):
                raise SparseConversionError("Za posledním sparse chunkem jsou neočekávaná data.")
            final_crc = crc & 0xFFFFFFFF
            if image_checksum and final_crc != image_checksum:
                raise SparseConversionError("CRC32 celé RAW image neodpovídá sparse hlavičce.")
            out.flush()
            os.fsync(out.fileno())
            return final_crc, sha.hexdigest()
