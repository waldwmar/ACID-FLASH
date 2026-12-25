"""Metadata-only firmware inspection. This module does not flash devices."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FirmwareFileInfo:
    path: str
    size_bytes: int
    sha256: str
    extension: str


def inspect_firmware_file(path: str | Path, chunk_size: int = 1024 * 1024) -> FirmwareFileInfo:
    """Return size and SHA-256 for a local file; never parses or executes it."""
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(str(file_path))
    digest = hashlib.sha256()
    with file_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return FirmwareFileInfo(
        path=str(file_path),
        size_bytes=file_path.stat().st_size,
        sha256=digest.hexdigest(),
        extension=file_path.suffix.lower(),
    )


def verify_sha256(info: FirmwareFileInfo, expected: str) -> bool:
    """Compare a supplied checksum using a case-insensitive exact match."""
    normalized = expected.strip().lower()
    return len(normalized) == 64 and all(c in "0123456789abcdef" for c in normalized) and info.sha256 == normalized
