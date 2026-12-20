"""Bounded, non-extracting inspection of untrusted ZIP research packages.

This module deliberately inventories archive members without writing them to disk.
It is a safety gate, not a PDF/XML/CSV parser, malware scanner, or sandbox.
"""
from __future__ import annotations

import hashlib
import math
import os
import stat
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO


class IngestionRejected(ValueError):
    """Raised when an archive violates the configured ingestion safety policy."""


@dataclass(frozen=True, slots=True)
class ArchiveInspectionPolicy:
    max_archive_bytes: int = 256 * 1024 * 1024
    max_entries: int = 10_000
    max_member_bytes: int = 128 * 1024 * 1024
    max_total_uncompressed_bytes: int = 512 * 1024 * 1024
    max_compression_ratio: float = 100.0
    max_path_length: int = 512
    chunk_size: int = 64 * 1024
    allow_nested_archives: bool = False

    def __post_init__(self) -> None:
        integer_limits = (
            ("max_archive_bytes", self.max_archive_bytes),
            ("max_entries", self.max_entries),
            ("max_member_bytes", self.max_member_bytes),
            ("max_total_uncompressed_bytes", self.max_total_uncompressed_bytes),
            ("max_path_length", self.max_path_length),
            ("chunk_size", self.chunk_size),
        )
        for name, value in integer_limits:
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        ratio = self.max_compression_ratio
        if (
            isinstance(ratio, bool) or not isinstance(ratio, (int, float))
            or not math.isfinite(ratio) or ratio < 1
        ):
            raise ValueError("max_compression_ratio must be finite and at least 1")
        if not isinstance(self.allow_nested_archives, bool):
            raise TypeError("allow_nested_archives must be a boolean")


@dataclass(frozen=True, slots=True)
class ArchiveMember:
    path: str
    compressed_bytes: int
    declared_uncompressed_bytes: int
    actual_uncompressed_bytes: int
    sha256: str
    is_directory: bool


@dataclass(frozen=True, slots=True)
class ArchiveInspection:
    archive_sha256: str
    archive_bytes: int
    member_count: int
    total_uncompressed_bytes: int
    members: tuple[ArchiveMember, ...]


_NESTED_ARCHIVE_SUFFIXES = (
    ".zip", ".tar", ".tar.gz", ".tgz", ".gz", ".bz2", ".xz", ".7z", ".rar",
)
_ALLOWED_COMPRESSION = {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}


def _safe_member_path(name: str, max_length: int) -> str:
    if not isinstance(name, str) or not name or len(name) > max_length:
        raise IngestionRejected("archive contains an empty or overlong member path")
    if "\x00" in name or "\\" in name:
        raise IngestionRejected("archive member path contains forbidden characters")
    if name.startswith("/") or name.startswith("//"):
        raise IngestionRejected("absolute archive member paths are forbidden")
    if len(name) >= 2 and name[1] == ":":
        raise IngestionRejected("drive-qualified archive member paths are forbidden")
    path = PurePosixPath(name)
    if any(part in ("", ".", "..") for part in name.split("/")):
        raise IngestionRejected("archive member path traversal is forbidden")
    if path.is_absolute():
        raise IngestionRejected("absolute archive member paths are forbidden")
    normalized = path.as_posix()
    if normalized in ("", "."):
        raise IngestionRejected("archive member path is not a file path")
    return normalized


