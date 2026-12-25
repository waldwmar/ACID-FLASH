"""Read-only inspection of Android partition image headers and sparse chunks."""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

SPARSE_MAGIC = 0xED26FF3A
SPARSE_CHUNK_RAW = 0xCAC1
SPARSE_CHUNK_FILL = 0xCAC2
SPARSE_CHUNK_DONT_CARE = 0xCAC3
SPARSE_CHUNK_CRC32 = 0xCAC4


class ImageAnalysisError(ValueError):
    """Invalid or unsupported image input."""


@dataclass
class SparseSummary:
    block_size: int
    total_blocks: int
    total_chunks: int
    logical_size: int
    raw_chunks: int = 0
    fill_chunks: int = 0
    dont_care_chunks: int = 0
    crc_chunks: int = 0


@dataclass
class ImageReport:
    path: str
    file_size: int
    detected_format: str
    details: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    sparse: SparseSummary | None = None

    @property
    def logical_size(self) -> int:
        return self.sparse.logical_size if self.sparse else self.file_size


def _read_at(path: Path, offset: int, length: int) -> bytes:
    with path.open("rb") as stream:
        stream.seek(offset)
        return stream.read(length)


class ImageAnalyzer:
    MAX_CHUNKS = 2_000_000
    MAX_HEADER_SIZE = 4096

    def inspect(self, source: str | Path) -> ImageReport:
        path = Path(source).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"Soubor neexistuje: {path}")
        size = path.stat().st_size
        if size < 4:
            raise ImageAnalysisError("Soubor je příliš malý na Android image.")
        start = _read_at(path, 0, 4096)
        report = ImageReport(str(path.resolve()), size, "Neznámý RAW obraz")

        if len(start) >= 4 and struct.unpack_from("<I", start, 0)[0] == SPARSE_MAGIC:
            report.detected_format = "Android Sparse Image"
            report.sparse = self._inspect_sparse(path, size)
            sparse = report.sparse
            report.details.extend([
                f"Verze sparse: {struct.unpack_from('<H', start, 4)[0]}.{struct.unpack_from('<H', start, 6)[0]}",
                f"Velikost bloku: {sparse.block_size} B",
                f"Počet bloků: {sparse.total_blocks:,}",
                f"Počet chunků: {sparse.total_chunks:,}",
                f"Logická velikost po převodu: {sparse.logical_size:,} B",
                f"RAW / FILL / DONT_CARE / CRC: {sparse.raw_chunks} / {sparse.fill_chunks} / {sparse.dont_care_chunks} / {sparse.crc_chunks}",
            ])
            report.warnings.append("Toto je Android Sparse Image, nikoli běžný RAW IMG. Flash Engine zatím sparse soubory nepoužívá.")
            return report

        if start.startswith(b"ANDROID!"):
            report.detected_format = "Android Boot Image"
            if len(start) >= 44:
                header_version = struct.unpack_from("<I", start, 40)[0]
                report.details.append(f"Deklarovaná verze hlavičky: {header_version}")
                if header_version <= 2 and len(start) >= 40:
                    page_size = struct.unpack_from("<I", start, 36)[0]
                    report.details.append(f"Page size (hlavičky v0–v2): {page_size}")
            report.warnings.append("Kontrola boot.img je orientační; kernel, ramdisk, podpis a kompatibilita zařízení se zde neověřují.")
        elif start.startswith(b"AVB0"):
            report.detected_format = "AVB vbmeta image"
            report.details.append("Nalezena hlavička Android Verified Boot (AVB0).")
            report.warnings.append("Podpisové řetězce a veřejné klíče AVB nejsou ověřovány.")
        elif start.startswith(b"CrAU"):
            report.detected_format = "Android OTA payload.bin"
            report.warnings.append("Jde o OTA payload, nikoli běžný partition IMG. Použij Payload Dumper.")
        elif start.startswith(b"\xd0\x0d\xfe\xed"):
            report.detected_format = "Flattened Device Tree (DTB)"
            report.details.append("Nalezena big-endian DTB magic 0xD00DFEED.")
        elif len(start) >= 1082 and start[1080:1082] == b"\x53\xef":
            report.detected_format = "ext filesystem image (pravděpodobně ext4)"
            report.details.append("Nalezena ext superblock magic 0xEF53 na offsetu 1024 + 56.")
        elif len(start) >= 1028 and start[1024:1028] == b"\xe2\xe1\xf5\xe0":
            report.detected_format = "EROFS filesystem image"
            report.details.append("Nalezena EROFS superblock magic.")
        elif start.startswith(b"\x1f\x8b"):
            report.detected_format = "GZIP stream"
            report.warnings.append("Soubor je komprimovaný stream; nejde o ověřený raw partition image.")
        elif start.startswith(b"\xfd7zXZ\x00"):
            report.detected_format = "XZ compressed stream"
            report.warnings.append("Soubor je komprimovaný stream; nejde o ověřený raw partition image.")
        else:
            report.warnings.append("Formát se nepodařilo rozpoznat z hlavičky. Název souboru sám o sobě nedokazuje typ oddílu.")

        report.details.append(f"Velikost souboru: {size:,} B")
        report.details.append(f"Prvních 16 B: {start[:16].hex(' ')}")
        return report

    def _inspect_sparse(self, path: Path, file_size: int) -> SparseSummary:
        header = _read_at(path, 0, 28)
        if len(header) < 28:
            raise ImageAnalysisError("Sparse image má zkrácenou hlavičku.")
        major, minor, file_header_size, chunk_header_size, block_size, total_blocks, total_chunks, _checksum = struct.unpack_from(
            "<HHHHIIII", header, 4
        )
        if major != 1:
            raise ImageAnalysisError(f"Nepodporovaná verze Android Sparse Image: {major}.{minor}.")
        if not (28 <= file_header_size <= self.MAX_HEADER_SIZE):
            raise ImageAnalysisError("Neplatná délka sparse hlavičky.")
        if not (12 <= chunk_header_size <= self.MAX_HEADER_SIZE):
            raise ImageAnalysisError("Neplatná délka hlavičky sparse chunku.")
        if block_size < 512 or block_size > 1024 * 1024 or block_size & (block_size - 1):
            raise ImageAnalysisError("Neplatná velikost bloku sparse image.")
        if total_chunks > self.MAX_CHUNKS or total_blocks <= 0:
            raise ImageAnalysisError("Sparse image obsahuje neplatný počet bloků nebo chunků.")

        offset = file_header_size
        produced_blocks = 0
        summary = SparseSummary(block_size, total_blocks, total_chunks, block_size * total_blocks)
        with path.open("rb") as stream:
            for index in range(total_chunks):
                if offset + chunk_header_size > file_size:
                    raise ImageAnalysisError(f"Sparse chunk {index} má zkrácenou hlavičku.")
                stream.seek(offset)
                chunk_header = stream.read(chunk_header_size)
                if len(chunk_header) < 12:
                    raise ImageAnalysisError(f"Sparse chunk {index} má neúplnou hlavičku.")
                chunk_type, _reserved, chunk_blocks, total_size = struct.unpack_from("<HHII", chunk_header, 0)
                if total_size < chunk_header_size or offset + total_size > file_size:
                    raise ImageAnalysisError(f"Sparse chunk {index} překračuje konec souboru.")
                data_size = total_size - chunk_header_size
                expected_block_bytes = chunk_blocks * block_size
                if chunk_type == SPARSE_CHUNK_RAW:
                    if data_size != expected_block_bytes:
                        raise ImageAnalysisError(f"RAW chunk {index} má neplatnou délku dat.")
                    summary.raw_chunks += 1
                elif chunk_type == SPARSE_CHUNK_FILL:
                    if data_size != 4:
                        raise ImageAnalysisError(f"FILL chunk {index} musí obsahovat přesně 4 B vzoru.")
                    summary.fill_chunks += 1
                elif chunk_type == SPARSE_CHUNK_DONT_CARE:
                    if data_size != 0:
                        raise ImageAnalysisError(f"DONT_CARE chunk {index} nesmí mít datový obsah.")
                    summary.dont_care_chunks += 1
                elif chunk_type == SPARSE_CHUNK_CRC32:
                    if chunk_blocks != 0 or data_size != 4:
                        raise ImageAnalysisError(f"CRC chunk {index} má neplatnou strukturu.")
                    summary.crc_chunks += 1
                else:
                    raise ImageAnalysisError(f"Sparse image obsahuje neznámý typ chunku 0x{chunk_type:04X}.")
                produced_blocks += chunk_blocks
                offset += total_size

        if produced_blocks != total_blocks:
            raise ImageAnalysisError("Součet bloků sparse chunků neodpovídá hlavičce.")
        if offset != file_size:
            raise ImageAnalysisError("Za posledním sparse chunkem jsou neočekávaná data nebo neplatné délky.")
        return summary
