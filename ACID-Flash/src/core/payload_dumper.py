"""Read and safely reconstruct supported Android full and delta OTA partitions.

Supported operations are REPLACE / REPLACE_BZ / REPLACE_XZ, SOURCE_COPY,
legacy MOVE and ZERO. Source-dependent operations require a matching original
partition image whose declared size and optional hashes are verified. Operations
that cannot be reconstructed deterministically (DISCARD and binary diff
variants) are rejected rather than approximated.
"""
from __future__ import annotations

import bz2
import hashlib
import lzma
import os
import re
import shutil
import struct
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import PurePosixPath
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

MAGIC = b"CrAU"
MAX_MANIFEST_SIZE = 128 * 1024 * 1024
MAX_METADATA_SIGNATURE_SIZE = 32 * 1024 * 1024
MAX_PARTITION_SIZE = 32 * 1024 * 1024 * 1024
MAX_OPERATION_DATA_SIZE = 256 * 1024 * 1024
MAX_OPERATION_OUTPUT_SIZE = 256 * 1024 * 1024
MAX_OTA_ZIP_PAYLOAD_SIZE = 64 * 1024 * 1024 * 1024
SUPPORTED_REPLACE_TYPES = {0, 1, 8}
SUPPORTED_SOURCE_COPY_TYPES = {2, 4}
SUPPORTED_ZERO_TYPES = {6}
SUPPORTED_RECONSTRUCTION_TYPES = SUPPORTED_REPLACE_TYPES | SUPPORTED_SOURCE_COPY_TYPES | SUPPORTED_ZERO_TYPES
OPERATION_NAMES = {
    0: "REPLACE", 1: "REPLACE_BZ", 2: "MOVE", 3: "BSDIFF",
    4: "SOURCE_COPY", 5: "SOURCE_BSDIFF", 6: "ZERO", 7: "DISCARD",
    8: "REPLACE_XZ", 9: "PUFFDIFF", 10: "BROTLI_BSDIFF", 11: "ZUCCHINI",
    12: "LZ4DIFF_BSDIFF", 13: "LZ4DIFF_PUFFDIFF",
}


class PayloadError(ValueError):
    """Invalid, unsupported, or unsafe OTA payload."""


@dataclass(frozen=True)
class Extent:
    start_block: int
    num_blocks: int


@dataclass
class PayloadOperation:
    op_type: int
    data_offset: int
    data_length: int
    src_extents: list[Extent] = field(default_factory=list)
    dst_extents: list[Extent] = field(default_factory=list)
    data_sha256: bytes = b""
    src_sha256: bytes = b""

    @property
    def name(self) -> str:
        return OPERATION_NAMES.get(self.op_type, f"UNKNOWN_{self.op_type}")


@dataclass
class PayloadPartition:
    name: str
    size_bytes: int
    sha256: bytes
    operations: list[PayloadOperation]
    old_size_bytes: int = 0
    old_sha256: bytes = b""
    extractable: bool = False
    reason: str = ""


@dataclass
class PayloadReport:
    path: str
    file_size: int
    major_version: int
    minor_version: int
    block_size: int
    metadata_signature_size: int
    data_offset: int
    partitions: list[PayloadPartition] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def extractable_count(self) -> int:
        return sum(item.extractable for item in self.partitions)