def inspect_zip_archive(
    source: str | os.PathLike[str] | BinaryIO,
    policy: ArchiveInspectionPolicy | None = None,
) -> ArchiveInspection:
    """Hash and validate a ZIP stream without extracting any member.

    All members are streamed through bounded reads so CRC/decompression errors are
    detected and actual expanded bytes are checked against limits. The caller owns
    a supplied file object; paths are opened and closed by this function.
    """
    limits = policy or ArchiveInspectionPolicy()
    if not isinstance(limits, ArchiveInspectionPolicy):
        raise TypeError("policy must be an ArchiveInspectionPolicy")

    owns_stream = isinstance(source, (str, os.PathLike, Path))
    stream = open(source, "rb") if owns_stream else source
    if not hasattr(stream, "read") or not hasattr(stream, "seek"):
        if owns_stream:
            stream.close()
        raise TypeError("source must be a filesystem path or seekable binary stream")

    try:
        try:
            stream.seek(0, os.SEEK_END)
            archive_bytes = stream.tell()
            if archive_bytes > limits.max_archive_bytes:
                raise IngestionRejected("archive exceeds max_archive_bytes")
            if archive_bytes < 22:
                raise IngestionRejected("archive is too small to be a valid ZIP")
            stream.seek(0)
            archive_hash = hashlib.sha256()
            remaining = limits.max_archive_bytes + 1
            while remaining:
                chunk = stream.read(min(limits.chunk_size, remaining))
                if not chunk:
                    break
                archive_hash.update(chunk)
                remaining -= len(chunk)
            if remaining == 0 and stream.read(1):
                raise IngestionRejected("archive exceeds max_archive_bytes")
            if archive_hash.digest_size != 32:
                raise IngestionRejected("could not compute archive SHA-256")
            stream.seek(0)
            try:
                archive = zipfile.ZipFile(stream, mode="r")
            except (zipfile.BadZipFile, OSError, EOFError) as exc:
                raise IngestionRejected("input is not a valid readable ZIP archive") from exc

            with archive:
                infos = archive.infolist()
                if len(infos) > limits.max_entries:
                    raise IngestionRejected("archive exceeds max_entries")

                seen: set[str] = set()
                members: list[ArchiveMember] = []
                total_actual = 0

                for info in infos:
                    member_path = _safe_member_path(info.filename, limits.max_path_length)
                    collision_key = member_path.rstrip("/").casefold()
                    if collision_key in seen:
                        raise IngestionRejected("archive contains duplicate or case-colliding paths")
                    seen.add(collision_key)

                    mode = (info.external_attr >> 16) & 0xFFFF
                    if stat.S_ISLNK(mode):
                        raise IngestionRejected("symbolic links in archives are forbidden")
                    if info.flag_bits & 0x1:
                        raise IngestionRejected("encrypted archive members are unsupported")
                    if info.compress_type not in _ALLOWED_COMPRESSION:
                        raise IngestionRejected("archive uses an unsupported compression method")
                    if info.file_size < 0 or info.compress_size < 0:
                        raise IngestionRejected("archive contains invalid member sizes")
                    if info.file_size > limits.max_member_bytes:
                        raise IngestionRejected("archive member exceeds max_member_bytes")
                    if info.file_size and info.compress_size == 0:
                        raise IngestionRejected("archive member has an invalid compression size")
                    if info.compress_size and info.file_size / info.compress_size > limits.max_compression_ratio:
                        raise IngestionRejected("archive member exceeds max_compression_ratio")
                    if (
                        not limits.allow_nested_archives
                        and member_path.lower().endswith(_NESTED_ARCHIVE_SUFFIXES)
                        and not info.is_dir()
                    ):
                        raise IngestionRejected("nested archives are disabled")

                    member_hash = hashlib.sha256()
                    actual = 0
                    if not info.is_dir():
                        try:
                            with archive.open(info, "r") as member_stream:
                                while True:
                                    chunk = member_stream.read(limits.chunk_size)
                                    if not chunk:
                                        break
                                    actual += len(chunk)
                                    total_actual += len(chunk)
                                    if actual > limits.max_member_bytes:
                                        raise IngestionRejected("actual member bytes exceed max_member_bytes")
                                    if total_actual > limits.max_total_uncompressed_bytes:
                                        raise IngestionRejected("archive exceeds max_total_uncompressed_bytes")
                                    member_hash.update(chunk)
                        except IngestionRejected:
                            raise
                        except (RuntimeError, zipfile.BadZipFile, EOFError, OSError) as exc:
                            raise IngestionRejected("archive member failed integrity/decompression checks") from exc
                        if actual != info.file_size:
                            raise IngestionRejected("actual member size differs from ZIP directory metadata")
                    members.append(ArchiveMember(
                        path=member_path,
                        compressed_bytes=info.compress_size,
                        declared_uncompressed_bytes=info.file_size,
                        actual_uncompressed_bytes=actual,
                        sha256=member_hash.hexdigest() if not info.is_dir() else "",
                        is_directory=info.is_dir(),
                    ))

                return ArchiveInspection(
                    archive_sha256=archive_hash.hexdigest(),
                    archive_bytes=archive_bytes,
                    member_count=len(members),
                    total_uncompressed_bytes=total_actual,
                    members=tuple(members),
                )
        except IngestionRejected:
            raise
        except (OSError, ValueError, zipfile.BadZipFile, EOFError) as exc:
            raise IngestionRejected("archive inspection failed safely") from exc
    finally:
        if owns_stream:
            stream.close()
