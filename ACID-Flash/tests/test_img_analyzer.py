import struct
import tempfile
import unittest
from pathlib import Path

from src.core.img_analyzer import ImageAnalyzer, ImageAnalysisError


class ImageAnalyzerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.analyzer = ImageAnalyzer()

    def tearDown(self):
        self.temp.cleanup()

    def test_detects_android_boot_image(self):
        image = bytearray(128)
        image[:8] = b"ANDROID!"
        struct.pack_into("<I", image, 40, 4)
        path = self.root / "boot.img"
        path.write_bytes(image)
        report = self.analyzer.inspect(path)
        self.assertEqual(report.detected_format, "Android Boot Image")
        self.assertIn("4", report.details[0])

    def test_detects_avb_vbmeta(self):
        path = self.root / "vbmeta.img"
        path.write_bytes(b"AVB0" + b"\x00" * 100)
        self.assertEqual(self.analyzer.inspect(path).detected_format, "AVB vbmeta image")

    def test_validates_android_sparse_image(self):
        block_size = 512
        header = struct.pack("<IHHHHIIII", 0xED26FF3A, 1, 0, 28, 12,
                             block_size, 2, 2, 0)
        raw_chunk = struct.pack("<HHII", 0xCAC1, 0, 1, 12 + block_size) + b"A" * block_size
        hole_chunk = struct.pack("<HHII", 0xCAC3, 0, 1, 12)
        path = self.root / "system.img"
        path.write_bytes(header + raw_chunk + hole_chunk)
        report = self.analyzer.inspect(path)
        self.assertEqual(report.detected_format, "Android Sparse Image")
        self.assertEqual(report.logical_size, 1024)
        self.assertEqual(report.sparse.raw_chunks, 1)
        self.assertEqual(report.sparse.dont_care_chunks, 1)

    def test_rejects_sparse_chunk_length_corruption(self):
        header = struct.pack("<IHHHHIIII", 0xED26FF3A, 1, 0, 28, 12,
                             512, 1, 1, 0)
        bad_chunk = struct.pack("<HHII", 0xCAC1, 0, 1, 12 + 10) + b"A" * 10
        path = self.root / "bad.img"
        path.write_bytes(header + bad_chunk)
        with self.assertRaises(ImageAnalysisError):
            self.analyzer.inspect(path)

    def test_detects_ext_filesystem_magic(self):
        image = bytearray(2048)
        image[1080:1082] = b"\x53\xef"
        path = self.root / "userdata.img"
        path.write_bytes(image)
        self.assertIn("ext filesystem", self.analyzer.inspect(path).detected_format)


if __name__ == "__main__":
    unittest.main()