# Minimal protobuf wire decoder. Only the fields required from update_metadata.proto
# are interpreted; unknown fields are safely skipped according to their wire type.
def _read_varint(data: bytes, offset: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while offset < len(data) and shift < 70:
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, offset
        shift += 7
    raise PayloadError("Neplatný nebo nedokončený protobuf varint.")


def _fields(data: bytes) -> Iterator[tuple[int, int, int | bytes]]:
    offset = 0
    while offset < len(data):
        tag, offset = _read_varint(data, offset)
        field_number, wire_type = tag >> 3, tag & 7
        if field_number <= 0:
            raise PayloadError("Protobuf obsahuje neplatné číslo pole.")
        if wire_type == 0:
            value, offset = _read_varint(data, offset)
        elif wire_type == 1:
            if offset + 8 > len(data):
                raise PayloadError("Protobuf obsahuje zkrácené fixed64 pole.")
            value = data[offset:offset + 8]
            offset += 8
        elif wire_type == 2:
            length, offset = _read_varint(data, offset)
            if length > len(data) - offset:
                raise PayloadError("Protobuf obsahuje neplatnou délku pole.")
            value = data[offset:offset + length]
            offset += length
        elif wire_type == 5:
            if offset + 4 > len(data):
                raise PayloadError("Protobuf obsahuje zkrácené fixed32 pole.")
            value = data[offset:offset + 4]
            offset += 4
        else:
            raise PayloadError(f"Nepodporovaný protobuf wire type: {wire_type}.")
        yield field_number, wire_type, value


def _one_varint(data: bytes, field_number: int, default: int = 0) -> int:
    for number, wire, value in _fields(data):
        if number == field_number and wire == 0:
            return int(value)
    return default


def _one_bytes(data: bytes, field_number: int) -> bytes:
    for number, wire, value in _fields(data):
        if number == field_number and wire == 2:
            return bytes(value)
    return b""


def _many_bytes(data: bytes, field_number: int) -> list[bytes]:
    return [bytes(value) for number, wire, value in _fields(data)
            if number == field_number and wire == 2]


def _parse_extent(raw: bytes) -> Extent:
    start = _one_varint(raw, 1, 0)
    count = _one_varint(raw, 2, 0)
    if count <= 0 or start == 0xFFFFFFFFFFFFFFFF:
        raise PayloadError("OTA obsahuje nepodporovaný nebo prázdný cílový extent.")
    return Extent(start, count)


def _parse_operation(raw: bytes) -> PayloadOperation:
    op_type = _one_varint(raw, 1, -1)
    if op_type < 0:
        raise PayloadError("OTA operace nemá povinný typ.")
    src_extents = [_parse_extent(item) for item in _many_bytes(raw, 4)]
    dst_extents = [_parse_extent(item) for item in _many_bytes(raw, 6)]
    return PayloadOperation(
        op_type=op_type,
        data_offset=_one_varint(raw, 2, 0),
        data_length=_one_varint(raw, 3, 0),
        src_extents=src_extents,
        dst_extents=dst_extents,
        data_sha256=_one_bytes(raw, 8),
        src_sha256=_one_bytes(raw, 9),
    )


def _parse_partition(raw: bytes) -> PayloadPartition:
    name_raw = _one_bytes(raw, 1)
    try:
        name = name_raw.decode("utf-8").strip()
    except UnicodeDecodeError as exc:
        raise PayloadError("Název oddílu v OTA není platné UTF-8.") from exc
    if not name or not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", name):
        raise PayloadError(f"OTA obsahuje neplatný název oddílu: {name!r}.")

    old_info = _one_bytes(raw, 6)  # PartitionUpdate.old_partition_info
    new_info = _one_bytes(raw, 7)  # PartitionUpdate.new_partition_info
    old_size = _one_varint(old_info, 1, 0) if old_info else 0
    old_digest = _one_bytes(old_info, 2) if old_info else b""
    new_size = _one_varint(new_info, 1, 0) if new_info else 0
    new_digest = _one_bytes(new_info, 2) if new_info else b""
    operations = [_parse_operation(item) for item in _many_bytes(raw, 8)]
    return PayloadPartition(name, new_size, new_digest, operations, old_size, old_digest)


def _sha256_file(path: Path) -> bytes:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.digest()




def _hash_source_extents(path: Path, extents: list[Extent], block_size: int) -> bytes:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for extent in extents:
            remaining = extent.num_blocks * block_size
            stream.seek(extent.start_block * block_size)
            while remaining:
                chunk = stream.read(min(1024 * 1024, remaining))
                if not chunk:
                    raise PayloadError("Zdrojový extent je zkrácený.")
                digest.update(chunk)
                remaining -= len(chunk)
    return digest.digest()


def _coverage_and_reason(partition: PayloadPartition, block_size: int, data_offset: int,
                         file_size: int, minor_version: int,
                         source_image: Path | None = None) -> str:
    if partition.size_bytes <= 0 or partition.size_bytes > MAX_PARTITION_SIZE:
        return "Neplatná nebo příliš velká cílová velikost oddílu."
    if partition.size_bytes % block_size:
        return "Velikost oddílu není zarovnaná na OTA block_size; přesná rekonstrukce není bezpečná."
    if not partition.operations:
        return "Oddíl neobsahuje žádné instalační operace."

    total_blocks = partition.size_bytes // block_size
    unsupported = sorted({op.name for op in partition.operations
                          if op.op_type not in SUPPORTED_RECONSTRUCTION_TYPES})
    if unsupported:
        return "Obsahuje nepodporované delta operace: " + ", ".join(unsupported) + "."

    uses_source = any(op.op_type in SUPPORTED_SOURCE_COPY_TYPES for op in partition.operations)
    source_size = 0
    if uses_source:
        if source_image is None:
            source_kinds = ", ".join(sorted({op.name for op in partition.operations
                                             if op.op_type in SUPPORTED_SOURCE_COPY_TYPES}))
            return (f"Delta OTA operace {source_kinds} vyžadují původní IMG oddílu. "
                    "Vyber složku se zdrojovými IMG a znovu analyzuj.")
        if not source_image.is_file():
            return f"Původní IMG oddílu nebyl nalezen: {source_image}."
        source_size = source_image.stat().st_size
        if partition.old_size_bytes <= 0:
            return "Delta OTA neobsahuje platnou old_partition_info pro zdrojový oddíl."
        if source_size != partition.old_size_bytes:
            return (f"Velikost původního {partition.name}.img nesouhlasí s OTA manifestem "
                    f"({source_size} B vs {partition.old_size_bytes} B).")
        if partition.old_size_bytes % block_size:
            return "Velikost původního oddílu není zarovnaná na OTA block_size."
        if partition.old_sha256:
            if len(partition.old_sha256) != 32:
                return "SHA-256 původního oddílu v OTA manifestu má neplatnou délku."
            try:
                if _sha256_file(source_image) != partition.old_sha256:
                    return f"SHA-256 původního {partition.name}.img nesouhlasí s old_partition_info."
            except OSError as exc:
                return f"Původní IMG oddílu nelze přečíst: {exc}"

    intervals: list[tuple[int, int]] = []
    for operation in partition.operations:
        if operation.op_type not in SUPPORTED_RECONSTRUCTION_TYPES:
            return f"Obsahuje operaci {operation.name}, která zatím není podporována pro bezpečnou rekonstrukci."
        if not operation.dst_extents:
            return f"Operace {operation.name} nemá cílové extenty."
        extent_blocks = 0
        for extent in operation.dst_extents:
            end = extent.start_block + extent.num_blocks
            if end > total_blocks:
                return "Cílový extent přesahuje deklarovanou velikost oddílu."
            intervals.append((extent.start_block, end))
            extent_blocks += extent.num_blocks
        expected_bytes = extent_blocks * block_size
        if expected_bytes <= 0 or expected_bytes > MAX_OPERATION_OUTPUT_SIZE:
            return "Výstup jedné operace je prázdný nebo přesahuje bezpečný limit 256 MiB."

        if operation.op_type in SUPPORTED_REPLACE_TYPES:
            if operation.op_type == 8 and minor_version < 3:
                return "REPLACE_XZ vyžaduje payload minor version alespoň 3 podle AOSP."
            if operation.data_length <= 0 or operation.data_length > MAX_OPERATION_DATA_SIZE:
                return "Velikost datové operace je prázdná nebo překračuje bezpečný limit 256 MiB."
            if data_offset + operation.data_offset + operation.data_length > file_size:
                return "Datová operace odkazuje mimo soubor payload.bin."
            if operation.data_length > file_size:
                return "Neplatná délka datové operace."
            if operation.src_extents:
                return f"Operace {operation.name} nečekaně obsahuje zdrojové extenty."
        elif operation.op_type in SUPPORTED_SOURCE_COPY_TYPES:
            if operation.op_type == 4 and minor_version < 2:
                return "SOURCE_COPY vyžaduje payload minor version alespoň 2 podle AOSP."
            if not operation.src_extents:
                return f"Operace {operation.name} nemá zdrojové extenty."
            source_blocks = 0
            for extent in operation.src_extents:
                end = extent.start_block + extent.num_blocks
                if end > (source_size // block_size):
                    return "Zdrojový extent přesahuje původní IMG oddílu."
                source_blocks += extent.num_blocks
            if source_blocks != extent_blocks:
                return f"Počet zdrojových a cílových bloků operace {operation.name} se neshoduje."
            if operation.data_length or operation.data_offset:
                return f"Operace {operation.name} nesmí odkazovat na datový blob payloadu."
            if operation.src_sha256:
                if len(operation.src_sha256) != 32:
                    return "Kontrolní SHA-256 zdrojových dat má neplatnou délku."
                try:
                    if _hash_source_extents(source_image, operation.src_extents, block_size) != operation.src_sha256:
                        return f"SHA-256 zdrojových dat operace {operation.name} nesouhlasí."
                except OSError as exc:
                    return f"Zdrojový IMG nelze přečíst: {exc}"
        elif operation.op_type == 6:
            if minor_version < 4:
                return "ZERO vyžaduje payload minor version alespoň 4 podle AOSP."
            if operation.data_length or operation.data_offset or operation.src_extents:
                return "ZERO nesmí obsahovat datový blob ani zdrojové extenty."

        if operation.data_sha256 and len(operation.data_sha256) != 32:
            return "Kontrolní SHA-256 datového blobu má neplatnou délku."

    intervals.sort()
    cursor = 0
    for start, end in intervals:
        if start < cursor:
            return "Cílové extenty se překrývají; nelze bezpečně rekonstruovat výsledný obraz."
        if start > cursor:
            return "OTA nepokrývá celý cílový oddíl; rekonstrukce by nebyla úplná."
        cursor = end
    if cursor != total_blocks:
        return "OTA nepokrývá celý cílový oddíl; rekonstrukce by nebyla úplná."
    return ""


class PayloadDumper:
    @contextmanager
    def _resolve_payload_source(self, source: str | Path):
        """Yield a payload.bin path, staging a ZIP member without extracting paths.

        Only a single member whose basename is exactly payload.bin is accepted.
        The member is streamed to a private temporary directory, so ZIP path
        traversal entries are never written to disk.
        """
        path = Path(source).expanduser().resolve()
        if path.suffix.casefold() != ".zip":
            yield path
            return
        if not path.is_file():
            raise FileNotFoundError(f"Soubor neexistuje: {path}")
        try:
            with zipfile.ZipFile(path, "r") as archive:
                matches = [info for info in archive.infolist()
                           if not info.is_dir() and PurePosixPath(info.filename).name.casefold() == "payload.bin"]
                if not matches:
                    raise PayloadError("OTA ZIP neobsahuje soubor payload.bin.")
                if len(matches) != 1:
                    raise PayloadError("OTA ZIP obsahuje více souborů payload.bin; zdroj je nejednoznačný.")
                info = matches[0]
                if info.flag_bits & 0x1:
                    raise PayloadError("Šifrovaný payload.bin v OTA ZIP není podporován.")
                if info.file_size <= 0 or info.file_size > MAX_OTA_ZIP_PAYLOAD_SIZE:
                    raise PayloadError("Velikost payload.bin v OTA ZIP je neplatná nebo překračuje limit 64 GiB.")
                with tempfile.TemporaryDirectory(prefix="acid_flash_ota_") as temp_dir:
                    free_space = shutil.disk_usage(temp_dir).free
                    if info.file_size > free_space:
                        raise PayloadError(
                            f"Pro dočasné načtení OTA payloadu není na disku dost místa: "
                            f"potřeba {info.file_size:,} B, volno {free_space:,} B."
                        )
                    staged = Path(temp_dir) / "payload.bin"
                    copied = 0
                    with archive.open(info, "r") as member, staged.open("wb") as output:
                        while True:
                            chunk = member.read(1024 * 1024)
                            if not chunk:
                                break
                            copied += len(chunk)
                            if copied > info.file_size or copied > MAX_OTA_ZIP_PAYLOAD_SIZE:
                                raise PayloadError("payload.bin překročil deklarovanou nebo povolenou velikost.")
                            output.write(chunk)
                    if copied != info.file_size:
                        raise PayloadError("payload.bin v OTA ZIP je zkrácený nebo má chybnou délku.")
                    yield staged
        except zipfile.BadZipFile as exc:
            raise PayloadError("Vybraný OTA ZIP není platný nebo je poškozený.") from exc

    def inspect(self, source: str | Path, source_images: dict[str, str | Path] | None = None) -> PayloadReport:
        original = Path(source).expanduser().resolve()
        resolved_sources = {name.casefold(): Path(value).expanduser().resolve() for name, value in (source_images or {}).items()}
        with self._resolve_payload_source(original) as path:
            report = self._inspect_payload_file(path, resolved_sources)
            report.path = str(original)
            if original.suffix.casefold() == ".zip":
                report.warnings.insert(0, "payload.bin byl bezpečně načten přímo z OTA ZIP; žádné jiné soubory archivu nebyly extrahovány.")
            return report

    def _inspect_payload_file(self, source: str | Path,
                              source_images: dict[str, Path] | None = None) -> PayloadReport:
        path = Path(source).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"Soubor neexistuje: {path}")
        file_size = path.stat().st_size
        with path.open("rb") as stream:
            header = stream.read(24)
            if len(header) < 20 or header[:4] != MAGIC:
                raise PayloadError("Soubor nemá platnou hlavičku Android OTA payload (CrAU).")
            major_version, manifest_size = struct.unpack(">QQ", header[4:20])
            if major_version < 1 or major_version > 2:
                raise PayloadError(f"Nepodporovaná verze OTA payload: {major_version}.")
            if manifest_size <= 0 or manifest_size > MAX_MANIFEST_SIZE:
                raise PayloadError("Velikost OTA manifestu je neplatná nebo překračuje 128 MiB.")
            metadata_signature_size = 0
            header_size = 20
            if major_version >= 2:
                if len(header) < 24:
                    raise PayloadError("Hlavička OTA payloadu je zkrácená.")
                metadata_signature_size = struct.unpack(">I", header[20:24])[0]
                header_size = 24
            if metadata_signature_size > MAX_METADATA_SIGNATURE_SIZE:
                raise PayloadError("Metadata signature překračuje bezpečný limit 32 MiB.")
            data_offset = header_size + manifest_size + metadata_signature_size
            if data_offset > file_size:
                raise PayloadError("Manifest nebo metadata signature přesahují konec souboru.")
            stream.seek(header_size)
            manifest = stream.read(manifest_size)
            if len(manifest) != manifest_size:
                raise PayloadError("OTA manifest je zkrácený.")

        if major_version < 2:
            raise PayloadError("Legacy OTA payload verze 1 zatím není podporován pro extrakci oddílů.")
        block_size = _one_varint(manifest, 3, 4096)
        if block_size < 512 or block_size > 1024 * 1024 or block_size & (block_size - 1):
            raise PayloadError(f"Neplatná velikost bloku v OTA manifestu: {block_size}.")
        minor_version = _one_varint(manifest, 12, 0)
        partitions = [_parse_partition(item) for item in _many_bytes(manifest, 13)]
        if not partitions:
            raise PayloadError("OTA manifest neobsahuje seznam oddílů.")
        seen: set[str] = set()
        for partition in partitions:
            if partition.name in seen:
                raise PayloadError(f"OTA manifest opakuje oddíl {partition.name}.")
            seen.add(partition.name)
            partition.reason = _coverage_and_reason(
                partition, block_size, data_offset, file_size, minor_version,
                (source_images or {}).get(partition.name.casefold()),
            )
            partition.extractable = not partition.reason

        report = PayloadReport(str(path.resolve()), file_size, int(major_version),
                              minor_version, block_size, metadata_signature_size,
                              data_offset, partitions)
        report.warnings.append("Podpis výrobce OTA se neověřuje. Před použitím obrazu ověř jeho původ a kompatibilitu.")
        if minor_version != 0:
            report.warnings.append(
                "Payload používá delta metadata. Oddíly s SOURCE_COPY/MOVE vyžadují původní IMG "
                "odpovídající verzi zařízení; DISCARD a binární diff operace zatím nelze rekonstruovat."
            )
        if any(part.sha256 for part in partitions):
            report.warnings.append("SHA-256 cílového oddílu se po extrakci kontroluje, pokud je hash v manifestu uveden.")
        return report

    def extract_partition(self, source: str | Path, partition_name: str,
                          output_dir: str | Path, overwrite: bool = False,
                          source_images: dict[str, str | Path] | None = None) -> Path:
        resolved_sources = {name.casefold(): Path(value).expanduser().resolve() for name, value in (source_images or {}).items()}
        with self._resolve_payload_source(source) as payload_path:
            return self._extract_partition_file(
                payload_path, partition_name, output_dir, overwrite, resolved_sources
            )

    def _extract_partition_file(self, source: str | Path, partition_name: str,
                                output_dir: str | Path, overwrite: bool = False,
                                source_images: dict[str, Path] | None = None) -> Path:
        source_path = Path(source).expanduser().resolve()
        report = self._inspect_payload_file(source_path, source_images)
        partition = next((item for item in report.partitions if item.name == partition_name), None)
        if partition is None:
            raise PayloadError(f"Oddíl {partition_name!r} nebyl v OTA nalezen.")
        if not partition.extractable:
            raise PayloadError(partition.reason or "Tento oddíl nelze bezpečně extrahovat.")

        output_root = Path(output_dir).expanduser().resolve()
        output_root.mkdir(parents=True, exist_ok=True)
        destination = output_root / f"{partition.name}.img"
        if destination.exists() and not overwrite:
            raise FileExistsError(f"Výstupní soubor již existuje: {destination}")
        if destination == source_path:
            raise PayloadError("Výstupní soubor nesmí přepsat zdrojový payload.")

        for operation in partition.operations:
            if operation.op_type in SUPPORTED_SOURCE_COPY_TYPES:
                source_image = (source_images or {}).get(partition.name.casefold())
                if source_image is None or not source_image.is_file():
                    raise PayloadError(f"Pro delta oddíl {partition.name} chybí původní IMG soubor.")
                if source_image.stat().st_size != partition.old_size_bytes:
                    raise PayloadError("Velikost původního IMG se od analýzy změnila.")
                if partition.old_sha256 and _sha256_file(source_image) != partition.old_sha256:
                    raise PayloadError("SHA-256 původního IMG se od analýzy změnil.")
                break

        temp_path: Path | None = None
        try:
            fd, temp_name = tempfile.mkstemp(prefix=f".{partition.name}_", suffix=".tmp", dir=output_root)
            os.close(fd)
            temp_path = Path(temp_name)
            with source_path.open("rb") as payload, temp_path.open("w+b") as output:
                output.truncate(partition.size_bytes)
                for operation in partition.operations:
                    extents_size = sum(item.num_blocks for item in operation.dst_extents) * report.block_size
                    if operation.op_type in SUPPORTED_REPLACE_TYPES:
                        payload.seek(report.data_offset + operation.data_offset)
                        compressed = payload.read(operation.data_length)
                        if len(compressed) != operation.data_length:
                            raise PayloadError(f"Datový blob operace {operation.name} je zkrácený.")
                        if operation.data_sha256 and hashlib.sha256(compressed).digest() != operation.data_sha256:
                            raise PayloadError(f"SHA-256 datového blobu operace {operation.name} nesouhlasí.")
                        raw = self._decode_operation(operation.op_type, compressed, extents_size)
                        if len(raw) > extents_size or extents_size - len(raw) >= report.block_size:
                            raise PayloadError(f"Dekódovaná velikost operace {operation.name} neodpovídá cílovým extentům.")
                        raw += b"\x00" * (extents_size - len(raw))
                    elif operation.op_type in SUPPORTED_SOURCE_COPY_TYPES:
                        source_image = (source_images or {}).get(partition.name.casefold())
                        if source_image is None:
                            raise PayloadError(f"Pro {operation.name} chybí původní {partition.name}.img.")
                        raw_parts: list[bytes] = []
                        with source_image.open("rb") as source_stream:
                            for extent in operation.src_extents:
                                length = extent.num_blocks * report.block_size
                                source_stream.seek(extent.start_block * report.block_size)
                                chunk = source_stream.read(length)
                                if len(chunk) != length:
                                    raise PayloadError(f"Zdrojový extent operace {operation.name} je zkrácený.")
                                raw_parts.append(chunk)
                        raw = b"".join(raw_parts)
                        if len(raw) != extents_size:
                            raise PayloadError(f"Zdrojová data operace {operation.name} nemají očekávanou velikost.")
                        if operation.src_sha256 and hashlib.sha256(raw).digest() != operation.src_sha256:
                            raise PayloadError(f"SHA-256 zdrojových dat operace {operation.name} nesouhlasí.")
                    elif operation.op_type == 6:
                        raw = b"\x00" * extents_size
                    else:
                        raise PayloadError(f"Nepodporovaná rekonstrukční operace: {operation.name}.")

                    cursor = 0
                    for extent in operation.dst_extents:
                        length = extent.num_blocks * report.block_size
                        output.seek(extent.start_block * report.block_size)
                        output.write(raw[cursor:cursor + length])
                        cursor += length
                output.flush()
                os.fsync(output.fileno())

            if partition.sha256:
                digest = hashlib.sha256()
                with temp_path.open("rb") as result:
                    for chunk in iter(lambda: result.read(1024 * 1024), b""):
                        digest.update(chunk)
                if digest.digest() != partition.sha256:
                    raise PayloadError("SHA-256 výsledného oddílu nesouhlasí s OTA manifestem. Soubor byl zahozen.")

            # Atomic replacement keeps the previous output intact until the new
            # image is fully written and its optional SHA-256 has passed.
            temp_path.replace(destination)
            temp_path = None
            return destination
        finally:
            if temp_path and temp_path.exists():
                temp_path.unlink(missing_ok=True)

    @staticmethod
    def _decode_operation(op_type: int, data: bytes, expected_size: int) -> bytes:
        try:
            if op_type == 0:
                decoded = data
            elif op_type == 1:
                decoder = bz2.BZ2Decompressor()
                decoded = decoder.decompress(data, max_length=expected_size + 1)
                while not decoder.eof and len(decoded) <= expected_size and not decoder.needs_input:
                    decoded += decoder.decompress(b"", max_length=expected_size + 1 - len(decoded))
                if not decoder.eof:
                    raise PayloadError("BZIP2 datový blob je zkrácený nebo se rozbaluje nad očekávanou velikost.")
            elif op_type == 8:
                decoder = lzma.LZMADecompressor()
                decoded = decoder.decompress(data, max_length=expected_size + 1)
                while not decoder.eof and len(decoded) <= expected_size and not decoder.needs_input:
                    decoded += decoder.decompress(b"", max_length=expected_size + 1 - len(decoded))
                if not decoder.eof:
                    raise PayloadError("XZ datový blob je zkrácený nebo se rozbaluje nad očekávanou velikost.")
            else:
                raise PayloadError(f"Nepodporovaný typ extrakční operace: {op_type}.")
        except (OSError, EOFError, lzma.LZMAError) as exc:
            raise PayloadError(f"Dekompresní chyba operace {OPERATION_NAMES.get(op_type, op_type)}: {exc}") from exc
        if len(decoded) > expected_size:
            raise PayloadError("Dekompresní výstup přesahuje velikost cílových extentů.")
        return decoded
