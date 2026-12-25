import hashlib
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from src.core.sparse_converter import SparseImageConverter, SparseConversionError


def chunk(kind, blocks, data=b''):
    return struct.pack('<HHII', kind, 0, blocks, 12 + len(data)) + data


def make_sparse(path: Path, corrupt_crc=False, corrupt_header_crc=False):
    block_size = 512
    raw = b'A' * block_size
    fill_pattern = b'\x11\x22\x33\x44'
    filled = fill_pattern * (block_size // 4)
    zeros = b'\x00' * block_size
    crc_after_raw = zlib.crc32(raw) & 0xFFFFFFFF
    crc_chunk_value = crc_after_raw ^ (1 if corrupt_crc else 0)
    expanded_crc = zlib.crc32(zeros, zlib.crc32(filled, zlib.crc32(raw))) & 0xFFFFFFFF
    checksum = expanded_crc ^ (1 if corrupt_header_crc else 0)
    header = struct.pack('<IHHHHIIII', 0xED26FF3A, 1, 0, 28, 12,
                         block_size, 3, 4, checksum)
    body = (
        chunk(0xCAC1, 1, raw)
        + chunk(0xCAC4, 0, struct.pack('<I', crc_chunk_value))
        + chunk(0xCAC2, 1, fill_pattern)
        + chunk(0xCAC3, 1)
    )
    path.write_bytes(header + body)
    return raw + filled + zeros


class SparseConverterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.converter = SparseImageConverter()

    def tearDown(self):
        self.temp.cleanup()

    def test_expands_raw_fill_dont_care_and_checksums(self):
        source = self.root / 'system.img'
        expected = make_sparse(source)
        report = self.converter.convert(source, self.root / 'out')
        output = Path(report.destination)
        self.assertEqual(output.read_bytes(), expected)
        self.assertEqual(report.logical_size, len(expected))
        self.assertEqual(report.sha256, hashlib.sha256(expected).hexdigest())
        self.assertEqual(report.crc32, f'{zlib.crc32(expected) & 0xffffffff:08x}')
        self.assertTrue(source.exists())

    def test_rejects_bad_crc_chunk_without_output(self):
        source = self.root / 'bad_crc.img'
        make_sparse(source, corrupt_crc=True)
        with self.assertRaises(SparseConversionError):
            self.converter.convert(source, self.root / 'out')
        self.assertFalse((self.root / 'out' / 'bad_crc.raw.img').exists())

    def test_rejects_bad_header_checksum(self):
        source = self.root / 'bad_header_crc.img'
        make_sparse(source, corrupt_header_crc=True)
        with self.assertRaises(SparseConversionError):
            self.converter.convert(source, self.root / 'out')

    def test_enforces_output_size_limit(self):
        source = self.root / 'large.img'
        make_sparse(source)
        with self.assertRaises(SparseConversionError):
            self.converter.convert(source, self.root / 'out', max_output_size=100)

    def test_refuses_non_sparse_image(self):
        source = self.root / 'boot.img'
        source.write_bytes(b'ANDROID!' + b'\x00' * 100)
        with self.assertRaises(SparseConversionError):
            self.converter.convert(source, self.root / 'out')

    def test_does_not_overwrite_without_permission(self):
        source = self.root / 'system.img'
        make_sparse(source)
        output_dir = self.root / 'out'
        output_dir.mkdir()
        output = output_dir / 'system.raw.img'
        output.write_bytes(b'keep')
        with self.assertRaises(FileExistsError):
            self.converter.convert(source, output_dir)
        self.assertEqual(output.read_bytes(), b'keep')


if __name__ == '__main__':
    unittest.main()
